# Designing Idempotent Invalidation Events

## Learning Objectives

In the **Invalidation** chapter of the **DATA_CACHING** module, this lesson focuses on a hard yet very practical requirement: **an invalidation event can be received and processed multiple times while keeping cache state accurate**. After this lesson, you will be able to:

- Explain why distributed systems commonly deliver events using **at-least-once** semantics, causing duplicate deliveries, retries, and out-of-order arrivals.
- Distinguish **an idempotent key-delete command** from **an idempotent event handler overall**, even when the handler increments generations, refreshes caches, or emits downstream events.
- Design event contracts with `eventId`, `aggregateId`, `sourceVersion`, tenant/domain scope, commit timestamp, and fields identifying affected keys.
- Choose among **`eventId` deduplication**, **version/fencing**, **generation-based invalidation**, or **source revalidation** to handle duplicates and prevent regression.
- Coordinate transactions, transactional outboxes, ACKs, retries, DLQs, and invalidation propagation to **Caffeine, Redis, and Spring Cache**.
- Design tests and metrics measuring correctness, freshness, latency, origin load, backlogs, and capacity of the invalidation system.

## 1. Why Are Invalidation Events Commonly Delivered More Than Once?

Suppose the `catalog` service successfully updates a product price in the database and emits `ProductChanged` so caches remove old copies. A consumer receives the event and calls Redis `DEL`, yet **loses its connection before ACKing** the message broker:

```text
T1  Database commits Product v42
T2  Broker delivers event e42 to consumer A
T3  Consumer A deletes cache
T4  Consumer A disconnects before ACK
T5  Broker redelivers event e42 to consumer B
T6  Consumer B processes event e42 a second time
```

Duplicate delivery **is not necessarily a broker bug**. Under *at-least-once delivery*, brokers redeliver messages after timeouts, crashes, or lost ACKs to avoid dropping work.

Other sources of duplicates:

- Publisher resends because it missed publish confirmation even though the broker persisted the message.
- Worker retries on transient failure after completing part of the work.
- Consumer restarts and re-reads messages from a pending log/queue.
- Operators replay events during data recovery or system rebuilds.
- Two mechanisms emit events for one change due to inconsistent design.

Thus, the goal is not "the broker will never duplicate," but ensuring **duplicate delivery never causes wrong business results or excessive cache disruption**.

### 1.1. What Does Idempotency Mean?

An operation `f` is idempotent when applying it repeatedly produces the same final state as applying it once, under defined conditions and scope:

```text
f(f(state, event), event) = f(state, event)
```

For example, on a specific key:

```text
DEL product:SKU-123
DEL product:SKU-123
```

After both runs, the key no longer exists. At the level of **final key state**, repeated deletion is idempotent. Yet if each execution also writes audit logs, sends notifications, increments change counters, chills broad caches, or **increments generations**, those side effects **may not be idempotent**.

Also distinguish **idempotency** from **commutativity**:

- Idempotency: applying the same event twice yields no difference from applying it once.
- Commutativity: processing two events as A then B yields the same result as B then A.

A handler can be idempotent on duplicate deliveries yet still **fail when events arrive out of order**. Design must address both.

## 2. Three Independent Risks: Duplicates, Reordering, and Stale Refills

| Scenario | Example | Consequence if Mishandled |
| --- | --- | --- |
| **Duplicate** | `e42` arrives twice | Increments generation twice, chilling caches/wasting resources |
| **Out-of-order** | `e43` arrives before `e42` | Older handler may refresh from stale payload or miss groups needing eviction |
| **Stale refill race** | Request loads old copy and writes cache after eviction | Stale copy "revives" even though invalidation succeeded |

Different mechanisms solve different problems:

- **`eventId` deduplication:** answers "have we already processed this exact event?"
- **Source version/sequence:** answers "is this entity state newer than the state already applied?"
- **Generation/fencing token:** ensures readers using the new control version **stop using old-generation keys/caches**.
- **Authoritative source + verification:** confirms current state when a decision demands high correctness.

**Do not conflate** one mechanism with solving all three problems.

## 3. Minimal Event Contract

An invalidation event should carry enough information for consumers to **identify the exact scope to invalidate**, compare/discard stale events by rule, and handle duplicates without guessing intent.

Example product-change event:

