# Write-Behind Strategy and Deferred Write Queues

## Learning Objectives

In the **Write Strategies** chapter of the **DATA_CACHING** module, this lesson focuses on reducing write latency and load on the data source by deferring writes to the database/API. After this lesson, you will be able to:

- Describe **write-behind** (also called *write-back*) and distinguish it from write-through, cache-aside/write-around.
- Explain the difference between **accepted write command**, **durably persisted to queue**, and **committed to the authoritative data source**.
- Design a deferred write flow using queues, workers, and caches with bounded wait times, capacity, freshness, and recoverability.
- Analyze correctness: per-key update ordering, duplicate writes, idempotency, transactions, versioning, read-after-write, and conflicts.
- Evaluate batching, coalescing, retries, dead-letter queues (DLQ), backpressure, cache eviction, and data loss risks on process failure.
- Relate **Caffeine, Redis, and Spring Cache** components to a write-behind design; measure real benefits and operational costs/risks.

## 1. What Problem Does Write-Behind Solve?

Suppose a system manages display settings. A user drags a slider continuously, generating many updates to the same setting. If every operation waits for a database commit, response time depends on connections, transactions, and database write capacity. Successive writes might also leave only **the final value** if business rules allow state replacement.

**Write-behind** decouples the **write-intake path** from the **origin-write path**:

1. The application receives the update command and checks necessary conditions.
2. The system stores the write command in a buffer/queue mechanism; it may update a read copy according to policy.
3. The application returns an acceptance result before the database commits.
4. A worker reads pending commands and writes them to the origin database/API at a later time.
5. Once the source confirms commit, the system updates command status, acknowledges queue processing, and syncs/invalidates related cache entries.

Deferring writes **can reduce perceived intake latency**, lower source write counts when changes can be merged, and smooth bursty write spikes. In return, the system must manage a **window of pending data**, along with durability, ordering, conflict, and observability concerns.

**Semantic warning:** an “accepted for processing” response differs from “the change has been successfully committed to the database”. The API must truthfully reflect this distinction.

## 2. Comparison with Other Write Strategies

| Strategy | Primary Write Path | When Can Client Consider Write Successful? | Key Trade-Off |
| --- | --- | --- | --- |
| **Write-through** | Synchronously writes through cache layer to source per implementation rules | Once source confirms success per contract | Write latency depends on source; easier to establish commit state |
| **Write-behind / write-back** | Stores operation in buffer/queue layer, flushes to source asynchronously | Can acknowledge **accepted** before source commits | Lowers intake latency; increases pending data, consistency, and operational risk |
| **Write-around** | Writes directly to source; does not necessarily put new value into cache immediately | Once source commits successfully | Avoids polluting cache with rarely read data; next read may cache miss |
| **Cache-aside on update** | Application writes source first, then deletes/refreshes cache | Usually after source write succeeds | Explicit control; must handle races/invalidation |

*Write-behind* is a data-flow pattern, not the name of a Redis `SET` command or a Spring annotation. Writing to a cache **without** a reliable pipeline delivering data to the source merely creates another copy and does not fulfill write-behind.

### 2.1. When Might Write-Behind Be Appropriate?

Examples:

- Updating UI state, counters, or statistics that can be merged under clear rules.
- Collecting events or logs where intake can be guaranteed by a durable log/queue.
- Writing large volumes of small changes that can be **batched** to reduce transaction/round-trip counts.
- Workloads where the business accepts **eventual consistency** between newly accepted state and the source database.

Cases requiring caution: fund transfers, decrementing stock to confirm orders, access permissions, recording payments, and operations requiring a **committed** transaction verdict before reporting success. Without a clear contract for pending states, write-behind can turn a source write failure into a false success.

## 3. Overall Flow and Write Acknowledgement Points

