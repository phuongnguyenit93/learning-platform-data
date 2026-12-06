# Preserving Ordering and Idempotency in Deferred Writes

> **Module:** DATA_CACHING · **Chapter:** Write Strategies

**Deferred writes** (*write-behind* or *write-back*) are a strategy in which the application accepts and buffers changes, then writes them asynchronously to the canonical data source. This can reduce write response latency, coalesce repeated updates, and lower load on the data source. In exchange, between the time the application acknowledges a change and the time the database persists it, an **unsynchronized window** exists. During this window, write tasks can arrive out of order, be redelivered multiple times, be delayed, or be lost due to failures.

Two properties determine the correctness of write-behind:

- **Ordering preservation:** older updates do not overwrite newer state; dependent operations are processed in the defined business order.
- **Idempotency:** reapplying the **same operation** due to retries, redeliveries, or worker restarts produces no extra business side effects.

These two properties complement each other. Processing events in order can still increment stock twice if the same message is redelivered; preventing duplicate processing can still regress data if workers finish out of order.

In the **DATA_CACHING** module, we design caches to reduce latency and source load while controlling correctness, freshness, and capacity. This lesson connects write strategies to cache keys, TTL, eviction, invalidation, distributed caching, Caffeine, Redis, Spring Cache, and operational effectiveness metrics.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain write-behind and distinguish **received**, **durably recorded intent**, and **source committed**.
2. Choose an appropriate ordering scope: per object, aggregate, or across related entities.
3. Use monotonically increasing versions, DB constraints, and per-key consumers to prevent backward overwrites.
4. Distinguish snapshots, patches, and deltas; determine when multiple writes can be coalesced.
5. Use operation IDs and transactions to ensure retries do not create duplicate effects.
6. Plan handling for crashes, backlogs, cache outages, replays, and metric-based verification.

## 2. Why Can't You Just Update Cache and Write DB Later?

Suppose a product has states:

~~~text
Version 101: name="Keyboard A", status=ACTIVE
Version 102: name="Keyboard B", status=ACTIVE
Version 103: name="Keyboard B", status=HIDDEN
~~~

The API writes the new states to cache in order 101 → 102 → 103 and enqueues DB updates. However, workers execute:

~~~text
Worker A starts processing v101, slows down.
Worker B processes v103, commits DB successfully.
Worker A resumes, writes v101 to DB.
DB ends up at v101 while cache sits at v103.
~~~

If the queue holds `quantity += 1` instead of a full snapshot, a worker can commit successfully and die before ACKing the message. The broker redelivers the same command, and the system can **increment twice**. Therefore both ordering and duplicate application must be guarded against.

### 2.1. Comparing Write Strategies

| Strategy | Main Approach | Advantages | Risks to Manage |
| --- | --- | --- | --- |
| **Write-through** | Writes cache and source in a controlled synchronous path | Can confirm source before returning success | Write path waits on source; failures between cache and DB |
| **Write-around** | Writes source first; cache refreshed on read path | Avoids populating cache with write-only data | Invalidation, post-write cache misses |
| **Cache-aside write + evict** | Writes DB then deletes related entries | Clear authoritative source | Races with in-flight loaders, stale data across cache tiers |
| **Write-behind** | Buffers write intent; worker writes to source later | Can lower latency and coalesce updates | Ordering, duplicates, lost operations, backlogs, eventual consistency |

**Spring Cache `@CachePut` does not create a durable write queue.** Caffeine is a JVM-local cache and does not flush data to a DB by default. Redis can store caches or messages, yet does not form atomic transactions with PostgreSQL. Reliable deferred write mechanisms must be designed beyond bare cache operations.

## 3. Write Flow and the Meaning of ACK

~~~mermaid
sequenceDiagram
    participant Client
    participant API
    participant Cache
    participant Log as Durable log/queue
    participant Writer
    participant DB
    Client->>API: Send operation with operationId
    API->>API: Validate, authorize, assign version
    API->>Log: Write intent + version to log
    Log-->>API: Confirm durability per contract
    API->>Cache: Update/mark pending status
    API-->>Client: Async accepted ACK
    Log->>Writer: Deliver event (may duplicate)
    Writer->>DB: Transaction + version fence / dedup
    DB-->>Writer: Commit succeeded
    Writer-->>Log: Completion ACK
    Writer->>Cache: Refresh/invalidate per policy
