# Handling Delayed, Lost, and Out-of-Order Events

## 1. Why Do Invalidation Events Not Always Arrive on Time?

In the **Invalidation** chapter of the **DATA_CACHING** module, applications must not only delete caches when source data changes, but also keep that deletion reliable under network failures, overload, restarts, and concurrency.

Suppose a product management system includes:

- **Database** holding source data, including product name, category, and `revision`.
- **Applications A/B/C** serving APIs; each instance may use **Caffeine L1**.
- **Redis L2** holding shared caches across instances.
- **Event broker / consumer** notifying updates to clear affected caches.

A read request `GET /products/42` may serve from Caffeine, Redis, or the DB. When staff rename a product from "Keyboard A" to "Keyboard B", the DB commits successfully, yet the `ProductChanged` event may:

1. **Arrive late:** received seconds or minutes later while caches continue returning name A.
2. **Be lost:** never reach the consumer, or fail processing while still being marked complete.
3. **Arrive out of order:** update version 12 processes before version 11; a careless handler may write stale data back.

All three cases directly impact the goal of **cutting latency and source load while preserving correctness, freshness, and cache capacity**. Adding TTLs or `@CacheEvict` on the happy path alone is insufficient.

After this lesson, you should be able to identify failure modes, design sufficiently informative messages, apply **transactional outbox**, **retries and idempotency**, handle ordering with **revisions**, coordinate multi-tier invalidation, and verify behavior under load with **Spring Cache, Caffeine, and Redis**.

## 2. Define Freshness Commitments Before Choosing a Solution

A system must state explicitly under what conditions users may see stale data.

| Data Example | Illustrative Commitment | Design Consequence |
| --- | --- | --- |
| Public product description | Tolerates up to 60 seconds stale under stated ops conditions | Can use cache-aside, event invalidation, and fallback TTL |
| Reference dashboard metrics | Tolerates a few minutes delay | Can use periodic refresh and reconciliation |
| Checkout price / order inventory | Must verify under transactional consistency rules | Never use stale cache data as the final decision authority |
| Revoked access permissions | No unauthorized access permitted | Authenticate/authorize against trusted source; cache does not replace permission checks |

**The 60 seconds in this table is a hypothetical example**, not a module default. If events can be lost and TTL is 5 minutes, you cannot promise a 60-second max stale bound merely by saying "events usually arrive fast."

To analyze accurately, distinguish at least four timestamps:

~~~text
t0: DB transaction commits new version
t1: event durably saved / ready to publish
t2: consumer receives event
t3: all necessary cache tiers have stopped serving old version
~~~

Latencies worth tracking:

~~~text
delivery_lag     = t2 - t0
apply_lag        = t3 - t2
invalidation_lag = t3 - t0
~~~

If `t3` is not yet reached because one instance missed invalidation, measuring lag only up to Redis **underestimates** the staleness users actually experience.

**TTL** usually caps entry age since write time, not directly time since the DB update. A reader can load an old version from a lagging replica after the writer commits and assign a fresh TTL to it. Thus, strict freshness demands version control, read-source selection, and update-flow discipline.

## 3. Clearly Defining Three Event-Channel Failure Modes

### 3.1. Delayed Events

An event is late when the gap between `committedAt` and invalidation application exceeds expectations. Causes include queue overload, paused consumers, retry/backoff, network partitions, or a consumer blocked on a poison message.

Example:

~~~text
10:00:00 DB commits Product 42, revision=11, name="B"
10:00:01 Client reads Caffeine L1 still holding name="A"
10:00:10 Redis still holds old copy
10:00:25 Consumer finally receives ProductChanged(revision=11)
10:00:26 L2 invalidated; one instance's L1 still holds A
~~~

Receiving an event **does not mean** every cache tier is refreshed. You need per-JVM propagation, fallback L1 TTLs, or revision checks to avoid serving stale data beyond contract.

### 3.2. Lost Events