```mermaid
flowchart TD
    A[Client sends update command] --> B[API validates permissions, data, and operation ID]
    B --> C[Place command in durable queue]
    C -->|Durable persistence confirmed| D[Return ACCEPTED with operationId]
    C -->|Enqueue error| E[Return error, do not acknowledge acceptance]
    C --> F[Worker receives command per ordering policy]
    F --> G[Transaction writes source and records processing result]
    G -->|Commit succeeded| H[Emit cache invalidation/refresh]
    H --> I[Acknowledge command in queue]
    G -->|Retryable error| J[Retry within limits, monitor backlog]
    J --> F
    G -->|Unrecoverable error| K[Record FAILED status, DLQ, or intervention]
```

The diagram illustrates a design choosing a **durable queue as the store for accepted write commands**. The `ACCEPTED` response point occurs **after the queue mechanism confirms its committed durability level**. It does not mean the source has committed.

Three milestones can be classified:

| Milestone | What Actually Happened | Appropriate Response |
| --- | --- | --- |
| **RECEIVED** | API received request but has not safely stored it | Do not acknowledge successful intake yet |
| **ACCEPTED / DURABLY_QUEUED** | Command was stored per queue mechanism's durability level | Can return `202 Accepted` or business status `PENDING` |
| **COMMITTED** | Worker committed change at authoritative source | `COMMITTED` status; can notify final result |
| **REJECTED / FAILED** | Source rejected due to conflict or incomplete processing | Return final status and safe reason for client handling |

`202 Accepted` in HTTP only indicates the request was accepted for processing; **it does not guarantee processing will ultimately succeed**. If clients need the final result, provide a status query/delivery mechanism by `operationId`.

When an API must guarantee success at the source before returning a response, choose a synchronous write path or a dedicated business protocol. Never label `ACCEPTED` as `COMMITTED` in metrics, audits, or UI.

## 4. What Must a Deferred Write Queue Contain?

A write command placed in a queue should carry enough information for workers to process and retry without guessing context:

```json
{
  "operationId": "op-7dc2",
  "aggregateKey": "settings:tenant-42:device-17",
  "operationType": "REPLACE_STATE",
  "expectedVersion": 8,
  "payload": {
    "brightness": 75
  },
  "acceptedAt": "2026-12-05T03:12:00Z",
  "schemaVersion": 1
}
```

| Field | Role |
| --- | --- |
| `operationId` | Identifies the operation to prevent duplicate application on retries |
| `aggregateKey` | Routing key, preserves ordering, and groups operations on the same entity |
| `operationType` | Distinguishes state replacement, increment/decrement, deletion, event append... |
| `expectedVersion` | Optimistic/concurrency condition if business logic requires it |
| `payload` | Sufficient data for the worker to execute per contract |
| `acceptedAt` | Measures wait time from acceptance to commit |
| `schemaVersion` | Controls message format evolution |

**Do not place unnecessary secrets or sensitive data in the queue.** Queues often have retention, logs, retries, and DLQs; they require matching encryption, access control, and deletion policies. For large payloads, consider storing data in a durable store and placing a **safe reference** in the command, ensuring the reference remains valid across retries.

### 4.1. Separating the “Command Queue” from the “Read Cache”

Their two purposes are not identical:

- **Queue/log:** records operations to be processed; ordering, retries, and durability are central.
- **Cache:** provides fast read copies; TTL, eviction, and memory efficiency are central.

If unflushed commands sit **only in a RAM cache**, a crash or eviction can lose updates already reported as successful. A reliable write-behind system typically needs a **durable queue/log** or equivalent recovery mechanism before acknowledging intake.

**Redis used as a cache** and **Redis Streams used as a queue** are two distinct roles. Both can run on Redis, yet durability policies, persistence configuration, replication, memory limits, and error handling must meet each role's requirements. Redis AOF/replication should not by default be treated as a guarantee of “never losing an operation”.

## 5. Durability Decisions and the ACK Point

### 5.1. Why Writing Only to Caffeine and Returning Success Is Risky