~~~

The diagram shows **responsibilities**; it does not imply log writes, cache updates, and client ACKs form a single transaction. If the log succeeds yet cache update fails, the system needs an appropriate response and recovery policy. If the cache updates first yet log writing fails, an operation that could vanish on restart must not be acknowledged.

### 3.1. Three Distinct State Milestones

1. **Received:** application received the request but has no commitment to persist the intent.
2. **Durably accepted:** intent was confirmed by the queue/log at its configured durability level and can be replayed on worker failures within the committed failure model.
3. **Source committed:** worker finished writing and the database confirmed the transaction.

An API ACKing at milestone 2 should convey **“accepted, pending processing”** semantics; `202 Accepted` is a common HTTP choice. The ACK must not mislead clients into thinking data is already persisted in the DB at milestone 3. The contract should expose pending/success/failure observability if business workflows care about commit timing.

### 3.2. Durability of the Buffering Store

~~~text
t0: API writes new state to RAM or Redis cache
t1: API returns success
t2: Process or Redis loses unpersisted data
t3: DB never received change, no event left to replay
~~~

A successful `cache.put` or Redis `SET` **does not prove** the intent reached required durability. Redis has specific persistence/replication policies whose config, ACK point, and failover behavior must be checked; local Caffeine can lose all data when the process dies. If the business cannot tolerate losing ACKed operations (such as charging money, committed stock deductions, or granting permissions), use a reliable intent store or synchronous source writes per contract.

## 4. Preserving Ordering: Defining the Right Scope

In distributed systems, enforcing a **global** total order across all events usually hurts parallelism. In practice, many cases only require **ordering per entity or aggregate**.

| Scope | Example | Requirement |
| --- | --- | --- |
| Per key | `tenant:17:product:735` | Newer snapshot is not overwritten by older snapshot |
| Per aggregate | `tenant:17:cart:9001` | Add/edit/remove items follow cart action sequence |
| Per order | `order:456` | State transitions obey the state machine |
| Multi-aggregate | Transferring stock between two warehouses | Needs cross-entity transactions/business invariants |

**Monotonically increasing versions** should be issued by an authoritative point within the ordering scope—such as a DB version, per-aggregate sequence, or suitable log position. Never rely solely on wall clocks from multiple instances for ordering: clocks drift, milliseconds collide, and emission time differs from commit time. UUIDs identify items without indicating which event is newer.

### 4.1. Partitioning by Aggregate Key

For queues guaranteeing per-partition ordering, a partition key:

~~~text
partitionKey = tenantId + ":" + aggregateId
~~~

routes events for the same aggregate to the same partition so consumers can process sequentially. Still account for concurrent producers, retries/rebalances, parallel consumer handlers, and DB updates bypassing the queue. Partition ordering guarantees only what the queue system and config commit to; a **DB version fence** remains the final safeguard against backward overwrites for snapshots.

## 5. Snapshots, Patches, and Deltas Have Different Semantics

### 5.1. Snapshot: Setting Complete State

~~~json
{
  "eventId": "evt-103",
  "aggregateKey": "tenant:17:product:735",
  "version": 103,
  "kind": "PRODUCT_SNAPSHOT",
  "state": {
    "name": "Keyboard B",
    "status": "HIDDEN"
  }
}
~~~

If snapshot `103` contains the **entire state** of the projection, you can allow 103 to be written even if 102 has not arrived yet, and reject 102 when it arrives late. Rule:

~~~text
if incoming.version > stored.version:
    replace full stored snapshot
else:
    ignore stale/duplicate version, monitor unexpected conflicts
~~~

Snapshots for the same key can be coalesced to write only the final state **when** intermediate states need no audit or side effects. Verify that snapshots are genuinely self-contained and versions are issued authoritatively.

### 5.2. Patch: Modifying Partial State

~~~json
{"eventId":"evt-102","version":102,"kind":"PATCH","changes":{"name":"Keyboard B"}}
~~~

If 103 only changes `status`, skipping patch v102 leaves the DB with the final status yet the old name. With patches, jumping directly from version 101 to 103 **can be unsafe**. Preserve strict ordering or recompute the full snapshot from a trusted source.

### 5.3. Delta: Executing a Business Effect

