# Coalescing Multiple Writes and the Trade-Off of Lost Updates

## 1. Context: Why Do Applications Want to Coalesce Writes?

In systems using caching, a single entity can change many times within a short span. If every change immediately sends a write to the database or origin service, the system pays connection, query, disk write, and synchronization costs repeatedly. **Write coalescing** and **batch writing** reduce costly operations by grouping changes before sending them to the destination.

In exchange, if the application **responds with success before updates are durably persisted**, buffered changes can be lost if the process or server fails. Furthermore, if coalesced incorrectly, a valid change can be overwritten by another even without any infrastructure failure.

This lesson belongs to the **Write Strategies** chapter of the **DATA_CACHING** module: learning to design caches to cut latency and data source load while controlling correctness, freshness, and capacity. The focus is understanding **when coalescing multiple writes is allowed, when lost updates threaten, and how to operate the mechanism**. Examples with Caffeine, Redis, and Spring Cache at the end distinguish cache tool capabilities from data-source persistence mechanisms.

After this lesson, you should be able to explain:

- The difference between **coalescing states of the same key**, **aggregating delta mutations**, and **batching multiple records into one write**.
- The relationship between **write-behind/write-back**, success acknowledgement timing (*acknowledgement*), and durability (*durability*).
- Two common types of lost updates: **losing unflushed buffer data on crashes** and **overwrites from concurrency or out-of-order execution**.
- How to choose flush policies, retries, idempotency, buffer caps, and monitoring metrics to balance performance against risk.

## 2. Three Techniques Commonly Grouped Under “Write Coalescing”

The following optimizations share the goal of cutting write cost, yet **do not share the same data semantics**:

| Technique | What Happens to Writes | When Suitable | Core Risk |
| --- | --- | --- | --- |
| **Per-key state coalescing** (*coalescing, last value wins*) | Successive values for the same key are replaced by the latest value before flush | Only the final state matters, e.g. UI preferences | Drops intermediate states; dangerous if every event carries meaning |
| **Delta aggregation** (*delta aggregation*) | Multiple changes merge into an equivalent operation, e.g. `+1 +1 +1 = +3` | Counters or aggregate stats with associative operations | Miscounts if aggregated unsafely or if batches replay twice |
| **Batch writing** (*batching*) | Retains individual changes/records and sends many items in one write trip | Want to amortize connection and command overhead | Large batches wait longer; partial failures and complex retries |

**Batch writing does not necessarily discard any change.** By contrast, with per-key state coalescing, the application deliberately drops prior states because only the final state is needed. This “dropping” can align with business rules, yet must never be applied mechanically to every kind of data.

### 2.1. Example: Final State of a Key

A user repeatedly changes the theme for account `user-17`:

| Time | Write Request | Buffer Waiting to Flush to Source |
| --- | --- | --- |
| `t = 0 ms` | `theme = light` | `light` |
| `t = 80 ms` | `theme = dark` | `dark` (replaces `light`) |
| `t = 140 ms` | `theme = system` | `system` (replaces `dark`) |
| `t = 500 ms` | Flush | Writes `theme = system` to source |

If the business cares only about the **current theme selection**, writing `system` once equals the final state of all three consecutive writes. There is no need to persist every superseded choice.

However, if an audit log must show **what the user changed and when**, writing only `system` loses two historical events. In that case, store events separately or use a durable logging mechanism.

### 2.2. Example: Aggregating Counters

Suppose a product page is viewed three more times. If you only take the last result of three `count = old + 1` updates, bad concurrency can make the counter rise by only one. Better is expressing events as **deltas**:

```text
Event A: views:+1
Event B: views:+1
Event C: views:+1

Aggregated buffer: views:+3
Flush: increment source counter by 3, exactly once
```

A crucial condition is that merging **preserves the meaning of every event**. Integer addition for view counts often fits if sync lag is acceptable; e-wallet balances or accounting ledgers demand much stronger constraints and durability.

## 3. Where Does Write Coalescing Appear in Cache Strategies?

Two strategies commonly compared are **write-through** and **write-behind** (also called **write-back** in many references).