Suppose a request updates `brightness=75`:

```text
T1  API writes to Caffeine in RAM and returns "success"
T2  Application crashes before worker writes to database
T3  Process restarts, RAM cache vanishes
T4  Database still holds brightness=30
```

The user receives a success notification, yet the change does not exist at the source. If the business treats this strictly as a *best-effort* lossy update, it may be acceptable once explicitly documented in the contract. If reliable persistence of changes is required, this approach is insufficient.

### 5.2. Queue Durability Level Must Be Defined

Options and limitations:

| Mechanism | Advantages | Limitations to Evaluate |
| --- | --- | --- |
| JVM in-memory queue | Very fast, simple to implement | Loses data on crash/restart without recovery log |
| Redis Streams | Consumer groups, pending entries, ack/reclaim mechanics | Depends on persistence, replication, eviction, trimming, failover, and ops |
| Durable log/message broker | Replay, per-key partitioning, message retention | Must define ack level, replication, ordering, and data lifecycle |
| Durable command/outbox table in DB | Leverages transactions to store requests | API incurs durable store write cost; requires polling/cleanup design |

**Seeing the word “durable” in a technology's name is not enough.** You must know how power loss, failovers, node loss, incomplete replication, and retention affect commands already acknowledged by the API.

### 5.3. Do Not ACK the Queue Before the Source Commits

In an *at-least-once* worker design:

1. Worker receives a message.
2. Executes change inside a source transaction; saves deduplication record and invalidation info if needed.
3. After transaction **commits successfully**, ACKs the message so the queue can clear its pending status.
4. If the worker crashes before ACK, the message may be redelivered; **idempotency** must prevent duplicate updates.

If you ACK before commit and the worker crashes, the queue may drop the message even though the source never received the change. Conversely, a successful commit followed by a failed ACK causes reprocessing; this is why you design for **at-least-once + idempotency**, rather than expecting native “exactly once” across multiple independent systems.

For invalidation events, emitting directly after commit risks stale cache if the process crashes before emission. A **transactional outbox at the source** can store the invalidation event in the same transaction as the business update, after which a publisher emits it; subscribers still need duplicate/delay handling and version control.

## 6. Ensuring Ordering, Idempotency, and Preventing Regression

### 6.1. Ordering Must Be Defined per Key or Aggregate

Suppose two commands arrive in sequence:

```text
op-101: SET brightness = 20
op-102: SET brightness = 75
```

If a worker processes `op-102` first and `op-101` afterward, the database ends at `20` even though the user's final action was `75`.

When ordering matters, you need to:

- Route commands for the **same aggregateKey** to the same partition or channel with appropriate ordering guarantees.
- Control concurrency inside the worker; having partitions does not mean asynchronous handlers always commit in order.
- Use a **key-scoped** version/sequence; the source can ignore or reject older commands.
- If multiple producers emit for the same key, standardize sequence assignment and conflict resolution policy.

System-wide total ordering is unnecessary if the business only requires per-entity ordering. A single global queue can create an unnecessary bottleneck.

### 6.2. Idempotency Must Exist at the Source Write Boundary

For example, `ADD inventory + 5` is not idempotent if executed twice. The same message can be redelivered after a worker commits successfully but loses the ACK.

Common solution: inside the **same source transaction**, check if `operationId` was already processed, apply the business logic if not, and record the processing result. If the transaction rolls back, both the operation and the idempotency record roll back together.

Pseudocode example:

```java
void process(WriteCommand command) {
    database.inTransaction(tx -> {
        if (tx.wasProcessed(command.operationId())) {
            return;
        }

        ApplyResult result = tx.applyWithVersionCheck(
                command.aggregateKey(),
                command.expectedVersion(),
                command.payload());

        tx.recordOperationResult(command.operationId(), result);
        if (result.isCommitted()) {
            tx.recordInvalidationEvent(command.aggregateKey(),
                                       result.newVersion());
        }
    });

    // Only ACK once the transaction above has committed successfully.
    queue.ack(command);
}
```