```json
{
  "schemaVersion": 1,
  "eventId": "evt-9d87",
  "eventType": "PRODUCT_UPDATED",
  "source": "catalog",
  "tenantId": "42",
  "aggregateType": "PRODUCT",
  "aggregateId": "SKU-123",
  "sourceVersion": 42,
  "committedAt": "2026-12-05T03:15:00Z",
  "before": {
    "category": "keyboards",
    "status": "ACTIVE"
  },
  "after": {
    "category": "accessories",
    "status": "ACTIVE"
  },
  "affectedDomains": [
    "product-detail",
    "category-list",
    "product-search"
  ]
}
```

| Field | Purpose | Notes |
| --- | --- | --- |
| `schemaVersion` | Decode events across deployment versions | Distinct from data source version |
| `eventId` | Identifies **one change/event** for deduplication | Must stay stable when the same event is replayed |
| `eventType` | Distinguishes create/update/delete/restore | Do not assume all events need identical handling |
| `source`, `tenantId` | Identifies owning service/data owner and scope | Prevent tenant A data from affecting tenant B |
| `aggregateId` | Business key impacted by the event | Use canonical ID per contract |
| `sourceVersion` | Committed version of the same aggregate | Compare order only if the source guarantees monotonic growth in that scope |
| `committedAt` | Trace when source changed | Never assume clocks across hosts give total order |
| `before`, `after` | Classify affected query/list groups | Need both old and new groups on category/status moves |
| `affectedDomains` | Route consumers, avoid wiping wrong domains | Helpful hint, not a substitute for exact dependency logic |

**Not every event needs to carry full business records.** For lists or search, an event containing only `entityId` may not suffice to find every dependent query. When events include `before/after`, include only required fields and avoid emitting PII, secrets, or cross-permission data.

### 3.1. Versions Must Have Clear Comparison Scopes

`sourceVersion=42` may increment per **`SKU-123`**, not across the entire catalog. Never compare `SKU-123`'s version against `SKU-456`'s version to infer which event is newer.

If `sourceVersion` is an opaque UUID/ETag, you can usually check only **equality/inequality**, not `>` for ordering. `committedAt` timestamps should not replace sequences if clocks can drift or resolution is coarse.

When one event affects **multiple aggregates or list groups**, establish ordering/versioning contracts per dependency, or adopt a more conservative invalidation strategy. Never treat one entity's version as a global system synchronization version.

## 4. From Database Commit to Durable Events

### 4.1. Why Does "Commit Then Publish" Have an Event-Loss Window?

A naive approach:

```text
BEGIN
  UPDATE product ...
COMMIT
publish(ProductChanged)
```

If the process dies **after COMMIT but before publish**, the database changed while caches receive no event. A plain post-commit `cache.evict(...)` in code has the exact same failure window.

Conversely, publishing **before commit** risks consumers invalidating too early and reloading pre-commit state.

### 4.2. Transactional Outbox

When high reliability is required, write **business data** and the **outbox event** in the **same source transaction**:

```mermaid
flowchart TD
    A[Product update API] --> B[DB transaction]
    B --> C[Write Product v42]
    C --> D[Write OutboxEvent e42]
    D --> E{Commit succeeds?}
    E -->|No| F[Roll back both data and outbox]
    E -->|Yes| G[Outbox publisher emits event]
    G --> H[Durable broker or stream]
    H --> I[Invalidation consumer]
    I --> J[Conditionally update cache state]
    J --> K[ACK after processing succeeds]
```

The publisher can **resend** after a crash; duplicates must be expected and handled by consumers. Outbox mitigates **the database changing without a corresponding event record to emit**; it **does not automatically provide** exactly-once delivery across DB, broker, and cache.

If events come from **change data capture** (CDC), you still must understand commit order, sequence scope, pipeline lag, and replay behavior. CDC does not make a non-idempotent handler safe.

### 4.3. ACK Only Once Committed Requirements Are Met

If a consumer must clear Redis before considering an event complete:

1. Receive event and validate schema, tenant, and permissions/processing scope.
2. Execute invalidation/dedup/versioning in the required atomic order.
3. Verify the cache operation or control state has been confirmed per contract.
4. **ACK** the broker.

ACKing before invalidation succeeds risks losing retries on crash. Succeeding at invalidation and failing to ACK causes redelivery; the handler must tolerate duplicates.