~~~json
{
  "eventId": "evt-456",
  "operationId": "order-456:item-1:decrease",
  "aggregateKey": "tenant:17:inventory:735",
  "sequence": 104,
  "kind": "STOCK_DELTA",
  "delta": -2
}
~~~

A delta `stock -= 2` **is not idempotent** if executed verbatim twice. Each delta must take effect once. If a prior sequence is missing, never arbitrarily skip an operation just because a higher sequence arrived.

| Payload Kind | Can Skip Older If Newer Arrives First? | Primary Protection |
| --- | --- | --- |
| **Full** snapshot | Possibly, if only final state is needed | Version fence |
| Field-level patch | Usually no if patches depend on each other | Sequence and expected version |
| Stock add/subtract command | No if each command is a business change | Operation ID, transaction dedup, invariants, and ordering |
| State transition | No if each valid state must be traversed | Expected state/version + transaction |

### 5.4. Not All Deltas Can Be Coalesced

~~~text
Snapshot v101: name=A
Snapshot v102: name=B
Snapshot v103: name=C
=> may keep only v103 if contract needs only final state.

Event 201: charge payment
Event 202: grant entitlement
Event 203: refund payment
=> cannot erase history 201/202 and record only "refunded".
~~~

Coalescing reduces DB writes, yet is valid only when it preserves invariants, audit trails, payments, and required side effects.

## 6. Preventing Snapshot Regression with a PostgreSQL Version Fence

Suppose a projection table holds one latest snapshot per product and every event is a **full** snapshot of that projection.

~~~sql
CREATE TABLE product_projection (
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    version BIGINT NOT NULL,
    name TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (tenant_id, product_id)
);
~~~

The writer writes conditionally inside the DB:

~~~sql
INSERT INTO product_projection
    (tenant_id, product_id, version, name, status)
VALUES
    (:tenantId, :productId, :version, :name, :status)
ON CONFLICT (tenant_id, product_id)
DO UPDATE SET
    version = EXCLUDED.version,
    name = EXCLUDED.name,
    status = EXCLUDED.status
WHERE product_projection.version < EXCLUDED.version;
~~~

| Stored Version | Event Version | Result |
| ---: | ---: | --- |
| 101 | 102 | Accepts and commits v102 |
| 103 | 102 | Rejects stale update |
| 103 | 103 | No change |

This statement avoids the race of `SELECT version` followed by an unconditional update. With two workers updating the same row, the DB checks the condition at the write point. However:

- Two events with the **same version yet different payloads** violate the version-issuing contract. Never treat them as valid duplicates; detect them via hashes, event logs, or checks.
- If events are only patches, accepting v103 without v102 loses fields needing updates.
- Single-row protection does not automatically ensure correctness of multi-row transactions.

### 6.1. When Every Event Must Be Processed

For deltas or state transitions requiring a strict sequence, require:

~~~text
if event.sequence == stored.sequence + 1:
    apply event atomically, advance sequence
elif event.sequence <= stored.sequence:
    check for legitimate duplicate / stale event
else:
    hold, retry or reconcile missing sequence
~~~

The check and update must execute **atomically** at the source. If versions are non-contiguous by design, replace the “+1” rule with an appropriate ordering/checkpoint model. Never confuse “newer wins” with “all operations applied”.

## 7. Idempotency Against Retries and Redeliveries

A common scenario:

~~~text
Queue delivers event stock -= 2 to Worker A.
Worker A commits DB successfully.
Worker A dies before ACKing the queue.
Queue redelivers that exact event to Worker B.
If Worker B subtracts again => stock is deducted twice.
~~~

Hence systems commonly choose **at-least-once delivery + idempotent effect**, rather than assuming queues never deliver duplicates.

### 7.1. Operation ID Must Remain Stable Across Attempts

A sound pattern:

~~~text
tenant=17:stock-decrease:order=456:item=1
~~~

The same business intent must retain the **same** operation ID across client retries, producer re-emissions, worker retries, and broker redeliveries. Distinct valid intents must have distinct IDs. Generating a fresh UUID **on every worker retry** cannot prevent duplicates. `eventId` identifying a message instance may differ from `operationId`: a producer might emit multiple messages for the same operation.

### 7.2. Transaction + Unique Constraint for Additive/Subtractive Effects

Example using PostgreSQL, with `inventory` and an operation-tracking table in the same database:

~~~sql
CREATE TABLE processed_operations (
    tenant_id BIGINT NOT NULL,
    operation_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

Processing pseudocode **inside one DB transaction**:

~~~text
BEGIN TRANSACTION
  marker = INSERT INTO processed_operations(tenant_id, operation_id)
           VALUES (:tenantId, :operationId)
           ON CONFLICT DO NOTHING
           RETURNING operation_id

  if marker was not inserted:
      COMMIT
      return ALREADY_APPLIED

  UPDATE inventory
     SET quantity = quantity + :delta
   WHERE tenant_id = :tenantId
     AND product_id = :productId
     AND quantity + :delta >= 0

  if update affected != 1 row:
      ROLLBACK
      return REJECTED_OR_RETRYABLE_BY_POLICY

COMMIT
return APPLIED
~~~

**Because both operations share one transaction**, crashing before commit rolls back both the marker and inventory change; crashing after commit makes retries observe the marker and skip the effect. The unique constraint stops two concurrent workers from recording the same operation ID. The `quantity + delta >= 0` predicate exemplifies an atomically enforced invariant; real systems also consider reservations, state machines, version control, and business limits.

When interacting with an **external system outside the DB** (transfers, payment APIs, emails), PostgreSQL transactions do not span that side effect. Design idempotency with the target system, transactional outboxes/sagas, or an equivalent recovery protocol.

### 7.3. Do Not Expire Markers Too Early

Deduplication markers must outlive every window in which the operation could reappear, including broker retention/replay, manual DLQ redrives, API retries, and incident recovery windows. A 5-minute cache TTL **is not** proof an operation ID can be purged after 5 minutes. If storage bounds force pruning, align checkpoint/partition/retention policies with the real replay horizon.

## 8. Coordinating Ordering and Idempotency

Snapshot example:

~~~text
E101: snapshot price=100, version=101
E102: snapshot price=110, version=102
E103: snapshot price=120, version=103

Completion order: E103, E101, E102, E103 (duplicate).
Version fence => DB retains price=120, version=103.
~~~

The result is right because snapshots are self-contained and the worker rejects lower versions. Yet if E101/E102/E103 also send notifications, payments, or charges on each execution, a **version fence on the snapshot table does not stop duplicate side effects**.

For inventory deltas, operation IDs and transactions ensure each delta takes effect once; if order changes outcomes (stock = 1, subtracting 2 before adding 5 differs from adding 5 then subtracting 2), preserve sequences and invariants. **Deduplication does not determine order.**

| Concept | Scope of Guarantee |
| --- | --- |
| *At-most-once* delivery | Events may be lost; does not ensure every change persists |
| *At-least-once* delivery | Duplicates may occur; handlers must be idempotent |
| *Exactly-once* within broker/stream | Guaranteed only within specific product and config boundaries, not automatically spanning external DBs |
| *Effectively once* at DB | Uses transactions, unique constraints, and version fences so duplicates create zero extra effects |
| *Per-key ordering* | Events for one aggregate remain ordered per producer/queue/consumer contract |

Never claim “end-to-end exactly once” based solely on a queue feature. When a consumer dies after DB commit and before ACK, the system must still explain why redelivery creates no extra effect.

## 9. Choosing the Buffering Store and Durable Write Point

| Change Store | Benefit | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| Local Caffeine | Very fast reads/writes inside JVM | Restarts or evictions can lose pending changes; invisible to other instances |
| Shared Redis | Multiple instances can read same state | AOF/replicas/eviction and ACKs must be configured; no atomic DB transaction |
| Durable queue/log | Replayable, decouples intake rate from commit rate | Redelivery, backlog, ordering, worker failures, and DB writes still need handling |
| Database + transactional outbox | Intent and outbox commit in same DB transaction | ACK path depends on DB; closer to event-driven/write-through than cache-only write-behind |

A safe design for unlosable changes requires a **durable intent record** independent of cached data subject to TTL/eviction. If cache is cleared before a worker flushes, the intent must still be recoverable from the log. If the queue fails before ACK, the API must not claim the operation was saved.

## 10. Illustrative Pipeline: Per-Product Snapshots

~~~mermaid
flowchart TD
    A["API receives operationId"] --> B["Authorize and validate"]
    B --> C["Assign authoritative sequence/version"]
    C --> D["Write durable event"]
    D --> E["ACK pending persistence"]
    D --> F["Consumer by tenant:product"]
    F --> G{"Payload kind?"}
    G -->|"Full snapshot"| H["DB UPSERT with version fence"]
    G -->|"Delta/transition"| I["DB transaction: dedup + sequence + invariants"]
    H --> J["DB commit"]
    I --> J
    J --> K["ACK queue/checkpoint"]
    J --> L["Invalidate/refresh read cache"]
    F --> M["Retry with backoff on transient error"]
    M --> F
    F --> N["DLQ/investigation for unrecoverable failures"]
~~~

A minimal message might carry:

~~~json
{
  "eventId": "evt-104",
  "operationId": "edit-product-req-7041",
  "aggregateKey": "tenant:17:product:735",
  "sequence": 104,
  "schemaVersion": 2,
  "kind": "PRODUCT_SNAPSHOT",
  "occurredAt": "2026-01-12T09:30:00Z",
  "payload": {
    "name": "Mechanical keyboard",
    "status": "ACTIVE"
  }
}
~~~

`schemaVersion` defines payload decoding; `sequence` conveys business order; `operationId` stays constant across retries; `eventId` traces message deliveries. `occurredAt` aids observability without replacing `sequence`. If payload is only a patch, label `kind` accurately and follow patch rules.

### 10.1. Worker Handling by Outcome Type

| Processing Outcome | Appropriate Action |
| --- | --- |
| Commit succeeded | ACK message; update/invalidate cache per contract |
| Already-committed duplicate | Do not reapply; ACK after verifying marker |
| Stale snapshot version | Ignore at DB, record metric, ACK per policy |
| Missing prior sequence event | Hold/retry/reconcile; never skip mandatory deltas |
| DB timeout/disconnect | Retry with backoff/jitter, cap retries and concurrency |
| Malformed schema or poison message | Isolate/DLQ and investigate; never retry infinitely |
| Business invariant violation | Return clear reject/failure state; never ACK as applied successfully |

For partition-ordered queues, one poison message can block a partition. Define when skipping is allowed and how missing events are reconciled; skipping a mandatory delta and continuing can permanently corrupt data.

## 11. Reading While the DB Has Not Finished Writing

After the API accepts snapshot v104, this state can exist:

~~~text
Cache / pending status = version 104
Database projection    = version 103
~~~

If request A reads cache and sees v104 while request B cache-misses to DB and sees v103, the system can return differing results briefly. This is **eventual consistency** and must be specified in a contract:

- **Read-your-writes:** must the writer see the change immediately? Can use a pending overlay, `minVersion` token, or await commit.
- **Monotonic reads:** may someone who saw v104 later see v103?
- **Source of truth:** does the cache hold pending state or only committed projections?
- **Error resolution:** if a worker never manages to commit, how is pending state surfaced as failed, rolled back, or compensated?
- **Sync deadline:** what is the SLO from ACK to DB commit?

Cache-aside reading DB v103 must not accidentally overwrite pending v104 when contracts demand fresher reads. Access permissions, payments, and official stock generally need stronger guarantees than standard write-behind pipelines.

### 11.1. Post-Commit Invalidation Is Still Required

New DB writes can affect objects, query results, pages, and collections. For example, changing a product's category invalidates both `product:735` and pages/collections of the old and new categories. On DB commit, refresh or invalidate all affected views.

In multi-tier Caffeine L1 → Redis L2 caches, deleting Redis alone does not clear local entries on every JVM. Design propagation/TTL/generations matching freshness bounds. Keeping pending copies in cache requires separating pending from committed versions so a late evict/loader cannot regress state.

## 12. Caffeine, Redis, and Spring Cache in Write-Behind

**Caffeine:** suits ultra-fast local caching and read-path optimization. It does not ensure pending changes are durably persisted; never use Caffeine eviction/TTL as the sole flush trigger for business changes that must not be lost.

**Redis:** suits shared caching and can act as a state store or queue/stream. Yet Redis Streams, consumer groups, and pending lists **do not form atomic transactions** with PostgreSQL. Design persistence, failover, message ACKs, redelivery, deduplication, and backpressure. Never assume a successful `SET` means events fsynced or replicated sufficiently for your failure model.

**Spring Cache:** is an abstraction for annotation-driven caching. Example:

~~~java
@CachePut(
    cacheNames = "productPublicViewV3",
    key = "#tenantId + ':' + #productId"
)
public ProductPublicViewV3 updateCachedView(
        long tenantId,
        long productId,
        ProductPublicViewV3 view) {
    return view;
}
~~~

This code **only updates the cache via Spring Cache** when intercepted; it does not create a durable log, assign versions, deduplicate, or guarantee DB commit. For true write-behind, explicitly build enqueueing, workers, transactions, pending state, and invalidation. Under standard proxy config, self-invocation can bypass the cache interceptor.

## 13. Backpressure: Deferring Writes Does Not Eliminate Source Load

Write-behind shifts writes to later; if incoming event rates persistently exceed commit capacity, backlogs grow.

For example, the system ingests 2,000 events/second while workers write only 1,600 events/second:

~~~text
Backlog growth = 2,000 - 1,600 = 400 events/second
After 10 minutes = 400 × 600 = 240,000 events
~~~

If intake then **stops completely** while sustaining 1,600 events/second, minimum drain time is about `240,000 / 1,600 = 150 seconds`. If 2,000 events/second keep arriving, the backlog cannot drain at current throughput.

| Signal | Action to Consider |
| --- | --- |
| Continuously rising backlog and message age | Scale capacity sensibly, optimize batch/transactions, or throttle intake |
| High DB CPU/locks | Reduce concurrency, bound batch size, optimize queries |
| Overly hot single key | Preserve per-key order; consider safe snapshot coalescing |
| Retry storm | Backoff+jitter, circuit breakers, error classification, DLQ |
| Redis nearing RAM limit | Keep durable log independent of cache eviction, apply backpressure |
| Pending exceeds SLO | Surface pending/failure states, alert, and execute recovery |

If the DB stays unhealthy long and the queue nears its budget, the system must **pause or reject new operations** with clear status rather than ACKing success unboundedly.

## 14. Concurrency and Recovery Testing

| Test Case | Setup | Expectation |
| --- | --- | --- |
| Reordered snapshots | Write v102 before v101 | DB ends at v102 |
| Duplicate snapshot delivery | Deliver v102 twice | Zero unintended side effects |
| Same version, different payload | Two differing v102 events | Contract violation detected |
| Duplicate delta delivery | Redeliver `stock -= 2` with same operation ID | Stock decreases exactly once |
| Two distinct deltas | Two different operation IDs | Not falsely deduplicated |
| Missing delta sequence | Receive 104 before 103 | Mandatory event not skipped |
| Crash before DB commit | Kill worker inside transaction | No false success marker; replayable |
| Crash after DB commit, before queue ACK | Redeliver message | Not applied twice |
| Cache evicted before flush | Clear pending cache entry | ACKed intent survives in durable log |
| Log/queue error before API ACK | Fail writing event | API does not report durable acceptance |
| Prolonged DB outage | Retries and backlog climb | Backpressure, alerts, zero loss of ACKed events |
| Consumer rebalance | Reassign partition with un-ACKed messages | Ordering/dedup at DB remains intact |
| Two cache tiers differ in version | Fresh Redis, stale Caffeine | Never serves data violating freshness SLO |

### 14.1. Timeline for Verifying a Version Fence

~~~text
T0: DB is at v100.
T1: Worker A receives snapshot v101, pauses right before DB write.
T2: Worker B receives snapshot v102, commits successfully.
T3: Worker A resumes, attempts to write v101.
T4: Assert DB.version == 102 and payload == snapshot v102.
T5: Redeliver v102, assert DB remains unchanged.
~~~

For deltas, write a “commit then crash before ACK” test, replay, and assert total effect equals exactly once. Test against a real DB when verifying unique constraints and transactions, rather than relying solely on mocks.

## 15. Metrics and Acceptance Criteria

| Logical Metric | Meaning | Anomaly Signal |
| --- | --- | --- |
| `queue_backlog` | Count of unprocessed events | Grows endlessly under steady load |
| `oldest_pending_age_seconds` | Age of oldest uncommitted event | Exceeds ACK-to-commit SLO |
| `commit_latency_seconds` p95/p99 | Time to DB commit | Spikes due to source bottleneck |
| `redelivery_total`, `duplicate_skipped_total` | Retry and deduplication levels | Sudden surges |
| `stale_version_rejected_total` | Stale snapshots blocked by fence | Jumps after consumer/partition changes |
| `sequence_gap_total` | Deltas missing prior sequences | Risk of loss/reordering |
| `dlq_depth`, `failed_writes_total` | Events unable to commit | Needs intervention/replay |
| `cache_version_lag` | How long cache and DB versions diverge | Staleness exceeds contract |
| DB CPU, locks, queries/s | Real source load | Batching or retries saturating DB |
| Redis memory, evictions, hits | Cache cost | Resource exhaustion and pending risk if misdesigned |

Metric names are illustrative. Never put event IDs, user IDs, or full cache keys into metric labels due to high cardinality and data leakage risks. Use controlled tracing/logs to inspect individual events.

Hypothetical SLO example: p95 from durable log ACK to DB commit ≤ 2 seconds at design load; zero loss of ACKed events within the published failure model; queue duplicates may occur while **duplicate DB effects equal 0**; backlog does not grow unboundedly. Adjust the 2-second target to product needs.

## 16. Case Study Exercise

An e-commerce application uses Redis for cart state cache, a durable queue to forward changes, and PostgreSQL for long-term storage. A user rapidly submits:

~~~text
S1: add product A, quantity 1
S2: change quantity A to 3
S3: remove product A
~~~

While the queue is processing:

- S3 is committed by another worker **before** S2.
- The worker handling S2 dies after DB commit yet before queue ACK.
- The broker redelivers S2; Redis still shows an empty cart from S3 while the DB risks regressing to “A quantity 3”.

**Questions:** (1) Why does processing messages by worker completion order cause a bug? (2) For a cart needing only final state, should you use snapshots or deltas? (3) How should `aggregateKey`, `sequence`, and `operationId` be set? (4) How do you prevent duplicates when S2 is redelivered? (5) Can checkout trust cache state alone, or are stronger guarantees needed? (6) Which tests are mandatory before rollout?

### Solution Hints

1. Worker completion order **is not intent order**; late S2 regresses DB state behind S3.
2. If only final state matters, send **full cart snapshots** with monotonically increasing versions and a version fence; if each step needs audit/side effects, use an event sequence with ordering and dedup.
3. `aggregateKey` should include tenant and cart ID; `sequence` is authoritatively assigned per cart; `operationId` stays constant when the client retries the same action.
4. Snapshots use a version fence and detect same-version payload mismatches. Deltas require operation ID markers and transactions atomic with DB updates.
5. Checkout creating orders, charging payments, and deducting inventory requires proper source transactions/invariants; never assume Redis showing an empty cart means checkout committed.
6. Test reordering, duplicates, crashes before/after DB commit, replays, queue failures, cache evictions, backlogs, restarts, rebalances, and cache/DB consistency.

## 17. Design Review Checklist

~~~text
Which data allows eventual consistency and for how long?
Does API ACK occur at received, durable log, or DB commit?
Where is write intent stored so crashes do not lose it?
Can cache eviction/restart lose pending changes?
Which aggregate key governs ordering? Who assigns sequence/version?
Is payload a full snapshot, patch, or delta?
Is coalescing allowed or must every change be retained?
Are version fences / expected versions checked atomically at the DB?
Does operation ID remain stable across retries and replays?
Does the dedup marker share the same transaction as the DB effect?
Is marker retention longer than DLQ redrive / broker replay windows?
How are missing sequences or poison messages handled?
What if a worker dies after commit before queue ACK?
How are side effects in external systems deduplicated?
Do readers need read-your-writes / monotonic reads?
Which object/query/page/collection caches need invalidation?
How is backpressure applied when backlog grows huge or DB fails long?
Metrics: backlog, oldest age, p95 commit, duplicates, version conflicts, DLQ:
Tested backward writes, duplicates, crashes, reboots, rebalances, and recovery?
~~~

**Key takeaway:** Deferred writes are worthwhile only when the system preserves **ACKed write intents**, determines **authoritative ordering** accurately, and guarantees **retries produce zero duplicate effects**. Full snapshots typically use version fences to stop backward overwrites; deltas require operation IDs, transactional deduplication, and sequence/invariant enforcement. Redis, Caffeine, and Spring Cache are supporting building blocks; correctness must be proven at the data source and verified through crash, replay, disconnect, and overload testing.