This is **pseudocode**, not a framework API. In practice, explicitly define how to handle `CONFLICT` or `REJECTED` results: persist final status, notify the client, and ACK if no retry is needed; never infinitely retry a command rejected by business rules.

If commit succeeds and ACK fails, the next processing attempt finds `operationId` already processed and can safely ACK. This protection demands a **durable deduplication store with sufficient retention**; an in-memory cache storing operation IDs can vanish after a restart.

### 6.3. Version-Conditional Writes

A replacement operation can use `expectedVersion` or `sequence` in the database:

```sql
UPDATE device_settings
SET brightness = :brightness,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND device_id = :device_id
  AND version = :expected_version;
```

If affected rows equals `0`, a version conflict or missing entity may have occurred. Workers must distinguish these cases and handle them per contract; never report final success when the source rejected the write. If an application uses “last write wins”, define “last” using a reliable sequence rather than arbitrary worker completion time.

### 6.4. No Atomic Transaction Across Queue, Cache, and Database with Just a Few Calls

A commonly seen example:

```text
1. cache.put(key, newValue)
2. queue.publish(updateCommand)
3. return success
```

If step 1 succeeds and step 2 fails, users can read the “new” value from cache while the database never updates. Reversing the two steps avoids one failure mode, yet if enqueue succeeds and cache update fails, read-your-writes may not be satisfied.

A clearer design is:

1. **Durably persist the command first** and then acknowledge `ACCEPTED`.
2. Update the cache on a **best-effort** basis, tagged with `PENDING` status; cache reads can treat it as provisional rather than committed data.
3. Provide an endpoint or subscription to query **operation status** from a durable status store.
4. When the source commits, emit cache invalidation/refresh based on version and final outcome.

This still **does not automatically guarantee read-your-writes** if a cache instance does not see the pending value. If that guarantee is required, design session/operation-aware reads from a reliable pending-state store, or use a synchronous write path for those cases.

## 7. Impact on Consistency Models

With write-behind, an **asynchronous window** exists between the API returning `ACCEPTED` and the database committing.

| Expected Level | Meaning | What Is Required |
| --- | --- | --- |
| **Eventual consistency** | Once the queue drains and updates stop, the source eventually reflects the new state | No lost queue messages, working workers, retry/reconciliation |
| **Read-your-writes** | Client sees its own update after acceptance | Shared/routed pending overlay or waiting for commit before reading |
| **Monotonic reads** | Client never sees a lower version after seeing a higher version | Version-aware reads, session tracking, or cache tier selection rules |
| **Strong consistency at commit** | When write reports success, authoritative source has committed | Post-commit acknowledgement; pure write-behind with early ACK does not satisfy this |

Note: if the cache continues returning a `PENDING` value yet the worker ultimately rejects the operation due to a constraint violation, the application must **roll back/mark rejected** in the cache and surface the accurate status to the user. Pre-enqueue format validation does not replace constraint, stock, or conflict checks at the source at commit time.

In particular, writers that **bypass the queue** increase conflict and overwrite risks. Establish a single write point or enforce versioning/transactions across all writers.

## 8. Batching and Coalescing: Two Distinct Ways to Reduce Source Writes

### 8.1. Batching Multiple Commands

Batching groups multiple operations to send to the source in one round trip or appropriate transaction:

```text
Queue: op1, op2, op3, op4, op5
Worker: flush batch [op1..op5] -> database
```

Benefits may include lower round-trip overhead, amortized transactions, and higher throughput. However:

- A failed batch needs **classification**: retrying the whole batch can duplicate processing if part of it committed.
- One failing command can block many valid commands without a batch-splitting policy.
- Oversized batches increase commit latency and worker memory, adding lock/transaction pressure on the database.
- Per-key ordering is not preserved if batches run in arbitrary parallel order.