**Limitation:** when the goal is clearing Caffeine L1 across **every instance**, one Redis consumer's ACK **does not prove all L1s received notice**. You need an instance-wide delivery contract, or generations/TTLs protecting instances that miss notices.

## 5. Level 1: Key-Delete Commands Can Run Repeatedly

At a basic level, the handler receives an event and deletes the exact key:

```text
DEL catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

Re-running `DEL` on **the same key** causes no logical error merely because the key is already gone. Redis returns the count of keys actually removed; that count differs between first and subsequent runs, yet the final state remains "key absent."

In Caffeine, repeating `cache.invalidate(key)` likewise leaves the key absent from that cache object. In Spring Cache, `Cache.evict(key)` removes the entry; check your provider and key scope.

**However, full system behavior still has side effects:**

```text
T1: process event e42 -> DEL -> key absent
T2: request reads v42 from source and refills cache with v42
T3: event e42 redelivered -> DEL -> deletes the freshly loaded v42
```

Post-replay state lacks the cache entry, causing **unnecessary misses and origin load**. With pure cache-aside querying an accurate source, the new miss simply reloads current data. Still, this is not **system-wide idempotency in latency/load**, and in-flight requests can trigger load races.

Especially for list/page caches, repeatedly wiping thousands of keys can spark miss storms. **Deduplication helps both correctness and performance.**

## 6. Level 2: Deduplication by `eventId`

A consumer can maintain `processed(eventId)` markers and skip already-completed events:

```text
onEvent(e):
    if processed(e.eventId):
        ACK, do not reprocess

    invalidateAffectedCache(e)
    recordProcessed(e.eventId)
    ACK
```

**This pseudocode is unsafe if steps are independent:** two consumers may concurrently read "not processed" and both invalidate; or invalidation succeeds and a crash occurs before `recordProcessed`. To avoid non-idempotent side effects, use **atomic operations**, or ensure retries within the failure window remain safe.

### 6.1. Storage Choices for Deduplication

| Dedup Marker Store | Pros | Limitations |
| --- | --- | --- |
| Consumer local memory | Very fast | Lost on restart; not shared across instances |
| Redis key by `eventId` with TTL | Easy to implement, shared across consumers | Dedup TTL must span replay window; high event volume creates many keys |
| Database with unique `eventId` constraint | Can share source transaction with DB side effects | Not atomic with Redis or external message brokers |
| Durable log/state store | Useful when stream processors manage state | Requires understanding platform guarantees/retention |

**Never record "processed" before the side effect and treat that as success.** If the marker persists while invalidation fails, retries get skipped and caches stay stale. That is a common design bug.

You can use an **atomic** operation combining dedup check and control-state update within the same Redis hash slot; or keep side effects safely idempotent to re-execute and mark `done` only after completion.

### 6.2. Choosing Dedup Retention Duration

If the broker can replay events after 7 days while dedup keys live 1 hour, an old event can be treated as new. This may not corrupt values if invalidation is `DEL` with version guards, yet still causes unnecessary load spikes.

Evaluate:

- Broker retention/retry windows and manual replay procedures.
- Capacity budget for processed `eventId` entries.
- Whether a monotonic version guard rejects stale events after dedup markers expire.
- Whether long-term auditing requires storing dedup records in a more durable store than cache.

**`eventId` answers only whether that specific event is duplicated**; two events with different IDs carrying overlapping source changes still require proper business/version logic.

## 7. Level 3: Source-Version Processing and Fencing

If the data source emits a `sourceVersion` **monotonically increasing per aggregate**, handlers can ignore events no newer than the version already applied:

```text
lastAppliedVersion[tenant-42/SKU-123] = 42