| Aspect | Write-Through | Write-Behind / Write-Back |
| --- | --- | --- |
| When source is written | Inside the request path before acknowledging success per policy | Later, via a buffer and flush task |
| Write latency observed by caller | Typically higher due to waiting on source | Typically lower because only buffer/cache is written initially |
| Opportunity to coalesce changes | Limited if each request must commit separately | High when multiple updates hit the same key before flush |
| Risk of losing acknowledged data | Lower if acknowledgement waits for durable source commit | Present if acknowledged before buffered content is durably stored |
| Freshness of data source | Source updates directly on write path | Source may lag cache for an interval |
| Implementation cost | Relatively simple | Must handle buffers, flush schedules, errors, retries, ordering, crashes, monitoring |

This is a **conceptual model**, not a default library guarantee. A system can **batch while still awaiting source commit before returning success**; batching then does not automatically introduce early-ACK risk. Likewise, write-behind can use a **durable queue**: requests are acknowledged once write intent enters a durable log/queue, even though the primary data syncs later.

Diagram illustrating a write-behind flow with an in-memory buffer:

```mermaid
flowchart TD
    A["Application writes new state"] --> B["Update cache/buffer per key"]
    B --> C["Return ACK: accepted into buffer"]
    B --> D{"Flush interval reached?"}
    D -->|No| E["Keep receiving and coalescing changes"]
    E --> D
    D -->|Yes| F["Take snapshot/batch pending write"]
    F --> G["Write to data source"]
    G --> H{"Source confirms commit?"}
    H -->|Yes| I["Mark batch synchronized"]
    H -->|No| J["Retain batch for retry / alert error"]
    J --> G
```

**The ACK at step C only signifies “accepted into buffer”**, not that data is durably persisted at the source. If the business wants to report “safely saved”, clearly define which commit point is actually guaranteed.

## 4. Trade-Off: Fewer Writes While Opening a Data Loss Window

Suppose 10,000 update requests arrive in one second, all touching just 200 distinct state keys. Without coalescing, if every request triggers a source write, 10,000 writes occur. If one flush cycle only needs to write each key's final state, ideally **at most 200 state writes** are needed.

```text
Un-coalesced writes:         10,000
Keys to write on flush:         200
Writes eliminated:            9,800
Illustrative reduction ratio:   98%
```

These numbers are illustrative. Real results depend on key distribution, flush frequency, batching, errors/retries, check overhead, and operations actually reaching the source. **Reducing command counts does not automatically mean reducing total time by 98%.**

### 4.1. Update Loss Window on Crash

Consider a service updating `theme` with an in-RAM buffer flushed every 5 seconds:

```mermaid
sequenceDiagram
    participant U as User
    participant A as App / RAM
    participant DB as Data source
    U->>A: Change theme = dark
    A-->>U: ACK (accepted, not yet durable)
    Note over A,DB: Waiting to flush
    Note over A: Process crashes before flush
    U->>A: Read back after restart
    A->>DB: Load theme from source
    DB-->>A: Old theme
    A-->>U: Returns old theme
```

The user saw a success response, yet the new change lived only in RAM; if RAM is lost before flush, **final state at the source remains the old state**. This is a **lost update due to losing buffer contents before commit**.

When flushes run on schedule without error, unpersisted changes roughly span from the last commit to the next. Yet **5 seconds is not a guaranteed data-loss bound**: slow networks, overloaded sources, prolonged retries, and buffer backlogs can all stretch this window.

### 4.2. Lost Updates Even Without Infrastructure Failures

Suppose two threads update counter `count = 10` via *read-modify-write*:

```text
Thread A reads count = 10
Thread B reads count = 10
Thread A prepares to write 11
Thread B prepares to write 11
Thread A writes 11
Thread B writes 11

Actual result: 11
Correct result after two increments: 12
```

This is a **lost update from concurrent contention**. “Keep last write” buffer coalescing does not fix this bug: the final result stays `11`, losing an increment. You need atomic addition or delta storage for safe accumulation, combined with safe replay handling at flush time.

Another bug is **out-of-order writes**: an older batch reaches the source after a newer batch and overwrites the newer state. For data requiring ordering, enforce per-key order or use versioning/conditional writes (*optimistic concurrency control*) to reject stale writes.

## 5. Conditions Allowing Coalescing: Understanding Data Semantics

Before implementing, classify write operations:

| Data Type | How to Coalesce? | Conditions to Verify |
| --- | --- | --- |
| Display preferences, draft state | Keep final state per key | Is losing a few seconds of edits on a crash acceptable? |
| View counters, approximate stats | Accumulate deltas then flush | Are slight lags/errors tolerated? Could retries double-count? |
| User profile updates | Can coalesce per field if policy allows | Could concurrent writes overwrite, skip version checks, or lose independent edits? |
| Inventory | Optimize only with explicit transactions, reservations, and source of truth | Is there risk of overselling or losing stock units? |
| Payment transactions, balances, audit logs | Never discard confirmed events; prioritize durable writes and correctness | Must every movement be persisted, reconciled, and traced? |

Only use “keep latest value” when **intermediate states truly have no business significance**. If changes are events (`purchase`, `debit`, `reservation`) or carry side effects, persist individual events or an aggregate representation that is **mathematically and business-wise equivalent**, rather than merely keeping the final command.

An optimization decision must consider together:

1. **Acceptable latency** when users write and read back data.
2. **RPO** (*recovery point objective*): maximum acceptable data amount/time lost after an incident. If confirmed actions require RPO = 0, an uncommitted RAM buffer is insufficient.
3. **Data source freshness:** other systems may query the database directly while new data sits only in cache.
4. **Memory and source load:** large buffers can reduce writes, yet add memory pressure, swell backlogs, and lengthen flushes.

## 6. Designing Flush Cycles and Error Handling

**Flushing** pushes a set of pending changes to the target store. Flushes can trigger on elapsed time, item count thresholds, memory bounds, controlled shutdown, or explicit business triggers.

### 6.1. Choosing Flush Thresholds

| Policy | Benefit | Trade-Off |
| --- | --- | --- |
| Very frequent flushing | Limits backlog and divergence from source | Fewer coalescing opportunities; more source writes |
| Long periodic flushing | Multiple updates to the same key coalesce well | Increases dirty data age and risk window |
| Flush by item/capacity count | Controls buffer size | Can wait long under low traffic |
| Hybrid time + count + memory limit | Balances batch age and size | Requires monitoring load pressure and failure modes |

Example: flush when **500 dirty keys accumulate or after 2 seconds**, whichever comes first. This is only an illustrative configuration, not a universal recommendation. A 2-second interval does not guarantee an item commits within 2 seconds if flushing fails or backs up.

### 6.2. Logically Safe Batch Processing Rules

The steps below are **pseudocode**, intentionally API-independent:

```text
onEvent(key, delta):
    if bufferOverCapacity():
        applyBackpressureOrReject()       // do not accept unboundedly
    else:
        activeBuffer.atomicAdd(key, delta)
        acknowledge("accepted_in_memory") // durability not guaranteed

onFlushTrigger():
    batch = activeBuffer.swapWithEmptyAtomically()
    if batch.isEmpty():
        return

    batchId = newUniqueBatchId()
    retryBuffer.keep(batchId, batch)       // retain until commit succeeds
    submitForFlush(batchId, batch)

submitForFlush(batchId, batch):
    try:
        source.applyDeltaOnce(batchId, batch) // transactional + dedup
        retryBuffer.remove(batchId)           // delete only after source ACK
    catch transientError:
        scheduleRetryWithBackoff(batchId, batch)
```

In this illustration:

- `atomicAdd` prevents losing deltas when multiple threads update the same key.
- `swapWithEmptyAtomically` isolates the old batch so new changes continue entering a clean buffer; two threads must never steal or mix batches.
- `retryBuffer` must preserve the same `batchId` on retries rather than generating a new ID each attempt. If the source committed yet the ACK vanished, retries arrive with the same ID.
- `applyDeltaOnce` **is not a built-in API**: it is a design requirement, implemented via a transaction storing `batchId` alongside the atomic source update, or equivalent deduplication. Without it, retries can increment counters twice.
- Both `activeBuffer` and `retryBuffer` here live in RAM. On a crash, accepted data can still be lost; adding retries and deduplication **does not turn RAM into durable storage**.

This pseudocode best expresses **delta aggregation**. For **keep-last-state**, also track per-key ordering/versions and remove pending items only once the matching version commits; never accidentally erase a fresh update that arrived while an older batch was flushing.