A policy like `flush at 200 messages or after 100 ms` is only a starting point for tuning, not a universal optimal setting.

### 8.2. Coalescing Multiple Writes for the Same Key

If the business performs **full-state replacement**:

```text
SET brightness = 20
SET brightness = 45
SET brightness = 75

Desired final state: brightness = 75
```

Within a coalescing window, a worker may only need to write `75` if it is certain **intermediate states carry no business side effects to preserve**, per-key ordering is ensured, and the system need not emit separate outcomes for intermediate updates.

You cannot arbitrarily coalesce:

- `INCREMENT counter BY 1` if increments would be dropped.
- `DEBIT balance 100` or `RESERVE stock 1` because each operation has business effect.
- Events required to be preserved intact for auditing.
- Commands with distinct version/constraint conditions requiring individual outcomes.

**Durability of intake data must still be accounted for.** If coalescing happens only in RAM before commands are durably stored, a crash can lose acknowledged operations. A design can store commands in a durable log and coalesce at the worker; this reduces database writes without reducing log writes.

### 8.3. Load Reduction Numerical Example

Suppose a configuration engine receives `1,000 updates/second`, concentrated across `100 keys`. If within every 1-second window each key is updated multiple times and **only the final value matters**, a worker could write at most around `100 states/second` instead of 1,000—a **90%** reduction in source writes under this assumption.

That figure excludes the cost of writing 1,000 commands to the queue, holding pending states, retries, invalidation, and other constraints. If all 1,000 updates have distinct business effects, **you cannot conclude writes can drop to 100**.

## 9. TTL, Eviction, and Dirty Entries in Write-Behind

A **dirty/pending** entry is a value accepted at the buffer layer whose corresponding change has not yet been committed by the source.

A common mistake: applying cache TTL or eviction under read rules without checking whether **the write command has been durably stored**.

| Scenario | When Designed Incorrectly | Design to Aim For |
| --- | --- | --- |
| Pending value evicted from Caffeine | Can lose update if stored only in RAM | Durable queue/log retains command independent of cache age |
| Redis cache key TTL expires | Reads old source before worker flushes | Define pending reads or `ACCEPTED` state; do not promise read-your-writes unless satisfied |
| Older pending value overwrites newer value | Cache “regresses” | Versioning/sequence, conditional writes, and proper invalidation |
| Batch flush too slow | Queue backlog grows, source data stays stale long | Monitor lag, autoscale within source capacity, backpressure |
| Cache server restarts | Copies may vanish; queue may also lose items if shared with insufficient persistence | Separate queue durability requirements from cache memory, test recovery |

**TTL is not a timer guaranteeing successful flush.** An entry with a 5-minute TTL does not guarantee the worker wrote to the DB within 5 minutes; separate SLAs are needed for **accepted-to-commit latency**, timeouts, retries, and error states.

If choosing to store dirty state in the cache, there must be a mechanism **preventing loss of dirty state on eviction**, persisting before eviction, or recovering from a durable log. In many architectures, keeping pending operations in a queue separates these responsibilities more cleanly.

## 10. Retry, DLQ, Backpressure, and Failure Recovery

### 10.1. Retries Must Classify Errors

| Failure | Usually Appropriate Behavior |
| --- | --- |
| Database timeout or transient disconnect | Retry with backoff/jitter and limits |
| Retryable deadlock/serialization failure | Safely and idempotently retry transaction |
| Unrecoverable business constraint violation | Record `REJECTED`, surface final result; do not retry infinitely |
| Malformed schema / poison message | Quarantine in DLQ and alert |
| Worker committed but lost ACK | May redeliver; idempotency avoids applying twice |
| Queue/persistence failure | Stop acknowledging `ACCEPTED` when durability commitment cannot be met |