Event (SKU-123, v42) -> skip as already applied
Event (SKU-123, v41) -> skip as stale
Event (SKU-123, v43) -> evaluate and apply
```

This rule helps curb duplicates and reordering, **provided it is applied within the right scope**:

- `sourceVersion` must be updated and committed reliably by the source.
- `lastAppliedVersion` must be stored and updated atomically with the corresponding side effect, or paired with recovery retries.
- If a consumer processes `v43` before `v42`, skipping `v42` is safe **only if `v43`'s side effects cover every dependency `v42` needed to touch**, or the consumer processes each transition thoroughly.
- Never assume one entity's version substitutes for every query group's generation.

### 7.1. A Case Where Misusing `lastVersion` Misses a Group

Suppose a product moves:

```text
v41: category = A
v42: category = B
v43: category = C
```

Event `v43` arrives first; the consumer invalidates only groups B and C and saves `lastVersion=43`. Event `v42` arrives later and is skipped because `42 <= 43`. Group **A** may never have been invalidated!

To prevent this:

1. **Enforce per-aggregate ordering** and do not drop group-impacting transitions.
2. **Resolve source state and potentially affected old groups** under a sufficiently strong contract, invalidating the superset.
3. **Use coarser generations** by tenant/domain/index when dependent groups cannot be fully inferred.
4. **Track per-group impact** or emit aggregated event data so newer versions encompass prior transitions.
5. Add TTL/reconciliation for lost events.

**Lesson:** dropping old events by `sourceVersion` may make sense for **a single-entity detail cache**, yet can be unsafe for **lists/searches whose dependencies shift across versions**.

### 7.2. Content Version Differs From Cache Generation

- `sourceVersion`: source data version of an entity/aggregate.
- `cacheSchemaVersion`: key/value structure version, e.g., `product-detail:v3`.
- `groupGeneration`: generation of a cache group (category, tenant, index), rotated when all old keys in the group must stop being used.

These numbers carry different meanings and scopes; never swap them interchangeably.

## 8. Generations: Preventing Duplicate Processing From Creating Wasted Generations

One way to invalidate many query results is embedding generation into keys:

```text
Metadata:
catalog:prod:gen:tenant-42:category-accessories = 17

Query key:
catalog:prod:category-list:v3:tenant-42:accessories:g17:page-1
```

After a category-change event, the consumer increments generation to 18. Readers seeing generation 18 look up `...:g18:...` and ignore `g17` copies.

**Classic idempotency bug:**

```text
1st processing of e42: INCR generation 17 -> 18
2nd processing of e42: INCR generation 18 -> 19
3rd processing of e42: INCR generation 19 -> 20
```

Even freshly warmed `g18` caches get abandoned, causing misses. You cannot call the entire handler idempotent merely because `INCR` is atomic. **Atomicity is not idempotency**.

The right approach is **deduping `eventId` and incrementing generation in one atomic operation** at the state store; across multiple groups/cluster slots, dedicated coordination or recovery is needed.

### 8.1. Lua Example: Atomic Dedup and Generation Increment for One Group

The example below **illustrates one group only** with both keys in the same Redis hash slot; it is not a global cross-group/cross-tenant transaction.

```lua
-- KEYS[1] = processed-event marker key (by eventId and group)
-- KEYS[2] = group's generation key
-- ARGV[1] = marker retention in seconds, > 0

local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("invalid dedup ttl")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    return {0, redis.call("GET", KEYS[2]) or "0"}
end