### 6.3. Retries Must Pair with Idempotency

A flush can hit a state where the source **committed** yet the application **missed the ACK** due to network loss. Blindly replaying `INCREMENT count BY 3` without checks can push the counter to 6. Thus:

- **Absolute state writes** like `theme = dark` are relatively easy to replay, yet still require preventing older batches from overwriting newer ones.
- **Delta writes** like `views += 3` are normally **non-idempotent**; deduplicate by event/batch ID atomically with the data update.
- **Partial batch writes** require knowing which items committed to retry accurately, or using transactional writes matching source capabilities.

Cap retry counts, use *exponential backoff*, alert on backlogs, and define prolonged-failure handling before production rollout.

## 7. Ways to Reduce Data Loss Risk

Each measure mitigates a different failure class; no single flag guarantees everything:

| Measure | Risk Reduced | Limitation |
| --- | --- | --- |
| Early or multi-threshold flush | Shrinks wait time and unsynced buffer size | Cannot eliminate crash risk before commit |
| **Durable queue / write-ahead log** before ACK | Recovers write intent after process crashes | Must verify actual log durability, write ACKs, and dedup |
| Per-key versions/write conditions | Prevents stale batches overwriting newer state | Requires consistent versioning across processes and restarts |
| Atomic ops or proper delta accumulation | Avoids lost increments/decrements under contention | Does not prevent duplicate replays if source already committed |
| Idempotency keys / transactions | Avoids reapplying committed batches | ID check and data update must share the same atomic boundary |
| Backpressure and buffer limits | Prevents OOM when source slows or goes down | Can block, reject, or increase latency for requests |
| Batch-age monitoring and reconciliation | Detects sync lag, divergence, and silent errors | Detection does not recover already-lost data |

If the business requires **zero loss of acknowledged updates**, one design direction is:

```mermaid
flowchart LR
    A["Receive change"] --> B["Write intent to durable log/queue"]
    B --> C{"Durability confirmed?"}
    C -->|Yes| D["ACK to caller"]
    C -->|No| E["Report error / controlled retry"]
    D --> F["Consumer reads log, coalesces when valid"]
    F --> G["Write source with idempotency / version control"]
    G --> H["Mark processed and monitor backlog"]
```

In this architecture, “durably received” rests on the **queue's actual durability** and sync policy. The data source may still lag when the caller receives ACK, so publish clear consistency contracts and how latest data is read. For events requiring full history, the durable log retains **every event**, while aggregation merely optimizes writes to the destination.

## 8. Relating Caffeine, Redis, and Spring Cache

### 8.1. Caffeine: Fast RAM Cache, Not a Durable Log

Caffeine suits local Java caching with bounded capacity and expirations. Example:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