**A DLQ does not fix bugs by itself.** Someone or a mechanism must inspect, fix, and replay respecting order/version; replaying an old message wrongly can overwrite current data. A command rejected for conflict is not necessarily suited for a DLQ that blindly re-runs it forever.

### 10.2. Backpressure Is Mandatory When Intake Rate Exceeds Output Rate

Let:

- `λ`: new commands accepted per second.
- `μ`: commands processed by workers to a final outcome per second.
- `B`: current backlog.

Approximation over a measurement interval `Δt`:

```text
B_new ≈ max(0, B_old + (λ - μ) × Δt)
```

Example:

- API accepts `1,000 commands/second`.
- Workers process `800 commands/second`.
- Backlog grows by about `200 commands/second`.
- After `5 minutes`, starting from 0 at constant rates, backlog is roughly `60,000 commands`.
- If each message averages `2 KiB` of payload, raw data alone is about `117 MiB`, excluding indexes, overhead, replicas, and retention.

When the source is persistently slow, **merely increasing queue capacity only postpones the outage**. Apply backpressure: cap pending commands per tenant/endpoint, throttle intake, report temporary overload, scale workers when the source has headroom, or switch to synchronous/controlled-failure handling.

### 10.3. Recovery Procedures Must Exist

A minimum runbook answers:

1. When the queue is full or non-durable, does the API stop acknowledging new writes?
2. If a worker restarts, how are un-ACKed messages found and reprocessed?
3. When the same `operationId` is delivered multiple times, how long does deduplication live?
4. When the database recovers after an outage, how fast can queue draining ramp up without overloading it?
5. On poison messages or conflicts, how is `FAILED/REJECTED` updated for clients?
6. During replay, are per-aggregate ordering and prevention of overwriting newer versions guaranteed?
7. Is there reconciliation between **ACCEPTED**, **COMMITTED**, and **still pending** commands to detect lost messages?

Deliberately test: crash after enqueue, crash before commit, crash after commit before ACK, network partitions, queue failover, slow database, cache eviction, and DLQ replay.

## 11. Reference Implementation with Caffeine, Redis, and Spring Cache

These three technologies serve different parts of the design. Together, they **do not automatically form a safe write-behind pipeline**.

### 11.1. Caffeine: In-JVM Cache, Not a Durable Write Queue

Caffeine fits application-local caching with bounded keys and TTLs. It does not turn `put` calls into committed database writes if the app crashes.

Illustrative example storing pending status for fast single-instance reads:

```java
record PendingView<T>(
        T value,
        String operationId,
        String status
) {}

Cache<String, PendingView<DeviceSettings>> localView =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build();
```

The critical part is that **the write command is placed into a durable queue before the API acknowledges acceptance**. `localView` is merely an evictable read copy. Never treat Caffeine as the sole ledger of pending commands. With multiple instances, Caffeine on instance A does not synchronize pending values to instance B.

### 11.2. Redis: Shared Cache and Option of Redis Streams as a Queue

Redis can store cached keys, or use **Streams** as a queue. Illustrative command:

```text
XADD device-write-commands * operationId op-7dc2 aggregateKey settings:tenant-42:device-17 value 75
```

The application receives a stream ID after `XADD`, yet **receiving a stream ID does not prove required durability on node loss/failover**. Configure persistence/replication and acknowledgement mechanisms appropriately before returning `ACCEPTED`.

Consumer groups read messages, workers write the DB, and only then issue `XACK`; un-ACKed messages sit in the pending entries list and need claiming/recovery when a consumer dies. Control `XTRIM`/retention so unprocessed messages still needed by the system are not dropped. Parallel consumers do not automatically guarantee **commit ordering for the same aggregate**; add partitioning, coordination, or versioning.

If using Redis for both cache and streams, inspect `maxmemory` and eviction policies. **Never let normal cache-retention policies drop acknowledged write queues.** For high durability needs, run queues on infrastructure separated from cache.