local generation = redis.call("INCR", KEYS[2])
redis.call("SET", KEYS[1], "done", "EX", ttl)
return {1, tostring(generation)}
```

Both `INCR` and `SET marker` run atomically in the same script on one Redis server/slot: no other thread interleaves between them; with proper key naming, duplicate deliveries while the marker lives will not bump the generation again.

Mandatory assumptions and limits:

- Both keys **must share the same hash slot** on Redis Cluster; you may use **group-specific** hash tags if atomic multi-key execution is truly needed, while avoiding piling hot groups onto one slot.
- Generation keys must be **protected from eviction/reset** if resetting lets readers fall back to old-generation keys. Do not treat them as disposable result caches with arbitrary TTLs.
- `eventId` must be stable and dedup markers must distinguish **event + group**. An event affecting two groups must handle each group per contract, never using one shared marker that accidentally skips the second group.
- Markers have TTLs, so they **do not guard against eternal replays**. Pair with source versions or a more durable store where needed.
- Across multiple Redis shards or mixed side effects, the script **does not create a system-wide transaction**.
- On Redis errors/timeouts, consumers ACK only upon receiving a valid outcome; when script execution status is uncertain, safe retry within the marker window is an advantage.
- Test generation counter bounds, overflow policy, execution privileges, and key hotness; this is an algorithmic illustration, not a complete production setup.

**Crucial:** this script guarantees **at most one generation bump per `(eventId, group)` while the marker exists**, yet does not verify whether the event logically affects the group or whether search indexes have synced.

### 8.2. Generations and In-Flight Stale-Load Races

```text
T1  Request A reads generation=17, starts loading page from source
T2  Database commits update, consumer increments generation to 18
T3  Request A writes old result into key ...:g17:page-1
T4  Request B reads generation=18, uses key ...:g18:page-1
```

Request B misses the stale copy A wrote provided **B sees the new generation**. However:

- If instance B still caches generation 17 in L1, it may still read the old key.
- If invalidation bumps generation before the search index applies the update, `g18` queries can still fetch **stale index results** and cache them for the full TTL.
- Old generations need TTLs or controlled cleanup so memory does not grow unboundedly.

Generations defend against **stale refills into old keys**, yet do not replace source readiness or generation metadata distribution.

## 9. Do Not Abuse "Repeated Deletion Is Always Safe" for Refreshes and Negative Caches

### 9.1. Eviction and Refresh Carry Different Risks

Given an older event `e41`:

- **Evicting** a detail key can cause an extra miss, yet usually does not write old content into cache.
- **Refreshing from `e41`'s payload** can overwrite a newer `v42` copy unless versions are checked.

Example:

```text
T1  Event v42 arrives first; cache stores Product v42
T2  Event v41 arrives later
T3  Handler calls cache.put(key, v41) from payload
T4  Users read stale v41
```

When refreshing from event payloads, **write only newer versions**, using atomic per-key compare-and-set at a suitable provider. If events carry only IDs, workers may invalidate and reload from the source; slow-loader races must still be prevented.

### 9.2. Negative Caching (`NOT_FOUND`) and `CREATE` Events

A nonexistent key may be negative-cached:

```text
catalog:prod:product-lookup:v1:sku-SKU-999 = NOT_FOUND
```

Once the database creates `SKU-999`, `PRODUCT_CREATED` must invalidate the negative marker. **Short negative TTLs** limit error duration yet do not guarantee immediate visibility after creation.

A common race:

```text
T1  Request A reads DB: NOT_FOUND, has not written cache yet
T2  Transaction creating SKU-999 commits
T3  Consumer evicts negative marker (absent at that moment)
T4  Request A writes stale NOT_FOUND
```

Use generation/version/fencing or appropriate source coordination when requirements are strict. **Repeated eviction alone cannot stop repopulation races.**

### 9.3. `DELETE` and `RESTORE`: Tombstones or Deletion Versions

If an entity is deleted at `v44`, a slow request loading `v43` must not recreate cache with the old value when business rules forbid reading deleted records. A **versioned tombstone**, or generation/fencing mechanism, can preserve the fact that "the latest state is deleted."

Calling `DEL` without keeping any deletion-version marker lets old requests write back pre-delete data. In some systems, verify at the authoritative source before sensitive decisions.

## 10. Invalidation Scope Must Match Dependency Scope

An idempotent event deleting the wrong keys is still a broken design. Identify the **dependency unit**:

| Cache Type | Event Scope to Review | Notes |
| --- | --- | --- |
| Product detail | Tenant + `productId` + locale/schema | Easy key lookup with a stable contract |
| Category lists | Old and new categories, filters, sorts, pages | One create/delete can shift many pages |
| Search results | Index, tenant, query group, ranking/facets | Hard to list every query from `productId` alone |
| Contract pricing | Tenant, price-list, currency, `productId` | Avoid cross-tenant deletes or writes |
| Authorization cache | User/scope/role, policy version | High risk; verify at source at decision time if needed |
| L1/L2 | JVM instances + Redis/shared metadata | L2 eviction does not automatically evict all L1s |

If event `v43` moves category B → C while `v42` moved A → B, the consumer must not skip `v42` merely for its lower version without invalidating A. A safer option is invalidating at a **broader domain scope**, paired with TTL/admission/cold-miss monitoring; the trade-off is higher origin load.

Never run `FLUSHALL` or `FLUSHDB` to process a single event in shared Redis: the blast radius is far too wide. Avoid `KEYS pattern` on request paths; `SCAN` iterates incrementally without providing an atomic namespace-wide delete transaction.

## 11. Distributing Events Across Multiple Cache Tiers

A common architecture:

```text
Catalog database
      |
  Durable outbox
      |
 Broker / event log
      |
      +--> Invalidation worker --> Redis L2 / group generation
      |
      +--> Notify application instances
                                  |
                                  +--> Caffeine L1 on A
                                  +--> Caffeine L1 on B
                                  +--> Caffeine L1 on C