cache.put("preferences:user-17:theme", "dark");
cache.put("preferences:user-17:theme", "system");
```

At the cache level, the same key now holds `system`; `dark` was replaced. Yet two `put` calls **do not automatically write to the database**. For write-behind, the app still needs dirty tracking, flush workers, error handling, and durability policies. Never assume Caffeine persists entries on eviction or expiration. Storing changes only in cache and letting eviction drop them before flush loses uncommitted updates.

### 8.2. Redis: Shared Cache Does Not Auto-Sync the Data Source

Redis lets multiple application instances share cache keys. Two commands:

```redis
SET preferences:user-17:theme dark
SET preferences:user-17:theme system
GET preferences:user-17:theme
```

normally return `system` after both `SET`s succeed without intervening edits. Yet **Redis accepting SET does not mean the source database committed**. When Redis buffers ahead of a source, the system needs its own flush pipeline.

Redis offers persistence modes like RDB and AOF with varying durability depending on configuration; they govern **internal Redis data recovery**, not business source updates. Redis Streams can serve in an event-queue architecture, yet still require consumer ACKs, replays, deduplication, and storage-level durability checks.

### 8.3. Spring Cache: Cache Annotations Do Not Create a Write-Behind Queue

Spring Cache provides abstractions like `@Cacheable`, `@CachePut`, and `@CacheEvict`. Example:

```java
@CachePut(cacheNames = "userThemes", key = "#userId")
public String updateCachedTheme(String userId, String theme) {
    return theme;
}
```

Under a valid Spring Cache setup, this places the return value in cache under `userId` when intercepted. **It does not write to a database**, batch, or ensure updates are durably persisted. Repository saves, transactions, and write-behind mechanics must be implemented explicitly.

When using Spring Cache with Redis or Caffeine, correctness also depends on the provider, TTL/eviction, serialization, proxy invocation, and invalidation rules. Never confuse **“updated cache”** with **“updated source data”**.

## 9. Measuring Operational Effectiveness and Detecting Risk

To evaluate write coalescing, measure both **load-reduction benefits** and **backlog/risk exposure**:

| Metric | Meaning |
| --- | --- |
| `incoming_write_events_per_second` | Incoming change rate before coalescing |
| `source_write_operations_per_second` | Operations actually written to source |
| **Coalescing ratio** | Fraction of writes avoided: `1 − source_writes / incoming_writes`, valid only when both match in scope |
| `pending_keys` / `pending_events` | Unsynchronized keys or events |
| `oldest_pending_age_seconds` | Age of oldest waiting change; critical when source errors |
| `flush_batch_size`, `flush_latency` | Batch size and flush duration (inspect p95/p99 too) |
| `flush_failures`, `retry_count` | Failure and replay rates |
| `buffer_memory_bytes` / `backpressure_count` | RAM pressure and throttling frequency |
| `source_cache_divergence` | Gap between cache and source measured via appropriate checks |

For instance, if 12,000 input changes coalesce into 1,200 source writes over the same window and workload type, the write reduction is `1 − 1,200 / 12,000 = 90%`. Yet if `oldest_pending_age_seconds` climbs steadily from 2 seconds to 40 seconds, write-count gains may hide **falling-behind flushes**. Alert when pending age, buffer size, or error rates cross business thresholds.

When testing, drive repeated updates on the same keys and compare source writes, ACK latency, and backlogs across flush intervals. Then inject controlled faults: kill the process **before flush**, drop the network **after source commit yet before ACK**, slow down the source, and let two threads write concurrently to the same key. Each scenario needs clear assertions on final data, application count, and recovery.

## 10. Case Study Exercises

**Scenario A — UI Preferences.** A user switches themes 8 times in 1 second. The system needs only the final choice; RPO for UI preferences can tolerate a few seconds. You can coalesce by `userId`, flush only the final value, and monitor pending age. Clearly inform users that an “accepted” response may not mean “durably saved”.

**Scenario B — Product Views.** One product gets 1,000 views in 1 second. Coalescing via `delta = +1000` sharply cuts source writes; yet atomic buffer increments and `batchId` retry protection are required to avoid double counting. If approximate stats suffice, durability rules can be lighter; if used for ad billing, reconciliation needs to be far stricter.

**Scenario C — Inventory Deduction.** Two shoppers buy a product with only one unit left. Never solve this by last-write-wins in RAM: both requests could be acknowledged while the source records only one change. Use transactions or concurrency-controlled reservations at the source of truth; cache primarily accelerates reads and must be updated/invalidated appropriately.

### Self-Check Questions

1. If three writes `A → B → C` hit the same key before flush, when is writing only `C` valid?
2. Why shouldn't three counter increments be optimized by keeping the final result of three `old + 1` writes under concurrent reads/writes?
3. Does a buffer flushing every 2 seconds guarantee losing no more than 2 seconds of data during a prolonged source outage?
4. Why can retrying a `views += 100` batch corrupt counts, and what condition makes retries safe?
5. After Caffeine `cache.put()` or Redis `SET` succeeds, can you conclude the source database record changed?

**Answer hints:** (1) When the business cares only about final state and ordering is controlled. (2) Two threads can read the same old value and overwrite one increment; atomic delta accumulation or equivalent is needed. (3) No; flush failures/backlogs can stretch unboundedly if unhandled. (4) Addition is non-idempotent; requires a batch/event ID and effectively-once execution, usually via deduplication inside the same write transaction. (5) No; cache updates and source commits are separate operations.

Write coalescing reduces cost **when changes can be combined accurately under business semantics**. Every choice must carry explicit commitments on ACK timing, where durability lives, sync delay bounds, and failure recovery. Effectiveness is meaningful only when reduced writes still uphold correctness, freshness, and recoverability.