### 11.3. Spring Cache: Annotations Do Not Implement Write-Behind

`@CachePut` typically updates a cache entry when a method is invoked, and `@CacheEvict` deletes cache entries under proxy rules; **they do not create durable queues or deferred commit workers**. The following illustrates the *intake path*:

```java
public record AcceptedWrite(String operationId, String status) {}

public AcceptedWrite acceptUpdate(UpdateCommand command) {
    validateRequest(command);

    // publishDurably must return only after the queue mechanism
    // confirms its committed durability level.
    durableQueue.publishDurably(
            command.aggregateKey(),
            command.operationId(),
            command);

    // Cache update is best effort only, not source of truth.
    try {
        pendingViewCache.put(command.aggregateKey(),
                new PendingView<>(command.newValue(),
                                  command.operationId(),
                                  "PENDING"));
    } catch (RuntimeException cacheFailure) {
        metrics.recordPendingViewFailure(cacheFailure);
    }

    return new AcceptedWrite(command.operationId(), "ACCEPTED");
}
```

The interfaces above are **Java-style pseudocode**, not actual Spring or Redis APIs. Workers need source transactions, `operationId` deduplication, version checks, final status, and post-commit ACK as earlier described. If writing the pending cache fails, the response can still be `ACCEPTED` because the queue succeeded, yet the application **must not promise** that immediate reads see the new value.

In Spring, you can assemble components like message broker clients, transaction services, repositories, schedulers, and Redis/Caffeine cache providers. `@Transactional` guarantees transactions only across managed resources; it **does not automatically create an atomic transaction between a database and an independent broker**.

## 12. Measuring Operational Effectiveness Meaningfully

Write-behind can improve **intake latency** while increasing **latency to commit**. Therefore report these two latencies separately, avoiding a single average that makes the system look uniformly faster.

| Metric | Meaning | Alert Signal |
| --- | --- | --- |
| **Accepted latency p50/p95/p99** | Time from request until queue confirms acceptance | Slow enqueue, queue overload |
| **Accepted-to-commit p50/p95/p99** | Time from acceptance until source commit | Long pending data, freshness SLA missed |
| **Queue backlog (count/bytes)** | Count/size of pending commands | Intake exceeds processing capacity |
| **Oldest pending age** | Age of oldest unfinished command | Stuck message, poison message, or slow partition |
| **Enqueue/commit rate** | Intake rate and final processing rate | Persistent divergence, growing backlog |
| **Retry, duplicate, DLQ, failed rate** | Pipeline reliability | Prolonged errors, conflicts, infinite retries |
| **Source write QPS and transaction cost** | Reduction in database write load | Only batch/coalesce reliably lowers write counts |
| **Read-after-write inconsistency** | Share of reads observing stale state relative to accepted commands | Read-after-write guarantee unmet |
| **Cache hit/miss, eviction, memory** | Cache layer efficiency and cost | Pending view evicted, old values served |
| **Reconciliation mismatch** | ACCEPTED commands lacking final outcome or mismatched with DB | Risk of data/log loss and write failures |

Beyond p95/p99, check distributions by **tenant, domain, hot aggregate, and partition**. One extremely hot key can stall a partition even if queue-wide average latency looks healthy.

### 12.1. Before-and-After Comparisons Require Equal Conditions

For example, with a workload of coalescible state updates:

- Before: 1,000 write requests/sec, each waiting on database; response latency p95 is 180 ms.
- After: 1,000 requests/sec written to a durable queue; `ACCEPTED` p95 is 20 ms.
- Yet accepted-to-commit p95 is 1.5 seconds and updates lacking final outcomes must be tracked.

You may state **intake latency decreased** under those assumptions; never claim “database always writes faster” or “all changes finished in 20 ms”. Verify zero data loss, met freshness bounds, and that queue/worker costs do not outweigh benefits.

### 12.2. Setting SLAs for Latency and Pending States

A contract may specify:

- `ACCEPTED` only after durable enqueue; return `operationId` for lookup.
- Normally, 99% of commands reach `COMMITTED` within 5 seconds (illustrative target).
- When the queue cannot guarantee durability, temporarily reject intake rather than returning false success.
- On conflict or unrecoverable error, transition command to `REJECTED/FAILED` with notification.
- Enforce backlog limits and alert when `oldest pending age` exceeds budget.

These are **illustrative operational targets**; actual thresholds must be driven by business needs, data source capacity, and failure scenarios.

## 13. Case Study Exercise

A device configuration service receives **1,000 change operations/second**. There are 100 active devices; each `SET brightness` operation replaces the prior value. The team wants to move from write-through to write-behind. Workers write durably to the DB, and the queue persists accepted messages durably. While the database is slow, the queue intake rate is `1,000 commands/second`, whereas workers process only `800 commands/second`.

**Questions:**

1. When the API returns `202 Accepted`, has the new value committed to the database yet? What mechanism does the client need to learn the final outcome?
2. If the team only writes the value into Caffeine first and returns success, what failure happens when the JVM crashes?
3. Why can coalescing reduce database writes for `SET brightness`, yet cannot drop `INCREMENT balance` commands?
4. Starting from 0 backlog, after 5 minutes at these intake/drain rates, roughly how many messages remain queued?
5. If each message averages 2 KiB, roughly how much raw payload data does this backlog hold?
6. Worker A committed a command but crashed before ACK, and the queue redelivers that message: what is needed to avoid applying it twice?
7. If the second update command finishes before the first command for the same device, what mechanism prevents regression?
8. Pending cache expires by TTL before the worker writes the source: does TTL alone guarantee zero data loss and read-your-writes?
9. Which metrics indicate that faster API responses are trading off against excessive commit wait times?
10. If the system uses Spring Cache + Redis, are `@CachePut` and `@CacheEvict` enough to build a reliable write-behind pipeline?

**Reference Hints:**

- `202` should denote **accepted for processing**; requires `operationId` and `PENDING/COMMITTED/REJECTED` states.
- Caffeine lives only in RAM; losing the process before flush can lose operations lacking a durable queue.
- `SET` needs only the final state **when no intermediate side effects are required**; `INCREMENT`, transactions, or audits may not be coalesced.
- Backlog grows about `1,000 - 800 = 200 messages/second`; 5 minutes is `300 seconds`, yielding `200 × 300 = 60,000 messages`.
- Raw payload data is `60,000 × 2 KiB = 120,000 KiB ≈ 117.2 MiB`, excluding overhead and replication.
- Durable deduplication by `operationId` inside the same source transaction plus post-commit ACK prevents duplicate application.
- Per-aggregate routing, ordered processing, and/or database version checks prevent regression.
- Cache TTL/eviction is not a command durability mechanism. Read-your-writes requires a pending overlay or waiting for commit per dedicated design.
- Watch **accepted-to-commit p95/p99, oldest pending age, backlog, retry/DLQ, and read-after-write divergence**.
- Spring Cache manages cache operations; you also need a durable queue/log, workers, source transactions, idempotency, state tracking, and recovery mechanisms.

## Key Takeaways

**Write-behind reduces intake latency by deferring writes to the authoritative source; it turns pending data consistency and durability into design responsibilities.** Distinguish `ACCEPTED` from `COMMITTED`, persist operations into an appropriate durable mechanism before acknowledging, process each operation with explicit ordering/versioning and idempotency, and ACK only after source commit. Batching/coalescing is valid only when business semantics are preserved. Cache TTL and eviction do not replace a durable queue; retries, DLQs, backpressure, and reconciliation are integral to the system. Caffeine, Redis, and Spring Cache can serve parts of the architecture, yet you must design the deferred write path yourself and verify it with metrics on **intake latency, commit latency, source load, capacity, and correctness**.