```

**Redis Pub/Sub** broadcasts notices quickly, yet offline subscribers **miss** notifications. If delivery is mandatory for freshness, pair with replay/recovery or generation/TTL protection.

With **Redis Streams consumer groups**, multiple consumers in **the same group** share work across messages; each instance does not automatically receive a copy to clear its L1. Broadcasting to all instances requires a fan-out path, dedicated per-instance groups, or suitable generation checks.

Applications can combine:

- **L1 Caffeine:** delete key in the local instance on event arrival, bounded by a short TTL.
- **L2 Redis:** delete shared key or bump group generation.
- **Generation control:** readers check the active generation (or receive generation updates) to avoid reusing stale caches.

Never equate one invalidation worker's ACK with **every cache across every machine being cleared**. Freshness contracts must specify the exact milestone considered complete.

## 12. Caffeine, Redis, and Spring Cache in Event Handlers

### 12.1. Caffeine: Idempotent Within the Current Cache Object

Local example:

```java
import com.github.benmanes.caffeine.cache.Cache;

void onProductChanged(
        ProductChanged event,
        Cache<String, ProductDetail> localCache) {

    String key = keyBuilder.detail(
            event.tenantId(),
            event.aggregateId());

    localCache.invalidate(key);
}
```

This is a condensed snippet; `ProductChanged` and `keyBuilder` are hypothetical business components. Calling `invalidate(key)` twice does not leave the cache object in two different states because the key is absent either way.

**Limitations:** if the handler also emits downstream events, bumps revisions, or refreshes from payloads, those side effects require separate control. Caffeine is an in-JVM cache; it **does not persist dedup markers across restarts** and does not invalidate other JVMs. Processing a message on instance A does not clear L1 on B or C.

### 12.2. Redis: Exact-Key `DEL` and Atomic Generations

For identifiable detail keys:

```text
DEL catalog:prod:product-detail:v3:tenant-42:sku-SKU-123:vi
```

For multi-variant lists, use group generations instead of hunting down thousands of query keys:

```text
GET catalog:prod:gen:tenant-42:category-accessories
```

Redis `INCR` is **atomic** yet **not idempotent**. If every duplicate event triggers `INCR`, generation climbs needlessly and causes cold misses. Bind deduplication to generation updates using scripts/transactions aligned with your Redis topology, as shown in Section 8.

A `lastProcessedVersion` key stored in Redis with a TTL must be evaluated carefully: once evicted or expired, consumers can treat an old event as new. For critical control metadata, ensure appropriate durability/recovery, or read versions from the source.

### 12.3. Spring Cache: Annotations Do Not Create Exactly-Once

Example:

```java
@CacheEvict(
    cacheNames = "product-detail",
    key = "#event.tenantId() + ':' + #event.aggregateId()"
)
public void evictProduct(ProductChanged event) {
    // Method intercepted per Spring Cache configuration.
}
```

`@CacheEvict` expresses a delete operation. It **does not check `eventId`**, order messages, guarantee an outbox, sync all L1 caches, or provide atomic transactions across DB, broker, and Redis.

Watch out for:

- Under standard proxies, internal `this.evictProduct(event)` calls may bypass the cache interceptor.
- Providers must use the same cache name, prefix, and key generator used during writes.
- `allEntries = true` can chill **an entire cache name**, including other tenants/domains if scoped too broadly.
- `@TransactionalEventListener(phase = AFTER_COMMIT)` runs post-commit in-process, **not replacing a durable outbox** when events must survive crashes.

For complex handlers, build an **explicitly contracted invalidation service**, treating Spring Cache as a cache-operation primitive rather than a full distributed consistency strategy.

## 13. Retries, Partial Failures, and Dead-Letter Queues

### 13.1. Failure Classification

| Failure | Handling Approach | What Not to Do |
| --- | --- | --- |
| Redis timeout; uncertain execution | Retry idempotent handler with bounded backoff | Mark done without proper confirmation |
| Broker duplicate delivery | Check `eventId`/version and skip redundant side effects | Bump generation on every delivery |
| One cache group cleared, another fails | Retry incomplete portion or track markers per group | Record "entire event processed" prematurely |
| Malformed schema or missing tenant | Route to error queue/DLQ and alert per policy | Guess keys and purge broadly |
| Out-of-order version | Apply source/group rules or conservative invalidation | Write stale values into cache |
| Chronic consumer lag | Apply backpressure, scale cleanly, monitor oldest pending | ACK before processing just to shrink backlog |
| Redis or L1 unavailable | Retry/reconcile, TTL fallback, domain fail-safe | Claim freshness guarantees are met when unreachable |
| Replay after dedup marker expired | Rely on version/fencing/superset handling | Assume marker TTL protects forever |

### 13.2. When an Event Affects Multiple Keys/Groups

Suppose an event moves category A → B and must increment **two groups' generations**. If A succeeds and B fails:

```text
process(e42, group=A) -> DONE
process(e42, group=B) -> ERROR
```

A straightforward solution tracks **`(eventId, group)`**, not just `eventId`. On retry, A is skipped while B is retried. When two groups live on different Redis Cluster hash slots, a cross-slot Lua script cannot make both one atomic transaction. Choose among:

- Accept **per-group eventual invalidation** with retries and durable progress state.
- Use a suitable coordination store for required transactions/state tracking.
- Widen generation/domain scope to fewer groups, accepting larger cold misses.
- Under strict requirements, solve consistency at the data/control layer rather than forcing Redis Cluster into cross-slot transactions.

### 13.3. DLQ and Replay Are Not the End of the Lifecycle

Messages entering a **DLQ** require human or automated root-cause handling to decide between replay and permanent failure. Before replaying an old event, check:

- Are `eventId`, `schemaVersion`, tenant, and key scope still valid?
- Can it apply under the current version, or must a broader domain be invalidated?
- Is there risk of overwriting new content with a stale payload?
- Was a freshness SLA breached while the event sat in the DLQ?

Never delete a dedup marker just to force replay of a partially processed event without knowing per-group status; you may bump generations needlessly or skip unfinished work.

## 14. Measuring Correctness and Cost of Duplicate Events

A system may "never corrupt data" on duplicate events yet still trigger a **cache miss storm**, hurting the data source and p99 latency. Measure both correctness and operational efficiency.

| Metric | Verification Question |
| --- | --- |
| **Events received / unique events** | How many events were delivered vs. distinct events? |
| **Duplicate suppressed rate** | How many duplicate events had side effects skipped? |
| **Out-of-order / stale event rate** | How many events carried versions older than applied state? |
| **Invalidation lag** | How long from source commit until readers are protected from old caches? |
| **Event backlog / oldest pending age** | Are consumers keeping pace with source changes? |
| **Retry, DLQ, partial failure count** | Are there persistent errors or missed groups? |
| **Generation increments per unique event/group** | Does one duplicate event bump generations multiple times? |
| **Cache hit/miss and origin QPS** | Is dedup/invalidation chilling caches excessively? |
| **p50/p95/p99 latency** | How is the read path affected after invalidation waves? |
| **Stale served / correctness violations** | Is stale data served past committed freshness deadlines? |
| **Generation metadata size / old-key bytes** | Are metadata and old-generation keys consuming excessive RAM? |
| **L1 vs. L2 invalidation discrepancy** | Are any instances serving stale copies despite Redis eviction? |

**Do not use individual `eventId`s or cache keys as time-series labels** in high-volume systems; high cardinality can overwhelm metrics backends. Use access-controlled and retention-bounded logs/traces for per-`eventId` investigation, while aggregating metrics by app, environment, domain, and outcome.

### 14.1. Recommended Test Matrix

| Scenario | Pass Criteria |
| --- | --- |
| Same event delivered twice consecutively | Handler produces no unintended non-idempotent side effects |
| Duplicate delivered to concurrent workers | Does not double-increment generation or duplicate side effects on the same group |
| Crash after invalidation before ACK | Retry does not corrupt state; processing completes cleanly |
| Crash after writing marker before side effect | Design does not drop the invalidation |
| Event `v43` arrives before `v42` | No regression; old/new query groups are not missed |
| Old miss request finishes after invalidation | New-generation readers do not hit stale results |
| `CREATE` event while negative cache lives | `NOT_FOUND` invalidated or version/fencing protects callers |
| `DELETE` followed by `RESTORE` | Stale pre-delete values never revive; current state observed properly |
| Event affects two groups; second fails | Retry finishes second group without endlessly chilling first group |
| Redis L2 cleared while L1 instance offline | TTL/generation/reconciliation honors SLA |
| Consumer misses broker message, outbox holds it | Replay/reconciliation re-emits and processes safely |
| Very old replay after dedup TTL expires | Version guard or conservative strategy prevents regression |
| Search index updates late | Do not mistake "cache evicted" for "search index fresh" |
| Cache under memory limit | Generation/dedup metadata managed without faulty resets |

### 14.2. Purposeful Load Testing

Simulate a workload:

- 1,000 reads/sec across 100 keys, with 10 very hot keys.
- 100 update events/minute, broker delivering each event 1–3 times.
- Some out-of-order events and some slow refill requests.
- Same TTLs, eviction, and memory limits as the target system.

Compare **no-dedup** handlers against **dedup + generation** handlers. Expectations are fewer unnecessary generation bumps and lower duplicate-induced misses, though real numbers depend on hot sets, reload capacity, and coordination strategy.

**Never equate "ACKed" with "all readers see new data."** Measure up to the exact milestone defined in your consistency contract.

## 15. Case Study

A catalog service maintains a product-detail cache and category-based list caches. Every database change emits events to an at-least-once broker; product `SKU-123` transitions:

```text
v41: category = A
v42: category = B
v43: category = C
```

Two application instances use Caffeine L1 and share Redis L2. The system stores per-category generations. Workers execute `INCR` whenever `ProductChanged` arrives.

The broker delivers event `e43` first, then delivers `e42` twice. Meanwhile, a slow request loading a category A list page is running.

**Questions:**

1. Why can at-least-once delivery deliver `e42` twice even if the first run deleted the cache?
2. Is running `DEL` twice on the same key idempotent regarding key state? Why is that **insufficient** to call the entire pipeline idempotent?
3. With `INCR` on every delivery, how does a duplicate event affect generation?
4. How do `eventId` and `sourceVersion` solve two different problems?
5. If workers keep only `lastVersion=43` and drop lower-version events, why might category **A** miss invalidation?
6. What state-tracking design allows handling an event affecting **categories A and B** without marking the whole event DONE when only A succeeds?
7. When the slow request loading old category A data from generation 17 returns after generation increments to 18, why shouldn't generation-18 readers use it?
8. Does deleting Redis guarantee Caffeine L1 on both instances was cleared? If not, what is needed?
9. When a consumer finishes invalidation yet loses the ACK, how is replay handled?
10. Which metrics prove the solution **misses no stale copies** and **does not chill caches on duplicate events**?

**Reference Hints:**

- At-least-once prioritizes redelivery without confirmed ACK; duplicates are expected.
- Repeated `DEL` leaves the key absent, yet handlers may still bump generations, send alerts, refresh, log, or delete newly reloaded keys.
- `INCR` is not idempotent: duplicates bump generations extra times, discarding freshly warmed entries from the prior generation.
- `eventId` deduplicates a specific event; `sourceVersion` compares freshness/order across changes on **the same entity** per source contract.
- `e43` covers only B → C, while `e42` may be the sole event describing A → B; dropping `e42` forgets A. Need per-aggregate ordering, covered dependencies, or broader invalidation.
- Track progress per `(eventId, group)`; completing one group does not skip the other, and dedup + generation updates need atomicity or safe retries.
- Readers fetching generation 18 build key `g18` and ignore `g17` values; ensure the new generation reaches readers.
- No; Caffeine lives per JVM. Needs fan-out, TTLs, or L1 generation/reconciliation strategies.
- Safe retries; `eventId`/group/version prevents duplicate side effects within the guard window; ACK once target state is reached.
- Track stale served, invalidation lag, duplicates suppressed, generation increments per event/group, L1/L2 divergence, origin QPS, and p95/p99.

## Takeaway

**Designing idempotent invalidation events is more than calling `DEL` repeatedly.** Define event contracts with clear `eventId` and version/scope, make source changes and event emission reliable (using an outbox when needed), ACK only after committed work finishes, and apply dedup and version ordering at the right scope. For group generations, **`INCR` is atomic but not idempotent**: bind deduplication to generation bumps and never drop un-invalidated group transitions. Guard against stale-load races, negative caches, multi-tier Caffeine/Redis divergence, retries, DLQs, TTLs, and metadata memory. Spring Cache supplies cache operations, not automatic exactly-once or global consistency. Finally, verify your design with **freshness, suppressed duplicates, invalidation lag, origin QPS, p95/p99, and capacity metrics**.