Events can disappear at several points:

- DB commits, then the process dies before emitting the event.
- Broker publish fails and the app does not retry.
- Consumer receives message, Redis deletion fails, yet it still ACKs/commits offset.
- Redis Pub/Sub subscriber is temporarily offline and **misses** the notice.
- Event lands in a dead-letter queue (DLQ) and nobody reprocesses it.
- Message retention/TTL expires before the consumer reads it.

"Having a broker" does not automatically mean zero event loss from **DB to broker**, and "consumed" does not automatically mean **all invalidations succeeded**.

### 3.3. Out-of-Order Events

Two consecutive updates to product 42:

~~~text
E11: revision=11, name="B"
E12: revision=12, name="C"
~~~

Events can arrive as `E12 → E11` under multiple producers, parallel consumers, retries, or separate partitions. If `E11`'s handler **refreshes cache using its stale payload**, it can overwrite C with B. If the handler only **evicts**, receiving `E11` after `E12` may trigger an extra miss but usually does not write version-11 data directly; still, watch dependent groups and slow loaders.

Some brokers guarantee ordering **within a single partition/stream under defined conditions**. That guarantee does not automatically span across partitions, consumers, DB transactions, or multi-tier side effects. Consumer design must handle duplicates and reordering whenever retries exist.

## 4. Designing Events With Enough Data for Reprocessing

An invalidation message needs a stable identifier and enough context for standalone handling. Illustrative example:

~~~json
{
  "eventId": "e4f6d40f-71d2-4a61-9b18-dacfa85df94b",
  "eventType": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "t17",
  "productId": 42,
  "productRevision": 12,
  "oldCategoryId": 7,
  "newCategoryId": 9,
  "changedFields": ["name", "category"],
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

| Field | Role | Notes |
| --- | --- | --- |
| `eventId` | Identifies one change, prevents duplicate processing on retry/replay | Fixed across replays; never generate a new UUID for the same event |
| `eventType`, `schemaVersion` | Tells consumers behavior and format | Do not confuse schema version with data revision |
| `tenantId`, `productId` | Identifies resource scope | Take tenant from trusted source context |
| `productRevision` | Indicates version order **of this product** | Monotonic per aggregate; not a global system clock |
| `oldCategoryId`, `newCategoryId` | Clear both old and new groups after a move | Insufficient if payload drops old relation |
| `changedFields` | Select dependent projections/searches/lists to refresh | Requires a reliable dependency map |
| `committedAt` | Measure end-to-end latency, operational analysis | Timestamps do not replace revisions for conflict resolution |

**Never use timestamps as the sole update ordering key**: host clocks drift, precision differs, and updates occur closely. Prefer a DB-managed `revision` increasing monotonically **within the same aggregate**, e.g., updated via optimistic locking (`WHERE revision = expectedRevision`) or proper locking.

Key point: **a product revision is not a category-group revision**. When multiple products change within category 7, revisions of product A and product B have no global order. You cannot take `max(productRevision)` as a category-wide cache generation.

Avoid putting sensitive info, tokens, or unnecessary PII in events. Persisted events are often observed by many systems, so send only fields needed for invalidation and enforce broker access controls.

## 5. Closing the Event-Loss Gap Between DB Commit and Publish

### 5.1. Why Is "Write DB Then Publish" Not Completely Reliable?

Short pseudocode:

~~~text
DB.updateProduct(42, "B")   // commit succeeds
broker.publish(ProductChanged(...))
~~~

If the process dies **after commit but before publish**, source data changed with no invalidation message. Swapping the order to publish before commit doesn't work either: consumers may clear cache or load old data before commit, and the writer may roll back.

### 5.2. Transactional Outbox

A standard approach writes **the event to an outbox table in the same DB transaction** as the business update:

~~~mermaid
flowchart LR
    W[Product writer] --> TX[DB transaction]
    TX --> P[Update product and revision]
    TX --> O[Insert outbox event]
    O --> C[Commit same transaction]
    C --> R[Outbox relay / CDC]
    R --> B[Durable broker]
    B --> H[Invalidation consumer]
    H --> CACHE[Caffeine / Redis]
~~~

If the transaction rolls back, neither the product record nor the outbox event commits. If the app crashes after commit, the outbox row survives for a relay to emit once healthy.

Spring sketch (imports, repositories, and entities omitted):

~~~java
@Service
public class ProductWriteService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    public ProductWriteService(ProductRepository products,
                               OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void rename(String tenantId, long productId, String newName) {
        Product product =
            products.loadForUpdate(tenantId, productId);
        product.rename(newName);                  // update content
        product.incrementRevision();             // increment DB revision
        products.save(product);

        outbox.save(OutboxEvent.productChanged(
            UUID.randomUUID(), tenantId,
            productId, product.revision(),
            product.categoryId(), product.categoryId()));
    }
}
~~~

**Assumptions:** `loadForUpdate` serializes updates to the same product via locking or optimistic concurrency; the DB transaction covers both `products.save` and `outbox.save`. This is not a standalone Java project; `OutboxEvent.productChanged` is a custom factory.

The outbox relay can use polling or change data capture (CDC). The relay sends the message to the broker **and marks/checkpoints the outbox row only after broker confirmation**. Even then, it can publish and crash before checkpointing, republishing the event. Hence practical designs target **at-least-once delivery with idempotent consumers**, rather than assuming every event arrives once.

Verify:

1. Outbox and business record share **the same database transaction**.
2. Relay supports retry/backoff, monitors unpublished record age, and avoids losing messages on restart.
3. Broker durability/retention/ACKs fit the operational contract.
4. Consumers **ACK only after side effects meet completion criteria** or move messages to a monitored error path.
5. Replay/DLQ recovery procedures are tested periodically.

### 5.3. Why Is `@TransactionalEventListener(AFTER_COMMIT)` Insufficient?

Spring can run callbacks **after commit** to avoid deleting caches before transaction success:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void invalidate(ProductChanged event) {
    // Evict cache after commit.
}
~~~

This helps simple **single-process** needs, yet in-memory events are lost if the process crashes at the wrong moment; callback errors cannot undo a committed DB change. When invalidations cannot be lost across crashes, use an outbox or equivalent durable mechanism. You can combine an in-process listener for low latency, while relying on the durable path for replay and deduplication.

## 6. Delayed Events: Evaluating Freshness by Version Age

### 6.1. Measure Real Latency Instead of Broker Latency Alone

Measure at minimum:

~~~text
outbox_age             = now - committedAt of unpublished event
event_delivery_lag     = receivedAt - committedAt
cache_invalidation_lag = appliedAt - committedAt
oldest_unprocessed_age = now - committedAt of oldest pending event
~~~

Use reasonably synchronized clocks across hosts and account for clock skew when interpreting values. With multiple Caffeine instances, one Redis consumer's `appliedAt` reflects only L2; claiming L1 sync requires per-instance ACKs or contract-based version/TTL verification.

Track percentiles such as p50/p95/p99 lag alongside **oldest unprocessed event age**. A system processing 99% of events rapidly can still leave 1% stuck for hours.

### 6.2. When Events Exceed Their Deadline

Suppose product metadata allows 30 seconds staleness, yet the queue backs up by 90 seconds. Never keep claiming the cache "meets SLA" just because events eventually process. Responses depend on criticality:

- Alert operations and prioritize consumer recovery.
- Temporarily bypass cache or re-read versions from a trusted source for freshness-sensitive data.
- Use **versions/generations** to block old entries once the system knows about a newer revision.
- Rate-limit DB fallbacks (rate limits, bulkheads); if all requests bypass cache together during Redis/broker trouble, the DB can collapse.
- For delay-tolerant data, serve stale within **explicitly stated** limits and reconcile upon recovery.

### 6.3. How Far Does Fallback TTL Go?

A 120-second TTL lets an old entry expire when events lag or drop, **provided the entry was written earlier**. However, an in-flight loader can write an old copy after DB commit, restarting TTL from that new `put`. Multi-tier caches can also grant a fresh L1 TTL when reading from L2.

Therefore, tight staleness bounds require pairing TTL with:

- Reading the primary DB or a sufficiently fresh source on misses.
- Comparing versions/revisions on the load path.
- Blocking stale puts once a newer revision is known.
- Coordinating L1 and L2 TTLs; never blindly set L1 TTL longer than the L2 entry's remaining lifetime.

## 7. Lost Events: Retries, Replay, and Reconciliation

### 7.1. Designing Proper ACK Behavior

An invalidation consumer flow:

~~~text
onMessage(event):
    validate(event)                 # schema, tenant, identifiers
    invalidateRelevantCache(event)  # delete all required keys/groups
    acknowledge(event)              # ACK only upon valid completion
~~~

If `invalidateRelevantCache` fails, **do not ACK as succeeded**. Configure consumer/broker retries with backoff and jitter to avoid hammering Redis. After exhausting retries, move to a DLQ per policy—while remembering **a DLQ is an error queue, not proof the cache was fixed**.

Failure-handling table:

| Origin of Failure | Common Mitigation | What to Monitor |
| --- | --- | --- |
| DB commit succeeded, crash before publish | Transactional outbox | Outbox backlog/age |
| Publish succeeded, relay missed checkpoint | Tolerate duplicates via event ID | Duplicate publish/replay rate |
| Consumer failed cache deletion | Skip ACK, retry; alert | Retry count, invalidation errors |
| Consumer received malformed message | DLQ and inspect event version | DLQ age, unprocessed count |
| Redis Pub/Sub subscriber disconnected | Durable channel or TTL/revision reconciliation | Subscriber status, lost notices |
| Consumer offline past retention | Reconcile/rebuild from durable source | Event gaps, duration of unprocessed window |

Redis Pub/Sub pushes only to connected subscribers and **does not buffer for replay** while offline. When guaranteed delivery is required, consider Redis Streams, Kafka, or a durable broker with retention/ACK/replay configured appropriately. Regardless of broker, **the DB-commit-to-publish gap** still needs solving.

### 7.2. Reconciliation When You Cannot Trust Every Event Arrived

Reconciliation compares cache state against the authoritative source or published versions/generations. Examples:

- Sample key entries, comparing `cachedRevision` with `dbRevision`.
- Detect committed outbox events showing no processing progress past a timeout.
- Monitor sequence gaps if the producer guarantees contiguous sequences **within a specific scope**.
- Periodically rotate namespaces/generations for suspect groups, or delete potentially affected keys.
- When historical data loss prevents pinpointing keys, run **load-controlled** broad invalidation rather than wiping everything during peak traffic.

Never assume sequence `11, 13` automatically proves event `12` was lost if producers skip numbers, filter irrelevant event types, or number per partition. Gap detection must match the real sequence contract.

### 7.3. Delete Events and Tombstones

If product 42 is deleted at revision 13 and an old revision-12 event arrives late, the consumer must never "resurrect" the product by refreshing from event 12's payload. Use a **tombstone** state or deletion revision, accepting updates only when newer per version rules. When DB queries return "not found," negative caching also needs appropriate TTLs, invalidation, and access controls.

## 8. Out-of-Order Events: Knowing When Older Events Can Be Skipped

### 8.1. Key Deletion Only: Repeated Deletes Are Usually Data-Safe

Suppose `E12` arrives before `E11`. If the handler **only executes `evict(productKey)`** without writing event values to cache, receiving `E11` afterward deletes the key again and may cause an extra miss, without directly injecting version-11 data. Subsequent DB reloads must still read a sufficiently fresh source and block stale-fill races.

Hence, pure invalidation favors **idempotency**: reprocessing an event does not corrupt data, though it incurs reload cost. Ensure cross-tenant events cannot delete each other's keys.

### 8.2. Cache Refresh/Writes From Events: Revision Checks Are Mandatory

If events carry snapshots or new payloads and consumers **update cache** instead of evicting, you must prevent older copies from overwriting newer ones.

Example:

~~~text
DB: Product 42, revision=12, name="C"
Cache: Product 42, revision=12, name="C"

E11 arrives late, payload revision=11, name="B"
=> DO NOT write B over revision 12.
~~~

Principle:

~~~text
applyValue(incoming):
    current = cache.get(key)

    if current is absent:
        # Never assume incoming is the latest.
        # Per policy: evict / read fresh source / verify revision.
        return

    if incoming.revision > current.revision:
        atomicCompareAndSet(key, incoming)
    else:
        ignoreOlderOrDuplicateValue()
~~~

Separate compare then `SET` **is insufficient** with multiple consumers: two handlers can read revision 10, handler 12 writes first, and handler 11 overwrites afterward. Use **atomic compare-and-set** (e.g., Redis Lua script or transaction/CAS) while respecting Redis Cluster constraints. Some architectures simply **evict and reload from DB** to avoid writing values from events altogether.

A stronger variant stores a **revision watermark** in a reliable location. On source load, put the value only if `loadedRevision >= requiredRevision` at write time; check and put must be race-safe. Watermarks still require recovery if Redis loses data, so watermark storage durability matters.

### 8.3. Danger of Dropping Old Events by a Single Product's Revision

This is a subtle bug in group invalidation.

~~~text
Initial: Product 42 belongs to Category 7

E11: Product 42 moves Category 7 → 9
E12: Product 42 moves Category 9 → 12

Consumer receives E12 before E11.
~~~

If the consumer processes E12, records `lastProcessedProductRevision=12`, and **drops all of E11** because `11 < 12`, **Category 7** may never be invalidated. E12 knows only `old=9, new=12`; it lacks Category 7's cached dependency.

Therefore:

- **Detail snapshot updates:** safe to skip stale-version value updates once a newer version exists.
- **Invalidation affecting multiple groups:** do not blindly drop old events by `productRevision`; process old/new dependencies of **every transition**, or emit consolidated events covering all potentially impacted groups.
- **Group generations:** to safely skip older events, maintain a **dedicated monotonically increasing revision per group**, or prove the group was refreshed at a version superseding the skipped event. Never use product A's revision to order product B inside the same group.

For instance, when two category-move events arrive out of order, clearing lists for 7, 9, and 12 across those events is **idempotent and covers dependencies**, albeit with possible extra misses.

### 8.4. Beware Non-Idempotent Generation Increments

One group invalidation strategy increments `generation` so readers switch keys:

~~~text
category-list:t17:category=7:gen=31:page=0
~~~

If consumers call `INCR groupGeneration` **on every event delivery**, redelivering the same `eventId` bumps generations repeatedly, inflating misses and memory. Cleaner idempotent approaches:

1. Increment a **durable group revision** inside the source update transaction; events carry each affected group's revision. Consumers raise the group watermark atomically via `max(current, incomingGroupRevision)`.
2. Or store `eventId` dedup markers and coordinate deduplication atomically with generation bumps; if a crash occurs between steps, ensure proper recovery.

Never simply "mark processed" before incrementing generation: crashing in between skips the message on replay without ever invalidating.

## 9. Slow-Load Race: Even Ordered Events Can Still Return Stale Data

Even when the consumer receives E11 on time and evicts cleanly:

| Time | Reader R | Writer W | Cache |
| --- | --- | --- | --- |
| t1 | Miss, starts reading version 10 | | Empty |
| t2 | Read version 10, not put yet | Commits version 11 | Empty |
| t3 | Processing result | E11 arrives, evicts | Empty |
| t4 | Puts version 10 | | **Version 10 returns** |
| t5 | Another request hits | | Serves old version |

This is the **stale-fill race**. Events were neither lost, delayed, nor reordered, yet cache holds stale data because **load and put are unsynchronized** with invalidation.

Mitigations:

- **Versioned cache keys:** embed verified revision in keys; readers knowing revision 11 query only `product:42:rev=11`. Version-10 loaders write to the old namespace, ignored by new readers. Define how fresh revisions are obtained.
- **Put-time revision check:** reject puts below the watermark; check and write must be atomic across the relevant cache scope.
- **Read from adequately consistent source:** avoid loading old copies from a lagging replica once a newer revision is known.
- **Avoid caching data requiring strong read-after-write** unless these invariants are proven.

Single-flight reduces concurrent loaders on misses; it **does not solve stale-fill races** between readers and writers. TTLs do not eliminate it either because stale entries just received a fresh `put`.

## 10. Multi-Tier Caches: Events Must Reach Every Relevant Place

With **per-JVM Caffeine L1, shared Redis L2, and DB as source**, events deleting only Redis are insufficient if instances keep stale copies in Caffeine.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant O as Outbox/Broker
    participant R as Redis L2
    participant A as JVM A / Caffeine L1
    participant B as JVM B / Caffeine L1
    W->>DB: Commit revision 12 + outbox event
    DB-->>O: Outbox relay emits E12
    O->>R: Delete L2 / bump revision
    O->>A: Clear L1 A
    Note over B: Subscriber offline, misses notice
    B->>B: L1 hit still returns revision 11
~~~

**Tiered defenses:**

| Tier | Recommended Mechanism | Remaining Concerns |
| --- | --- | --- |
| DB | Transaction-issued revision, accurate source data | Replica lag and concurrent update races |
| Event transport | Outbox + durable broker + replay | At-least-once, duplicates, lag, retention |
| Redis L2 | Key/group eviction or controlled revision watermark | Fill races, Redis failures, wrong dependency groups |
| Caffeine L1 | Receive invalidations, short TTL, or revision checks | Offline instances miss notices, local staleness |
| Reader/API | Authorize, tenant- and version-scoped keys, bypass policy when needed | Never serve data past committed staleness bounds |

**Redis Pub/Sub** provides fast notices to L1, yet because offline subscribers miss messages, combine with fallback TTLs, revision checks, or durable channels when freshness is critical.

If L1 uses a 15-second TTL and L2 uses a 120-second TTL, treat those strictly as **illustrative test configurations**. Never claim the system bounds staleness to 15 seconds if L1 can reload stale data from L2 or stale values get written after eviction. Guarantees require auditing the full data path and actual age limits.

## 11. Idempotent Handling and ACKs in Consumers

An eviction-only handler can be structured as:

~~~text
handle(event):
    validateSchema(event)
    validateTrustedScope(event.tenantId, event.productId)

    evictProductDetailVariants(event.tenantId, event.productId)
    invalidateGroupsAffectedBy(event)   # old + new + dependent views
    publishOrApplyL1Invalidation(event)

    acknowledgeOnlyAfterRequiredEffectsSucceed()
~~~

This is **pseudocode of responsibilities**, not an atomic transaction spanning DB, broker, Redis, and every JVM. Side effects must tolerate retries and have monitoring if partial failures occur.

Three core rules:

**1. Idempotent by effect.** Repeated `DEL key` never corrupts values. For group deletions, maintain complete dependency lists and handle already-deleted keys cleanly. When using `INCR` or refreshes, add corresponding dedup/versioning.

**2. ACK only after mandatory completion.** If L2 cleared yet L1 invalidation hasn't been persisted/emitted per contract, do not mark the whole event complete if the contract covers both. You may ACK after **durably enqueuing an L1 broadcast job** for a separate worker to finish; state explicitly what "complete" means in your design.

**3. Never let dedup hide incomplete side effects.** Marking `processedEventId` before eviction makes retries skip an event that never cleared caches. Writing a DB completion marker after Redis eviction still allows crashes in between to re-run the event; side effects must handle repetition safely. For multi-step pipelines, track per-step progress or keep each step idempotent.

**Exactly-once** advertised by a broker (if any) generally applies within the broker's own transaction boundary; **it does not automatically create once-only atomic transactions across DB, Redis, and every JVM**. Solving this via *at-least-once delivery + idempotent operations + revisions/reconciliation* is verifiable in practice.

## 12. Observability and Incident Response for Event Failures

### 12.1. Mandatory Metrics

| Metric | How to Read | Risk Detected |
| --- | --- | --- |
| `outbox_pending_count`, `oldest_outbox_age` | Unpublished events and oldest event age | DB changed yet events haven't left outbox |
| `consumer_lag`, `oldest_unprocessed_age` | Queue lag and age of oldest pending message | Stalled queue or stopped consumers |
| `invalidation_duration_ms` | Commit until target tier finishes | Slow event delivery or slow apply |
| `invalidation_error_total`, `retry_total` | Error and retry counts | Redis failures or unstable consumer processing |
| `dlq_count`, `dlq_oldest_age` | Failures beyond automatic recovery | Events dropped off main path without resolution |
| `stale_read_over_slo_total` | Measured stale responses past limit | Freshness contract breach |
| `cache_hit_ratio` per L1/L2 | Cache service ratio | Overly broad eviction hurting performance |
| `db_reads_per_second`, API p95/p99 | Origin load and user latency | Post-invalidation or bypass cache stampede |
| `replayed_duplicate_total`, `old_revision_ignored_total` | Duplicate events and rejected stale snapshots | Reordering, retries, and unstable event sources |

Crucial note: never log full tokens, sensitive data, or user payloads in events or cache keys. Avoid high-cardinality metric labels such as `eventId` or `productId` on every request. Keep investigation details in properly scoped logs/traces.

### 12.2. Procedure When Consumer Lag Spikes

1. **Assess blast radius:** event types, affected tenants/groups, oldest event age, DB revision vs. cached revision.
2. **Protect correctness:** if approaching freshness SLOs, enable safe direct-read paths for critical data or temporarily curb cache usage per policy.
3. **Protect the origin:** rate-limit bypasses and rewarming so all requests do not slam the DB together.
4. **Recover events:** fix consumer/broker issues, retry/replay outbox and DLQ in proper order/scope. Verify dedup and versions before replaying.
5. **Reconcile:** sample-compare source/cache revisions, execute targeted invalidations, or rotate generations if stale keys cannot be isolated.
6. **Confirm recovery:** event lag drops, stale reads return within bounds, and hit rates and DB QPS stabilize.

Never wipe all of Redis impulsively just because lag spiked: if millions of keys exist and the DB lacks capacity to refill them, that creates a bigger outage. If broad clearing is unavoidable, throttle reloads.

## 13. Controlled Test Suite

Valuable tests actively manipulate **execution timing and ordering** rather than testing only the happy path.

| Scenario | Simulation Method | What Must Be Verified |
| --- | --- | --- |
| 30-second delayed event | Pause consumer after DB commit | Measure stale window; alert triggers past SLO |
| Crash post-commit before publish | Kill writer right after DB transaction | Outbox preserves event and relay publishes it |
| Publish succeeded, relay crashed | Crash before outbox checkpoint | Event may arrive twice; consumer handles idempotently |
| Redis deletion error | Inject timeout on evict | Does not ACK as succeeded; retries or tracks errors |
| L1 subscriber offline | Disconnect instance B while `E12` broadcasts | B's L1 does not stay stale past contract after reconnect/TTL/revision |
| `E12` arrives before `E11` | Control delivery order | Snapshot rev11 never overwrites rev12 |
| Move category 7→9→12 | Deliver `E12` before `E11` | Groups 7, 9, and 12 all refresh properly |
| Event `E12` delivered 3 times | Retry/redelivery with same `eventId` | No wasted generation bumps; no wrong data returned |
| Delete product rev13, then receive rev12 | Replay pre-delete event | Deleted record never revives |
| Old loader puts after evict | Block reader after reading DB rev10; writer commits rev11 | Revision/generation blocks stale fills past commitment |
| Slow DB replica | Intentionally read replica lacking new rev | Do not cache outdated snapshot if watermark is known |
| Outbox/DLQ backlog past SLO | Pause relay then recover | Alerts fire, replay and data reconciliation run |

For durable events, test crashes **before, between, and after** each side effect because failures occur right in those gaps. Assert **values returned by APIs**, not merely that a handler invoked an `evict` method.

### Example Out-of-Order Test Timeline

~~~text
Given:
  Product 42 revision=10, category=7
  Detail cache rev10 and category 7 list warmed

When:
  DB commits E11: category 7 -> 9
  DB commits E12: category 9 -> 12
  Consumer receives E12 before E11

Then:
  detail cache does not serve old snapshot once rev12 is known
  invalidation applies to categories 7, 9, and 12
  E11 is not used to overwrite rev12 with rev11 payload
  replaying E11 does not arbitrarily increment group generations
~~~

Tests like this catch a frequently overlooked bug: "skipping older events by product revision" can leave an **older dependent list** un-invalidated.

## 14. Capstone Lab: Fault-Tolerant Invalidation Pipeline

Build a minimal service with `Product(id, tenantId, name, categoryId, revision)`, a detail cache, and a category list cache. Run **two Spring Boot instances**, each with **Caffeine L1**, sharing **Redis L2**, plus a durable event channel.

Deliverables:

1. **Freshness contract.** Choose acceptable staleness for names/categories, define behavior when events lag and when Redis/brokers are unavailable. Separate public data from sensitive pricing/inventory/permission decisions.
2. **Event schema and outbox.** Include `eventId`, `productRevision`, tenant, product, old/new categories, and commit timestamp; persist outbox in the same DB transaction and relay with retries and checkpoints.
3. **Idempotent consumer.** Evict detail and both relevant category groups; process the same `eventId` repeatedly without corrupting state, ACKing only upon defined completion criteria.
4. **Reordering controls.** Test `E12` before `E11` and stale-fill races; if using event-driven refreshes or generations, enforce atomic revision checks rather than raw timestamps.
5. **Failure recovery.** Take a consumer offline, inject Redis timeouts, and crash the relay; replay events, reconcile cache with DB, and monitor event lag and DLQ.
6. **Measure operational impact.** Compare before/after metrics: stale reads, invalidation lag, API p95/p99, per-tier hit ratios, DB query counts, retries, and memory.

### Self-Assessment Questions

- If the DB commits and the app dies before publishing, where does the event survive for replay?
- Why does `@TransactionalEventListener(AFTER_COMMIT)` not automatically guarantee durable events?
- When `E12` arrives before `E11`, what is the difference between **evicting the key** and **writing the event payload into cache**?
- Why can dropping `E11` because `productRevision < 12` leave category 7 stale?
- Why can calling `INCR generation` on every event delivery trigger unnecessary misses during replay?
- How is an in-flight loader blocked from writing an old version **after** invalidation?
- When a Caffeine L1 subscriber misses an event while Redis L2 evicted, what stops L1 from serving stale data?
- Which metric proves API responses meet the freshness SLO, rather than proving only that the broker sent a message?

**Core takeaway:** a fault-tolerant invalidation path must be designed as a **tracked, replayable, duplicate-safe, version-controlled workflow**. When events are delayed, lost, or reordered, the application still needs to know the affected data scope and enforce its committed freshness level. That is what enables Caffeine/Redis caches with Spring Cache to genuinely cut origin load without trading away correctness uncontrollably.
