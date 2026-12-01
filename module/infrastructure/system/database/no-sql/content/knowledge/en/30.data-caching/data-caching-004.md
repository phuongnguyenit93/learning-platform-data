# TTL, Staleness Budget, and Invalidation Policies

An e-commerce application uses MongoDB to store product prices, inventory counts, and order statuses. To reduce query load, the team caches frequent reads in Redis. After deployment, p99 latency drops significantly. Then three incidents happen:

1. A product price was updated in the primary source, while some users kept seeing the old price for several minutes.
2. Stock just sold out, yet the cache kept returning "in stock," causing more users to keep placing orders.
3. Access permission to a document was revoked, yet an API-tier cache kept serving content to someone who no longer had access.

Technically, all three cases involve **cached data no longer reflecting authoritative state**. However, they **do not share the same business requirements**. Prices may tolerate a brief stale display if validated later; inventory counts may require re-checking at reservation time; sensitive data may require blocking access under new permissions immediately.

**TTL (Time To Live)**, **staleness budget**, and **invalidation policy** are three components that must be designed together. Setting a 5-minute TTL does not prove users see data stale by at most 5 minutes, nor does it make DELETEs, permission changes, or concurrent writes safe.

This lesson belongs to the **Data Caching** chapter, **Database No SQL** module. We will learn how to define data freshness, choose TTLs, build cache-aside/read-through/write-through/write-behind patterns, handle update and refill races, prevent cache stampedes, combine Redis with a NoSQL source of truth, measure freshness SLOs, test failure scenarios, and build operational runbooks. Examples focus on real-world conditions rather than assuming the cache always holds accurate data.

## 1. The Data Source and the Cache Have Different Roles

A simple architecture:

~~~mermaid
flowchart LR
    U["Application / API"] --> C["Redis cache"]
    U --> D["MongoDB: authoritative source"]
    D -. "Read on miss / sync" .-> C
~~~

Principles:

- **Source of truth** is where recognized business state is decided.
- **Cache** is a copy serving faster queries, usually disposable and rebuildable.
- **Cache hit** proves the key exists in the cache; **it does not prove the value is still accurate at the source**.
- **Cache miss** does not mean the object does not exist; it only means the cache layer lacks valid data under its protocol.
- **TTL expiration** does not mean data has been erased everywhere or that every in-flight request has stopped using the old copy.
- **A successful write at the source** does not automatically ensure cache nodes see the new value.

A product record might look like:

~~~json
{
  "tenantId": "shop-a",
  "productId": "p-101",
  "priceVnd": 149000,
  "availableQuantity": 7,
  "version": 18
}
~~~

The cache should typically store only fields needed by the read path. If a field is an **input to a decision that must not be wrong**, define how it is verified at the source when the decision is made.

## 2. Three Easily Confused Concepts

| Concept | Question answered | Example |
|---|---|---|
| **TTL** | How long is an entry considered valid in the cache from when TTL was set? | 60 seconds |
| **Freshness** | How closely do read results reflect the latest source state? | Already seeing version 20 |
| **Staleness** | How long has a source change gone unreflected on the read path? | New price committed 4s ago, cache holds old price |
| **Invalidation** | When and how is a cache entry removed or marked untrusted? | Delete key after UPDATE |
| **Refresh** | Re-fetching data from the source to replace an entry? | Load version 20 |
| **Eviction** | Removing an entry due to memory or capacity policy? | Evict least-accessed key |
| **Retention** | How long are data/tombstones/events kept in the system? | Keep audit logs 90 days |

**TTL and staleness are not the same.** An entry created 1 second ago can already be stale if the source just changed; an entry sitting around for 20 minutes can still be accurate if the source never changed.

## 3. Cache Entry Age Differs from Source Staleness

Suppose:

~~~text
10:00:00 Redis SET price:p-101 = 149000, TTL 300s.
10:00:01 MongoDB commits new price 139000.
10:00:02 User reads Redis -> 149000.
~~~

At 10:00:02:

- **Cache age**: roughly 2 seconds.
- **Data staleness**: roughly 1 second since the new price committed.
- **Remaining TTL**: roughly 298 seconds.

Without invalidation, staleness can persist for nearly the entire TTL. If a read miss happens right after source commit, the entry may be populated fresh and not stale. The relationship depends on **when the source changes, when cache fill occurs, and how invalidation operates**.

Therefore, a dashboard showing **low cache entry age** is not enough to prove data accuracy.

## 4. Freshness SLOs Must Be Described by Observable Behavior

A requirement might be:

> 99.9% of committed product price updates must become visible at the read endpoint within at most 5 seconds, while infrastructure components operate within their defined SLO ranges.

To measure:

~~~text
t_commit = time the change is acknowledged by the source.
t_visible = time the read path starts returning the new version.

visibilityLag = t_visible - t_commit
~~~

Mandatory questions:

- Which endpoints must meet the SLO?
- Does it include per-instance L1 caches?
- Does it include mobile apps, CDNs, or browser caches?
- Is it measured by **events**, **requests**, or **resources**?
- Which percentile, evaluation window, and exclusion conditions apply?
- Does a DELETE or permission revocation share the same SLO as prices, or have stricter requirements?

**p99 cache hit latency** is a performance metric, not **p99 visibility lag**.

## 5. Absolute TTL: A Fixed Expiration Deadline

With an **absolute TTL**, once an entry is set:

~~~text
SET at 10:00:00
TTL = 60 seconds
Expires at 10:01:00
~~~

GET operations do not extend the deadline.

Pros:

- Easy to predict how long an entry is retained.
- Prevents stale data from living indefinitely simply because it is read frequently.
- Fits cache-aside for many read workloads.

Limitations:

- The source can change immediately after cache population, leaving the entry stale for nearly the full TTL.
- Many keys expiring simultaneously can cause a spike at the source.
- TTL only governs the cache entry—it does not synchronize local caches, CDNs, or clients.

If the cache **does not refresh TTL with stale values** and every miss reads a sufficiently fresh source, a 60-second TTL is one input to estimating stale display windows, **not an unconditional end-to-end guarantee**.

## 6. Sliding TTL: Renewed on Every Access

With **sliding expiration**:

~~~text
10:00 SET key, TTL 60s.
10:00:50 GET -> extends to 10:01:50.
10:01:40 GET -> extends to 10:02:40.
...
~~~

A hot key can stay alive for a very long time while continuously read. Without invalidation or source checks, **a stale value can persist indefinitely as long as reads keep arriving**.

Sliding TTL can be useful for sessions or caches without tight freshness bounds, but requires:

- Invalidation policy when the source changes.
- A separate **absolute maximum lifetime** or max staleness if the data can mutate.
- Extension limits or version checks per business needs.

**Never use sliding TTL as a substitute for data freshness.**

## 7. Soft TTL, Hard TTL, and Permitted Staleness Windows

An entry can carry two timestamps:

~~~json
{
  "value": {"priceVnd": 149000},
  "sourceVersion": 18,
  "freshUntil": "10:00:30Z",
  "serveStaleUntil": "10:01:30Z"
}
~~~

Rules:

| Time | Behavior |
|---|---|
| Before `freshUntil` | Serve from cache if valid per guards |
| Between `freshUntil` and `serveStaleUntil` | May serve stale **if endpoint allows**, while refreshing |
| After `serveStaleUntil` | Do not serve entry; load source or return error |

**Soft TTL** marks when a refresh is needed. **Hard TTL** marks when the stale copy must no longer be used under contract.

Note: if hard TTL is checked only by the application, the Redis key may still exist physically. Code must check the timestamps and **refuse the stale branch past the deadline**. Conversely, deleting the Redis key at soft TTL removes the stale copy needed for stale-while-revalidate.

## 8. Stale-While-Revalidate (SWR)

SWR returns stale cache data within an allowed window while refreshing in the background or via another request.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant K as Cache
    participant D as Source
    C->>A: GET product
    A->>K: GET cached entry
    K-->>A: value v18, soft TTL expired
    A-->>C: value v18 (allowed stale)
    A->>D: refresh with bounded work
    D-->>A: value v19
    A->>K: store v19 with freshness metadata
~~~

Pros: cuts latency on hot paths and smooths load when many entries need refreshing.

Conditions:

- The product owner accepts the staleness window.
- There is a **hard limit** and protection against unbounded refreshes.
- Refreshes are coalesced, bounded, and version-aware.
- Observability tracks how much stale data is served.
- Security/access control does not rely on a stale permission cache.

If every GET serves stale and triggers an independent refresh, SWR can cause a **stampede** just like cache misses.

## 9. Stale-If-Error

When the source fails, certain read-only endpoints may serve a stale copy within limits:

~~~text
Normal:
  cache fresh -> serve.

Source temporarily down:
  cache stale 20s -> serve if policy permits.

Cache stale 5m:
  do not serve if hard limit is 60s.
~~~

Behaviors:

- **Bounded fail-open:** serve stale to maintain UX for low-sensitivity paths.
- **Fail-closed:** return error / re-read trusted source; never use stale cache.
- **Degraded response:** return data labeled with freshness and restrict actions.

Never apply a stale-if-error policy to **checkout pricing, access permissions, quota granting decisions, or reservable inventory counts** when the business requires strong correctness.

A prolonged source outage must never silently discard stale limits just to "preserve availability."

## 10. Redis TTL: Fundamental Operations

Redis supports TTLs in seconds, milliseconds, and explicit expiration timestamps.

Illustrative Redis CLI examples:

~~~redis
SET product:shop-a:p-101 "{\"priceVnd\":149000,\"version\":18}" EX 60
GET product:shop-a:p-101
TTL product:shop-a:p-101
PTTL product:shop-a:p-101
EXPIRE product:shop-a:p-101 30
DEL product:shop-a:p-101
~~~

Meaning:

- **SET ... EX 60:** writes value and sets a 60-second TTL in one command.
- **TTL:** remaining lifetime in seconds, with special negative values when the key is absent or has no expiry.
- **PTTL:** millisecond precision.
- **EXPIRE:** sets or updates the expiration time.
- **DEL:** deletes the key (`UNLINK` can substitute in scenarios wanting asynchronous memory reclamation).

Redis also has **PX, EXAT, PXAT, PEXPIRE, PERSIST, GETEX** variants; selection depends on your Redis API and version. **GETEX** can modify TTL upon read, so misusing it turns an absolute TTL into a sliding TTL.

Never issue a `SET` without expiry on a cache path assuming the old TTL remains: **certain overwrite operations alter or clear expiry**—always check exact command semantics.

## 11. Expired TTL Keys Are Not Always Reclaimed Immediately

Redis commonly combines:

- **Lazy expiration:** detects an expired key when it is accessed.
- **Active expiration:** periodically samples and cleans a portion of expired keys.

The system may treat an expired key as invalid before physical memory is completely freed.

Therefore:

- **TTL is not a guarantee that RAM will drop byte-for-byte on schedule.**
- Physical entry counts or memory usage alone cannot confirm entries are still valid.
- Monitor memory pressure, expired keys, and evictions separately.

Cache TTL is also completely distinct from **erasing personal data from all replicas, backups, or offline clients**.

## 12. Cache Expiration Differs from Cache Eviction

| Mechanism | Trigger | Consequence |
|---|---|---|
| Expiration | TTL elapsed over time | Entry invalid per expiry |
| Eviction | Memory/capacity limit and policy | Entry may be dropped **before TTL** |
| Invalidation | Source/event/app detects stale copy | Delete or mark for reload |
| Manual purge | Ops/incident/security | Remove a scope of data per runbook |

In Redis, the **maxmemory policy** governs behavior under memory pressure—dropping keys or rejecting writes depending on configuration. Never assume Redis only removes keys when TTL expires.

If cache evictions spike:

~~~text
More misses -> more source reads -> higher latency/load
~~~

Thus cache capacity and eviction rates belong directly in TTL effectiveness calculations.

## 13. Cache-Aside (Lazy Loading)

A common pattern when the application controls the cache directly:

~~~mermaid
flowchart TD
    A["GET product"] --> B{"Cache hit?"}
    B -->|"Yes"| C["Return cache if freshness policy passes"]
    B -->|"No"| D["Read authoritative source"]
    D --> E["Set cache with TTL/version"]
    E --> F["Return data"]
~~~

Pseudocode:

~~~text
readProduct(id):
  cached = cache.get(id)
  if cached is permitted and fresh:
      return cached

  value = source.read(id)
  cache.set(id, value, ttl)
  return value
~~~

Pros:

- Only caches keys that are actually accessed.
- Easy to add to existing applications.
- Can degrade to reading the source when Redis is unavailable.

Cons:

- First miss incurs extra latency.
- Invalidation must be handled by the application or a pipeline.
- Prone to **stale refill** races between source read and cache set.
- Hot key TTL expiration can trigger stampedes.

## 14. Cache-Aside Write: Update Source First, Then Invalidate

A standard sequence:

~~~text
1. UPDATE authoritative DB.
2. DB commit succeeds.
3. DEL cache key (or emit invalidation event).
4. Return result per API contract.
~~~

**Do not invalidate before the source commits and consider it done.** If a cache miss occurs while the source still holds the old price, it can repopulate the old price, with no further invalidation after commit.

Even so, **commit then DEL** is **still not enough to eliminate all races**, because an earlier in-flight read can write to the cache after DEL. We examine exact timelines shortly.

If the DB write succeeds but the process crashes before DEL, the cache remains stale. For reliable freshness, use **outbox/CDC** or a recovery mechanism so invalidation intents are never lost.

## 15. Read-Through Cache

In read-through, the cache tier or a data-access library takes responsibility for fetching from the source on a miss.

~~~text
Application -> Cache provider
                  |
                  +-- hit -> value
                  +-- miss -> load from source, store, return
~~~

Benefits:

- Shared loading and instrumentation logic.
- Less scattered cache-aside boilerplate.
- Easier to coalesce loads at a single point.

Limitations:

- The provider must know how to load with the proper authorization/tenant scope.
- Still subject to invalidation and stale refill races.
- Not all NoSQL/cache frameworks support read-through with identical semantics.
- Do not push core business invariants into a generic cache adapter lacking full control.

Read-through does not automatically create **strong consistency** between cache and source.

## 16. Write-Through Cache

In write-through, the application writes through a coordinating tier:

~~~text
Application -> Write-through layer
                  -> Authoritative store
                  -> Cache update
~~~

The goal is updating the cache along the write flow to shrink stale windows.

Questions you must ask:

- If the source write succeeds and the cache update fails, what happens?
- If the cache succeeds first and the source commit fails, what happens?
- Is there a shared transaction?
- Can two concurrent writes update the cache out of order?
- After which step does the API return success?

**Write-through implies strong consistency only if the implementation enforces a protocol guaranteeing it**, not merely because of the pattern's name.

Commonly, establish **the source as authority**, then apply versioned updates/invalidation and retries on cache failure.

## 17. Write-Behind / Write-Back

Write-behind writes to the cache/queue first and flushes to the source later:

~~~text
Application -> Cache/buffer -> async flush -> Database
~~~

It can cut write latency, yet introduces risks:

- Cache/queue losing unflushed data.
- Incorrect flush ordering.
- Restarts causing duplicate writes.
- Source rejecting a mutation after the client already received ACK.
- Requires durable logs, idempotency, and recovery.

If the cache is the only place aware of an unflushed write, **it is no longer a disposable copy**. You must design durability, replication, WAL, and ownership accordingly rather than relying on pure-cache assumptions.

**Never use write-behind for operations whose ACK promises durable source commitment** unless a protocol satisfies that requirement.

## 18. Combining Active Invalidation and TTL

There are two paths:

**Active:**

~~~text
Source UPDATE/DELETE
  -> invalidation event
  -> cache delete/update
~~~

**Passive:**

~~~text
Cache TTL expires
  -> next read loads from source
~~~

When combined:

- Invalidation makes new data visible much faster than TTL.
- TTL bounds certain missed-invalidation errors **if TTL is not refreshed with stale data and reads hit a sufficiently fresh source**.
- TTL makes fallback safer, yet does not replace source-of-truth checks for critical decisions.
- Monitoring must catch broken invalidation pipelines rather than letting TTL mask failures indefinitely.

**TTL is a conditional safety net, not proof of an accurately synchronized system.**

## 19. Transactional Outbox and CDC for Invalidation

Classic failure:

~~~text
1. MongoDB commits price version 19.
2. App intends to DEL cache.
3. App crashes before DEL.
~~~

The cache may retain v18 until TTL expires.

A design:

~~~text
DB atomic unit:
  UPDATE product rev19
  SAVE outbox event ProductUpdated(rev19, operationId)
COMMIT

Relay:
  reads outbox or CDC
  publishes invalidation event

Consumers:
  invalidate/update Redis + L1 caches
~~~

Key points:

- The outbox record and source mutation must share **atomic commit fate** within the supported transaction scope.
- Relays may redeliver events; consumers must be idempotent.
- Events can arrive out of order, so carry revision/generation metadata.
- DELETEs need tombstones or version floors so old UPDATE events do not resurrect deleted records.
- Pipeline lag becomes a **freshness metric**.

A reliable pipeline still needs retries, dead-letter handling, reconciliation, and monitoring.

## 20. Tricky Race: Stale Refill After Invalidation

Suppose cache-aside and UPDATE run in what appears to be a sensible order:

~~~text
t1  Reader R cache miss.
t2  R reads MongoDB price=v18.
t3  Writer W updates MongoDB price=v19, COMMIT.
t4  W DELs cache key.
t5  R SETs cache price=v18, TTL=300s.
t6  Other readers see v18.
~~~

**Post-commit DEL already ran**, yet the stale value returned due to an old request **populating late**.

~~~mermaid
sequenceDiagram
    participant R as Reader R
    participant D as Source DB
    participant W as Writer W
    participant C as Cache
    R->>C: GET -> MISS
    R->>D: READ
    D-->>R: version 18
    W->>D: UPDATE version 19, COMMIT
    W->>C: DEL key
    R->>C: SET version 18, TTL 300s
    Note over C: Cache contains stale copy again
~~~

This is a **race between read, invalidation, and cache fill**. Lowering TTL only shortens some consequences; it does not fix the root cause.

## 21. Fixing the Race: Version-Aware Population

One approach is attaching the **source version** to every cache entry:

~~~json
{
  "productId": "p-101",
  "priceVnd": 149000,
  "sourceVersion": 18
}
~~~

Once version 19 is recorded in the cache or a metadata store, any request attempting to write version 18 is rejected.

Conceptual logic:

~~~text
cacheWrite(candidate):
  atomically compare candidate.version to cache.highestKnownVersion
  if candidate.version < highestKnownVersion:
      reject stale fill
  else:
      write candidate and update version metadata
~~~

Conditions:

- Versions must be **issued by the authoritative source**, never guessed by readers.
- Version comparison and payload write must be **atomic at the cache/sink**.
- Invalidation events should carry a **minimum accepted version**.
- Deleting a key or letting TTL expire must not discard the high-watermark in a way that allows v18 back in.
- If tight freshness is required, read version metadata from the authority or use a stronger synchronization protocol.

**Comparing only against the version currently stored in the cache is insufficient** if the cache key was just DELed and the version floor vanished with it.

## 22. Versioned Keys and Generation Keys

Another technique embeds the version in the cache key:

~~~text
product:shop-a:p-101:v18
product:shop-a:p-101:v19
~~~

Once a reader knows **authoritative `currentVersion=19`**, it reads only key v19. Even if v18 remains, it is never selected.

Pros:

- No in-place overwrites of the same key across versions.
- Per-version immutable results can be cached.
- Easier to stop stale writers from writing to the new version's key.

Trade-offs:

- Readers must obtain **`currentVersion`** from a trustworthy place.
- If the `currentVersion` pointer itself is cached stale, readers can still pick v18.
- Old keys consume memory until cleaned up or expired via TTL.
- Generation protection is needed when data is DELETEd and RECREATED.

**Versioned keys are only as strong as the mechanism selecting the current version.** Never claim strong consistency if `currentVersion` comes from another eventually consistent cache.

## 23. Delayed Double Delete: A Mitigation Heuristic, Not a Guarantee

Some systems use:

~~~text
DB commit.
DEL cache.
Wait briefly.
DEL cache a second time.
~~~

The second DEL can delete a stale copy repopulated by a reader after the first DEL.

However:

- A reader may pause longer than the wait interval.
- The second DEL can be lost if the process crashes.
- It does not completely block replays from other caches.
- A fixed delay never proves the absence of stale fills in a distributed system.

It can serve as a **secondary risk mitigation** for staleness-tolerant workloads, but it does not replace version guards, outboxes, or a proper consistency protocol when correctness matters.

## 24. Cache Stampede / Thundering Herd

A hot key receives 10,000 requests/second:

~~~text
t0  Key TTL expires.
t1  Thousands of requests GET simultaneously -> MISS.
t2  Every request queries the source.
t3  Source overloads and times out.
~~~

TTLs reduce load on hits yet can trigger spikes when entries expire simultaneously.

Mitigations:

- **Singleflight / request coalescing:** one load per key while other requests wait for the result.
- **Time-bounded distributed lock** for hot keys if needed.
- **TTL jitter:** prevent keys from expiring together.
- **Refresh-ahead / SWR:** reload before hard expiration.
- **Rate limits / queues / bulkheads:** protect the source.
- **Bounded stale-if-error** where business-safe.

Coalescing avoids concurrent loads, yet requires timeouts and failure recovery; never let a stalled leader block all readers forever.

## 25. In-Process Singleflight

Pseudocode example:

~~~text
if cache hit:
    return cached

with perKeySingleflight(key):
    recheck cache
    if now hit:
        return cached
    value = source.read(key)
    cache.set(key, value, ttl)
    return value
~~~

**Double-checking** inside coalescing matters: another request may have populated the cache while this request waited for the lock.

However, **in-JVM singleflight** only merges requests inside that single JVM. Across 100 API instances, there can still be 100 concurrent loads for the same hot key. Distributed coordination can help, though avoid making the lock store a bottleneck and handle stale owners/leases.

For critical data, singleflight does not replace version-aware fills.

## 26. Bounded Distributed Locks for Refreshes

A lock decides **who gets to refresh the cache**:

~~~text
Acquire refresh-lock for key K.
If acquired:
  read source.
  publish refreshed cache entry.
Else:
  wait briefly, serve allowed stale, or load source with limits.
~~~

Conditions:

- Locks need TTLs and owner tokens to avoid deleting someone else's lock.
- An old worker may suffer a GC pause past lock expiration.
- If multiple refresh writers can write, enforce **version/fencing guards** at the cache.
- Do not put every read behind a distributed lock if it creates a bottleneck.
- Track metrics for lock contention and refresh failures.

**Refresh locks reduce source load, yet do not automatically guarantee the cache always holds the latest data.**

## 27. TTL Jitter Prevents Simultaneous Expirations

Suppose every key gets an exact 300-second TTL after a batch import. Five minutes later, huge batches of keys miss together.

A policy:

\[
\mathrm{TTL}_{\mathrm{effective}}
=\mathrm{TTL}_{\mathrm{base}}\times U(0.8,1.0)
\]

where \(U\) is a uniform random variable on \([0.8, 1.0]\).

For example, a 300-second base TTL becomes a random 240–300 seconds.

**Jitter should stay at or below the hard freshness budget** if TTL bounds staleness. Multiplying TTL by 1.2 without adjusting the SLO lets some entries outlive the permitted window.

Jitter solves **simultaneous miss peaks**, not stale sources or dropped invalidation events.

## 28. Negative Caching: "Not Found" Is Also a Value

Suppose product **p-999** does not exist yet:

~~~text
GET p-999 -> source NOT_FOUND
Cache "not found" for 60 seconds.
~~~

Five seconds later, the product is created. With 55 seconds left on the negative cache, the API may keep returning **404**.

Negative caching therefore needs:

- Shorter TTLs aligned with creation workflows.
- Invalidation when an object is CREATED.
- Distinguishing **confirmed NOT_FOUND** from **source timeout / permission denied**.
- Tenant scope and authz.
- Never caching 5xx errors as "no record" when the outcome is unknown.

Negative caching helps when many requests ask for non-existent IDs, yet can hide newly created data temporarily.

## 29. Do Not Cache Stale Authorization Results Like Regular Data

Suppose `user-B` has permission to view a document:

~~~text
Cache permission(user-B,doc-42)=ALLOW, TTL 10 minutes.
Admin revokes permission at t=0.
User-B requests at t=1 minute.
~~~

If the API blindly trusts the cached ALLOW, revoked permissions continue leaking content.

For access control:

- Define when new permissions must take effect.
- May require policy checks at the authoritative service or token/permission epochs.
- Invalidation and short TTLs help performance, yet fail "immediate revocation" requirements on their own.
- Cache keys must include tenant, principal, policy context, and appropriate versions.
- Never serve user A's data to user B because the key only used `documentId`.

**A security invariant should never depend on a TTL happening to expire early.**

## 30. Display Price and Checkout Price Differ

Example:

~~~text
Product page:
  display price may tolerate a few seconds of staleness per policy.

Checkout:
  billing price must be based on an authoritative transaction snapshot/rule.
~~~

If the cache displayed an old price:

- The UI can notify the user of a price update at checkout.
- The checkout API reads the authoritative pricing source or a quote valid by version/expiry.
- Never charge based solely on a stale cache key.

Similarly for inventory:

~~~text
UI "in stock" can be an estimate.
ReserveStock must use an atomic condition at the source.
~~~

An **advisory read** endpoint and a **decisional** operation must not blindly share the same consistency guarantee.

## 31. Per-Data-Type TTLs, Not One Global Number

Example policy matrix (illustrative only):

| Data type | Example TTL | Additional conditions |
|---|---|---|
| Slowly changing catalog | 5–30 minutes | Invalidate on admin edits |
| Popular product info | 30–120 seconds | Event-driven invalidation |
| Search results | 10–60 seconds | Tolerates index lag, version/schema |
| Display price | 5–30 seconds | Authoritative price at checkout |
| Display inventory | A few seconds | Conditional write on reserve at source |
| Negative lookup | 1–10 seconds | Invalidate on CREATE |
| Non-sensitive user profile | Depends on change rate | Tenant/user scope |
| Access permissions | Per security policy | Never rely solely on TTL |
| Authoritative payment/ledger | Typically uncached for commit decisions | Transactions/strong validation |

Do not treat ranges in this table as **universal standards**. The right TTL depends on update frequency, business impact, traffic load, propagation delay, and required accuracy.

## 32. Choosing TTL Based on Staleness Cost and Miss Cost

Short TTL:

- Smaller stale windows when event invalidation is absent.
- Increases cache misses and source load.
- May increase network/CPU usage.

Long TTL:

- Usually higher hit ratios for stable data.
- Reduces source reads.
- Lengthens stale exposure if invalidation fails.

A decision model:

\[
C_{\text{total}}(T)
=C_{\text{cache}}(T)
+C_{\text{miss}}(T)
+C_{\text{staleness}}(T)
+C_{\text{operations}}(T)
\]

where \(T\) is TTL; each term depends on workload and policy.

There is rarely a closed-form optimal TTL. Usually you **measure hit ratio, write rate, staleness SLO, and wrong-data impact**, then tune through controlled experiments.

## 33. Estimating Staleness When Relying Only on TTL

Suppose:

- Cache-aside with 60-second absolute TTL.
- No refreshing old values via sliding TTL.
- No SWR or stale-if-error.
- Every cache miss reads a **sufficiently fresh** source.
- Cache fills suffer no stale refill races.
- No other cache tier holds data longer.

If the source changes right after an entry is created, the entry can be stale for **nearly 60 seconds**.

Yet if SWR adds 30 seconds, an entry can be served stale past 60 seconds under policy. If sliding TTL is used, staleness may have no single-TTL bound at all. If an old reader overwrites the cache after invalidation, the bound also shifts to when the stale fill occurred.

**Any staleness guarantee comes attached to assumptions about every load and serve path.**

## 34. Multi-Tier Freshness Budget

Suppose a write must become visible at an API within 5 seconds:

~~~text
Source commit
  -> outbox/CDC relay
  -> broker
  -> Redis invalidation
  -> local L1 cache invalidation
  -> next source read
~~~

Each hop has its own latency. A starting point is budgeting across hops:

| Hop | Example target |
|---|---:|
| CDC relay | 1.5 seconds |
| Broker/consumer | 1.0 second |
| Redis invalidation | 0.5 seconds |
| L1 cache propagation | 1.0 second |
| Margin | 1.0 second |

This is a **design budget**, not proof that end-to-end p99 hits 5 seconds. **You cannot simply sum p99s into a total p99** without accounting for latency distributions and correlation. Measure end-to-end commit-to-visible directly.

Across multiple cache tiers, the slowest factor can dictate user-observed freshness.

## 35. Multi-Level Caches: Application L1, Redis L2

A system:

~~~text
API instance A -> local L1 -> Redis L2 -> MongoDB
API instance B -> local L1 -> Redis L2 -> MongoDB
~~~

On source UPDATE:

~~~text
DEL Redis L2
~~~

**Does not automatically clear L1** on A or B. An instance can still return an old price from JVM memory even when Redis is fresh.

Options:

- Very short L1 TTLs.
- Broadcast invalidation events to all instances.
- Epoch/version checks at L1.
- Skip L1 for sensitive data without guaranteed invalidation.
- Use per-request/per-session caches with explicit lifetimes.

The more cache tiers you add, the clearer you must define **each tier's freshness budget, ownership, and failure modes**.

## 36. CDNs, Browsers, and Mobile Apps Are Caches Too

An API may have deleted the Redis key while the browser keeps a cached response per HTTP cache headers.

Controls needed:

- `Cache-Control` and shared/private cache directives.
- `ETag`/conditional requests.
- CDN purges or cache key versioning.
- Browser service worker storage.
- Mobile offline stores and sync epochs.
- HTTP 304 is only meaningful when validation reflects appropriate source state.

For private content, ensure **responses with PII never enter shared caches lacking authorization partitioning**.

**Redis invalidation does not propagate automatically to CDNs, browsers, or mobile apps.** Before promising "5-second freshness," list every place a response can be cached.

## 37. Cache Keys Must Cover Full Context

A broken key:

~~~text
product:p-101
~~~

if product prices vary by tenant, currency, or price list.

The key may need:

~~~text
product:shop-a:p-101:VND:priceList-v3
~~~

For user-specific responses:

~~~text
profile:tenant-7:user-11:policy-v4
~~~

Fields to consider:

- Tenant/account.
- Resource identity.
- Locale/currency.
- Query parameters/filters/sorting.
- Permission context if responses are authorization-filtered.
- Schema/index version.
- Feature flags affecting the payload.

Wrong keys cause **cache collisions and data leaks**. Overly granular keys cause low hit ratios and high cardinality. Design from response semantics rather than concatenating arbitrary parameters.

## 38. Query Result Caches Are Harder to Invalidate Than Entity Caches

Entity cache:

~~~text
product:shop-a:p-101
~~~

usually has a clear invalidation scope.

Query cache:

~~~text
products:tenant=shop-a:category=shoes:sort=price:page=2
~~~

can be affected whenever any product:

- Changes category.
- Changes price, altering sort rank.
- Is CREATED or DELETED.
- Changes hidden/active status.

A single entity UPDATE can impact **many query cache keys** that the system cannot easily enumerate.

Approaches:

1. Short TTLs for query results.
2. Namespace generations per tenant/category.
3. Event invalidation by dependency tags.
4. Cache IDs and load/validate details separately.
5. Do not cache queries with excessive cardinality or filter combinations.

Updating a product and bumping a category generation invalidates all pages of that category at once; the trade-off is extra misses, yet correctness is far easier to guarantee than enumerating every affected query.

## 39. Namespace Generations for Group Invalidation

Example:

~~~text
catalogGeneration:shop-a:shoes = 27
productsQuery:shop-a:shoes:g27:sort-price:p2
~~~

When a category-affecting change occurs:

~~~text
Increment catalogGeneration -> 28.
Readers use g28.
g27 keys expire via TTL or get cleaned up later.
~~~

Pros:

- Invalidate a logical namespace without scanning or `DEL`ing millions of keys.
- Old data is ignored as soon as readers observe the new generation.

Limitations:

- Readers may cache an **old generation 27**.
- Generation increments need suitable authority and durability.
- Category changes may need to bump **both old and new categories**.
- g27 keys still occupy storage until TTL cleanup.
- Bumping generations too often lowers hit ratios.

**Generation invalidation is only as reliable as reading the currently effective generation.**

## 40. Time-Based TTLs and Clocks

Duration-based TTLs and wall-clock expirations must be distinguished.

An application-level entry:

~~~json
{
  "createdAt": "2026-11-14T10:00:00Z",
  "freshUntil": "2026-11-14T10:01:00Z"
}
~~~

If API nodes have skewed clocks, one node may treat an entry as fresh while another treats it as expired.

Best practices:

- Define a **clock authority** for creating/checking freshness metadata.
- Use server-side TTL commands where appropriate.
- Monitor clock skew and bound infrastructure drift.
- Never trust arbitrary client-sent timestamps to assert freshness.
- Separate **business `effectiveAt`** from **cache `createdAt`/`expiryAt`**.

When the source provides revisions or event sequences, version guards are usually more reliable than comparing node `updatedAt` timestamps.

## 41. Duplicate or Out-of-Order Invalidation Events

Timeline:

~~~text
Product version 18 -> cache v18.
Product UPDATE v19 -> event E19.
Product UPDATE v20 -> event E20.

Consumer receives:
  E20 then E19.
~~~

If the consumer uses events to overwrite cache values:

~~~text
E20 SET cache v20.
E19 SET cache v19.
~~~

The cache regresses to an older version.

Therefore:

- Events carry **`sourceVersion` and `operationId`**.
- Consumers are idempotent by `operationId`.
- Cache updates enforce **compare/version conditions** when event payloads set cache values.
- With invalidation-only `DEL`, duplicate `DEL`s are mostly harmless, though stale refill races still apply.
- A high-watermark/version floor after DELETE blocks old UPSERTs.

Never assume a broker guarantees global ordering across all partitions and consumers.

## 42. TTL and DELETEd Data

A document is DELETED at the source:

~~~text
Source:
  doc-42 = DELETED, revision 19.

Cache:
  doc-42 = LIVE, revision 18.
~~~

If the cache relies only on TTL, users keep reading the live copy until TTL expires. After DEL, an old reader can reload revision 18 unless guarded.

For DELETEs:

- Keep tombstones or retained deletion metadata at the source when synchronization requires it.
- Emit invalidations carrying the revision.
- Projections/consumers must ignore older events.
- Old cache keys must never be mistaken for valid CREATEs.
- Enforce access control at the policy source.
- Run purge processes for copies/backups per policy.

**Cache TTL is not a deletion/tombstone protocol**, especially with offline clients or CDC replays.

## 43. Source NoSQL TTL Differs from Cache TTL

Some NoSQL engines have TTL features for stored data:

| Place | Typical meaning | Key distinction |
|---|---|---|
| **Redis cache** | Entry expires from access per TTL command | Expiration differs from eviction and data erasure |
| **MongoDB TTL index** | Cleans eligible documents periodically via a background TTL process | Deletion can lag; not an instant timer |
| **DynamoDB TTL** | Service asynchronously deletes expired items | No guarantee of deletion at exact `expiresAt` |
| **Cassandra TTL** | Cells/rows logically expire, using tombstones/compaction | Tombstone overhead, repair/GC semantics |
| **Application soft TTL** | Logical threshold triggering refresh | Cache bytes may remain for SWR |

Never substitute a **60-second DynamoDB TTL** for a **rule forbidding reads after exactly 60 seconds** if the service does not guarantee instant deletion. If exact cutoffs are required by business rules, the application must check the expiry field on appropriate read/write paths.

**Database TTL can be lifecycle/retention; cache TTL is a freshness/load policy.** They must not be treated as a single mechanism.

## 44. Redis Eviction and "Out of Memory" Policies

When Redis approaches its memory limit, entries may be evicted before TTL or writes rejected depending on **maxmemory policy**.

Failure modes:

~~~text
High eviction rate
  -> hit ratio drops
  -> source load climbs
  -> latency spikes
~~~

~~~text
Redis OOM / rejects writes
  -> cache fills fail
  -> app must fall back or degrade
~~~

Requirements:

- Sufficient memory for the working set plus overhead.
- Workload-matched TTL/eviction settings.
- Throttling if the source cannot absorb spikes.
- Observability for cache memory and evictions.
- Never rely on Redis cache as the sole holder of uncommitted business writes.

Cache tuning requires **jointly** measuring hit ratio, evictions, freshness, and source load.

## 45. Multi-Region Caches and Network Partitions

A service has:

~~~text
Region A: MongoDB primary/source owner
Region A: Redis-A
Region B: Redis-B
~~~

Source commits v20 in A, while invalidation to B is delayed over WAN.

Questions to answer:

- Does each region have a local cache?
- How do invalidation events travel, and is durable replay supported?
- Can Region B reach the authoritative source during a WAN outage?
- Is serving stale allowed when permissions cannot be verified?
- What are RTO/RPO and policies when a region is isolated?

Do not promise "all regions are fresh within 2 seconds" if regions can lose connectivity for 10 minutes while continuing to serve reads; specify the availability/freshness trade-off and degradation rules.

Lowering cross-region latency with caches must be paired with **per-region consistency contracts**.

## 46. Read-Your-Writes for the Updating User

After a user renames a product:

~~~text
POST /products/p-101 -> update v20 succeeds.
GET /products/p-101 -> Redis still holds v19.
~~~

This is a jarring UX even when eventual consistency satisfies the general contract.

Approaches:

- Return the updated resource/version in the write response and update the UI directly.
- For requests in the same session, **bypass the cache** until the cache reaches the minimum `sourceVersion`.
- Pass `requiredVersion`/consistency tokens on read requests.
- Invalidate the cache and wait for ACK within bounded limits if required by product contract.
- Read from the authoritative source immediately after writes.

Example:

~~~text
GET product with requiredVersion=20.
Cached version 19 < 20 -> must not serve from cache.
~~~

**Read-your-writes is a consistency guarantee with a cost**, not an automatic side effect of small TTLs.

## 47. Java Pseudocode: Entry with Version and Soft/Hard TTL

An illustrative Java model:

~~~java
public record CachedProduct(
    Product product,
    long sourceVersion,
    long freshUntilEpochMs,
    long serveStaleUntilEpochMs
) {}

public enum CacheDecision {
    SERVE_FRESH,
    SERVE_STALE_AND_REFRESH,
    REQUIRE_SOURCE
}

public CacheDecision decide(CachedProduct entry, long nowEpochMs) {
    if (entry == null) return CacheDecision.REQUIRE_SOURCE;
    if (nowEpochMs < entry.freshUntilEpochMs()) {
        return CacheDecision.SERVE_FRESH;
    }
    if (nowEpochMs < entry.serveStaleUntilEpochMs()) {
        return CacheDecision.SERVE_STALE_AND_REFRESH;
    }
    return CacheDecision.REQUIRE_SOURCE;
}
~~~

This is **only time-based freshness decision logic**. Production code also requires:

- Authorization checks before serving.
- Minimum required source version for read-your-writes.
- Refresh singleflight and timeouts.
- Version checks prior to writing back to the cache.
- Distinguishing source `NOT_FOUND`, transient errors, and business DELETEs.
- Clock sources and clock skew handling.

Never return `CacheDecision.SERVE_FRESH` merely because a timestamp has not expired if the business contract demands immediate visibility of updates.

## 48. Java Pseudocode: Cache-Aside with Fallback

~~~java
public ProductView getProduct(
        String tenantId,
        String productId,
        Long requiredMinVersion) {

    String key = cacheKey(tenantId, productId);
    CachedProduct cached = cache.getSafely(key);

    if (cached != null
            && isFreshForEndpoint(cached)
            && isVersionAllowed(cached, requiredMinVersion)
            && isAuthorizedForCurrentRequest(tenantId, productId)) {
        metrics.cacheHit();
        return toView(cached.product());
    }

    metrics.cacheMiss();
    Product authoritative = source.loadProduct(tenantId, productId);

    if (authoritative == null) {
        negativeCacheIfAllowed(tenantId, productId);
        throw new ProductNotFoundException();
    }

    // Important: never use blind cache.set when concurrent writers exist.
    cacheWriteUsingVersionGuard(key, authoritative);
    return toView(authoritative);
}
~~~

This is **architectural pseudocode**, not production-ready code. In particular, `cacheWriteUsingVersionGuard` must rely on an atomic cache/source primitive or protocol—never read the version, check it in Java, and issue an unconditional `SET`.

If the source times out, catch blocks must enforce a **per-data-type stale-if-error policy**, never assuming every cached value is safe to return.

## 49. Redis Lua Example: Conditional Cache Write Checking Stored Version

A Lua script can atomically compare versions and store an entry **inside Redis** when version metadata lives at the checked key:

~~~lua
-- KEYS[1] = cache hash holding version/payload
-- ARGV[1] = incomingVersion (valid integer string)
-- ARGV[2] = encodedPayload
-- ARGV[3] = ttlSeconds (positive integer)

local current = redis.call("HGET", KEYS[1], "version")
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if incoming == nil or ttl == nil or ttl <= 0 then
  return redis.error_reply("INVALID_ARGUMENT")
end

if current and tonumber(current) > incoming then
  return 0
end

redis.call("HSET", KEYS[1],
  "version", ARGV[1],
  "payload", ARGV[2])
redis.call("EXPIRE", KEYS[1], ttl)
return 1
~~~

Limitations to understand:

- This script **illustrates atomic compare/write within a single instance/slot**, not a complete cache consistency protocol.
- The script allows versions equal to the current version; if two distinct payloads could share a version, add a conflict rule or fingerprint.
- Lua numbers have precision limits for very large integers; production versions need formats/comparisons safely supported.
- If the key expires via TTL or is `DEL`ed, the highest stored version disappears too; an old writer can write a lower version again. Keep a **version floor / authoritative version or key generation protocol** where it is not lost with the entry.
- Invalidation events and the version-issuing source must still be trustworthy.
- Redis replication/failover has its own durability contract; the script does not form a transaction with MongoDB.

**Never read this script and conclude "all stale refill races are solved."** It only guards locally while the metadata exists.

## 50. Redis TTL Configuration Must Account for Timeouts

Suppose `cache.set` fails while `source.read` succeeded:

~~~text
GET product -> Redis miss.
MongoDB read v20 -> success.
Redis SET v20 -> timeout.
~~~

For a pure acceleration cache, the API can usually return **v20** to the user and record a cache fill failure.

Conversely:

~~~text
MongoDB read -> timeout.
Redis contains stale v18.
~~~

Here the decision depends on the **stale-if-error contract**, not simply on whether Redis still holds data.

Cache errors should not trigger business write rollbacks when the cache is only a projection; separate critical paths from optional caching and add observability.

## 51. Preprocessing Cache Entries and Source Versions

A system may cache data as:

~~~json
{
  "value": "...",
  "sourceVersion": 20,
  "loadedAt": "2026-11-14T10:00:00Z",
  "freshUntil": "2026-11-14T10:00:20Z",
  "serveStaleUntil": "2026-11-14T10:01:00Z",
  "schemaVersion": 3
}
~~~

Different fields serve distinct roles:

- **`sourceVersion`:** orders authoritative changes.
- **`loadedAt`:** observability and entry-age policies.
- **`freshUntil`:** threshold for serving fresh.
- **`serveStaleUntil`:** hard cutoff blocking stale data under policy.
- **`schemaVersion`:** prevents new code from mis-deserializing old payloads.

Never use a fresh `loadedAt` to **promote `sourceVersion`** if the content came from an older record; doing so only makes the cache **look newer**, not more accurate.

## 52. Cache Schema Migrations Must Not Resurrect Stale Data

When deploying a new API version, cached payloads may become incompatible.

One approach:

~~~text
product-cache:v3:shop-a:p-101
~~~

v3 code reads only schema v3, avoiding misinterpreting v2 data.

However:

- Schema version differs from **business source version**.
- Bumping the schema namespace raises misses/cold starts.
- Warm-up and rate limiting may be required.
- v2 data still needs TTL/cleanup.
- If source version is 20, schema v3 must never reload business data v18 and treat it as current.

Separating **`schemaVersion`**, **`generation`**, and **`sourceVersion`** prevents many subtle rollout bugs.

## 53. Cache Invalidation After Deployments and Feature Flags

A feature turns on:

~~~text
Feature flag: showDiscountedPrice = true.
~~~

If the cache key lacks feature context while the payload varies by the flag, users can see mixed responses from two versions.

Solutions:

- Include feature/schema generation in the key whenever it genuinely affects output.
- Invalidate alongside feature rollouts.
- Avoid putting every ephemeral flag into keys if cardinality explodes.
- Canaries should monitor cache hits/misses and correctness.
- Rollbacks may require switching namespaces or purging.

**A change in response-generation logic can itself require cache invalidation**, even when the source database did not change.

## 54. Source Cost of Short TTLs

Suppose a hot key is read 10,000 times/minute with a 1-second TTL. If singleflight works well, a simple model yields roughly 60 source loads/minute instead of 10,000. However, with 100 API instances each maintaining an uncoordinated L1:

~~~text
100 instances × ~60 refreshes/minute
  -> could reach ~6,000 loads/minute
~~~

This is an approximation depending on request patterns, cache hierarchy, latency, and TTL placement. It illustrates:

- Short TTLs do not necessarily mean source QPS equals request QPS.
- Coalescing and shared cache topologies dramatically alter load.
- Local caches make uniform freshness harder.
- Cache hit ratio and source protection must be measured at peak.

Never pick a TTL solely to minimize source queries when the business needs tight freshness.

## 55. Observability: Beyond Cache Hit Ratio

| Metric | Meaning |
|---|---|
| **`cache_hit_ratio`** | Share of reads served from cache |
| **`cache_miss_rate`** | Load potentially falling back to source |
| **`cache_evictions`** | Entries dropped by memory policy |
| **`cache_expirations`** | Entries expiring via TTL |
| **`cache_key_age`** | Time since cache fill |
| **`commit_to_visible_lag`** | Actual delay from source commit until readers see the new version |
| **`stale_response_count`** | Count of responses known to serve stale data |
| **`stale_response_age`** | Observed staleness duration |
| **`invalidation_lag`** | Time from source change to cache invalidation |
| **`invalidation_failures`** | DEL/event/consumer errors |
| **`stale_fill_rejected`** | Old cache writes blocked by version guards |
| **`negative_cache_hit`** | Rate of cached `NOT_FOUND` hits |
| **`refresh_inflight/timeout`** | Refresh backlog/hangs |
| **`singleflight_waiters`** | Load concentration on the same key |
| **`source_reads_caused_by_cache`** | Source load due to misses/refreshes |
| **`fallback_to_source_rate`** | Cache unavailable/degraded rate |
| **`L1_L2_version_mismatch`** | Cache tiers failing to converge |

Do not create metric labels per `productId` or `orderId` when cardinality is large. Use sampled, access-controlled audits or traces instead.

A good dashboard shows **latency, cache hit ratio, freshness, source load, and invalidation errors** side by side.

## 56. Measuring Freshness with Watermarks/Versions

When both source and cache carry versions:

~~~text
Source product p-101: version 20.
Cache product p-101: version 18.
~~~

You can detect that the cache lags by two revisions. However:

- A gap of 2 versions **does not equal 2 seconds of staleness**.
- One product updates rarely, another updates continuously.
- Attach source commit timestamps or event processing timestamps when measuring time lag.
- Sampling by querying the source on every request defeats caching benefits.

Measurement approaches:

- Event-driven telemetry from source to cache consumers.
- Sampling a percentage of keys against the source.
- Synthetic write-then-read probes.
- Watermarks in the CDC pipeline.

**Choose measurements reflecting end-user visibility**, not merely when the relay finished reading an event.

## 57. Error Budgets for Freshness

A system has an SLO:

~~~text
99.9% price changes visible within 5 seconds / rolling 30 days.
~~~

This means a small fraction of changes may exceed the threshold under SLO rules—it does not mean sensitive data deletions can be ignored.

Needs:

- Accurate denominators counting events or visibility windows.
- Distinguishing source outages, CDC backlogs, local cache lag, and CDN lag.
- Alerting when the freshness budget burns too fast.
- Actions: pause rollouts, scale consumers, temporarily bypass caches.
- Identifying critical endpoints that tolerate zero staleness even if the overall SLO has remaining budget.

**A freshness SLO is an operational tool; security and business invariants are separate constraints.**

## 58. Runbook When the Cache Returns Stale Data

Investigation steps:

1. **Scope:** identify affected keys, tenants, endpoints, cache tiers, and users.
2. **Compare source vs. cached versions**, recording commit and invalidation timestamps.
3. **Inspect TTL:** absolute vs. sliding, soft/hard, are retries renewing stale entries?
4. **Inspect pipelines:** outbox, broker, consumer, dead-letter queues, lag, and permissions.
5. **Hunt races:** stale refills after DEL, out-of-order events, old schemas, stale JVM L1.
6. **Check source issues:** did source reads hit a lagging replica, or did a restore roll back versions?
7. **Assess impact:** UX only, or did it affect pricing, authorization, or payments?
8. **Mitigate:** temporarily bypass caches, purge the exact namespace, restrict stale-if-error.
9. **Reconcile:** reload from authoritative source, verify versions and deletions.
10. **Long-term fix:** version guards, CDC reliability, TTL/refresh logic, fault tests.

Never reflexively flush all of Redis if the system cannot survive the resulting source stampede; limit blast radius and prepare a warm-up plan.

## 59. Testing Critical Failure Timelines

| Scenario | Potential bug | Expected result |
|---|---|---|
| Source update right after cache fill | TTL holds old copy | Stale within budget or invalidated |
| Reader reads v18, writer commits v19 + DEL, reader SETs v18 | Stale refill | Guard/floor blocks or explicitly bounded |
| UPDATE v20 event arrives before v19 | Cache regresses version | Ignore older event |
| DELETE v21 then UPDATE v20 | Resurrection | Do not recreate old record |
| Source commits but app crashes before DEL | Cache not invalidated | Outbox/recovery/TTL bound |
| Redis down | Read latency/source spike | Bounded fallback, load shedding |
| Hot keys expire TTL together | Stampede | Jitter/singleflight |
| Refresh worker GC pause | Lock owner expired | Version-aware publish |
| Source timeout | Serving stale unchecked | Serve only if stale-if-error policy permits |
| Negative cache persists after CREATE | False 404 | CREATE invalidation / short TTL |
| L1 misses invalidation | Instance returns v18 | L1 TTL/epoch/broadcast |
| Browser/CDN caches response | Redis fresh, client stale | HTTP cache policy/purge |
| User permission revoked | Stale cache ALLOW | Deny per authoritative policy |
| Cache entry v18 evicted | Source load climbs | Provision headroom/fallback |
| Restored from old backup | Metadata fence regresses | Recovery/reconciliation |
| Rolling deploy changes schema | Mis-deserialization/old data | Schema namespace/compatibility |

Fault injection should run in authorized environments and assert both API responses and business invariants, not just count Redis errors.

## 60. Complete Design Example for a Product Catalog

Hypothetical requirements:

~~~text
Product details:
  p99 < 100 ms.

Price freshness:
  visibility lag p99 <= 5s per defined SLO.

Inventory:
  UI may be eventual.
  Reserve stock must check the authoritative source.

Permission:
  Never serve data if current permission is revoked.
~~~

Design:

~~~mermaid
flowchart TD
    U["Product API"] --> L1{"L1 short TTL"}
    L1 -->|"Miss/stale"| L2{"Redis L2"}
    L2 -->|"Miss/stale"| DB["MongoDB authoritative"]
    DB --> O["Outbox/CDC versioned events"]
    O --> I["Invalidation consumers"]
    I --> L2
    I --> L1
    U --> R["Reservation API: conditional source write"]
    R --> DB
~~~

Rules:

1. Very short L1 TTL, or skip L1 for tightly fresh data.
2. Redis L2 stores **price, version, `loadedAt`, and freshness metadata**.
3. Price updates commit in MongoDB alongside an event carrying the source version.
4. Consumers invalidate/bump generations and block older updates.
5. Miss/read fills apply version-aware policies to block stale refills.
6. API uses read-your-writes tokens when a user just edited a price.
7. Stock reservation never decides from cached values.
8. Negative caches have short TTLs and CREATE invalidation.
9. Synthetic probes measure **commit-to-visible**, not just cache hits.
10. Rollback switch can disable L1/Redis read paths under rate limiting on inconsistency.

This design still requires benchmarks and fault tests; a diagram does not prove a guarantee.

## 61. Process for Choosing Policies for a New Cache

~~~mermaid
flowchart TD
    A["Select data and endpoint"] --> B{"Can wrong/stale violate an invariant?"}
    B -->|"Yes"| C["Source validation / strong guard"]
    B -->|"No"| D["Define staleness SLO"]
    C --> E["Choose cache pattern and key scope"]
    D --> E
    E --> F["Choose absolute/soft/hard TTL"]
    F --> G["Choose invalidation/events/versioning"]
    G --> H["Prevent stale refill, stampede, ordering"]
    H --> I["L1/L2/CDN/region propagation"]
    I --> J["Metrics, fault tests, fallback"]
    J --> K["Review TTL against real workload"]
~~~

Execution:

1. Classify data: immutable, slowly changing, frequently changing, critical, sensitive.
2. Identify the source of truth and access permissions.
3. Establish the consistency/freshness contract.
4. Pick cache-aside, read-through, write-through, or another pattern.
5. Pick TTL, soft/hard boundaries, and stale-if-error policies separately.
6. Define keys with tenant/permission/schema scope.
7. Build post-commit invalidation via direct calls or outbox/CDC.
8. Handle stale refills and out-of-order events.
9. Protect against stampedes, negative caching pitfalls, and memory pressure.
10. Audit L1/L2/CDN/browser tiers.
11. Measure hit ratio, p99 latency, freshness lag, load, and cost.
12. Run fault tests, write runbooks, and review periodically.

## 62. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| "A 5-minute TTL means data is at most 5 minutes old everywhere" | SWR, sliding TTL, stale fills, multiple layers exist | Guarantee applies across entire read path |
| "Low cache age means fresh data" | Source may change right after fill | Measure source version/visibility |
| "A cache hit means accurate data" | Entry can be stale or unauthorized | Freshness and authz guards |
| "A cache miss means data doesn't exist" | Cache may have evicted or expired | Read authoritative source |
| "Sliding TTL always saves cost" | Hot keys keep stale data forever | Add max-age and invalidation |
| "DEL cache after DB commit eliminates all races" | Old reader may SET after DEL | Version-aware fill / version floor |
| "Double delete guarantees zero staleness" | GC pauses/retries can outlast delay | Only a partial mitigation |
| "A Redis Lua script ensures strong consistency across the DB" | Not transactional with source | Know atomicity boundaries |
| "Putting version in payload is enough" | Without atomic checks, floor can vanish | Atomic compare and durable generation |
| "Versioned keys are always fresh" | Reader may fetch a stale `currentVersion` | Trustworthy version pointer authority |
| "SWR is always good for UX" | May serve forbidden stale data | Per-endpoint policy |
| "During source outage, serve stale indefinitely" | Violates hard freshness/security | Bounded stale-if-error |
| "Negative caching just cuts 404s" | Can hide newly CREATED objects | Short TTL + invalidation |
| "Expired TTL means Redis freed every byte" | Active/lazy expiry differs from physical reclaim | Monitor memory separately |
| "Redis eviction means TTL expired" | Memory pressure drops keys early | Distinguish eviction from expiration |
| "L1 updates automatically when L2 is DELed" | Separate JVM caches still hold old copies | Broadcast / TTL / epoch |
| "Clearing Redis updates the browser" | CDNs/HTTP caches also hold responses | Check all tiers |
| "Caching access permissions for 10 minutes is safe" | Revocations require immediate effect per policy | Authz at trusted authority |
| "Display prices can be stale, so checkout prices can too" | Two steps have different business semantics | Authoritative quote/decision |
| "Atomic INCR in cache handles duplicate events" | Duplicate events increment twice | Idempotency / ledger |
| "Brokers always deliver events in version order" | Cross-partition/retries reorder events | Version guards |
| "MongoDB/DynamoDB TTL works like Redis key expiry" | Async cleanup and scope differ | Distinguish source lifecycle from cache |
| "No stale errors means invalidation works" | Freshness may simply be unmeasured | Synthetic probes and reconciliation |
| "Higher hit ratio is always better" | Can retain stale data longer | Balance latency, load, freshness |
| "Flushing the whole cache fixes every issue" | Can trigger source stampede | Targeted purge + warm-up |

## 63. Practice Exercises

### Exercise 1 — Age vs. Staleness

A cache fills at 10:00:00 with a 300s TTL; the source changes at 10:00:01; a user reads at 10:00:05. Compute cache age, how long the data has been stale, and remaining TTL. Why is looking only at cache age insufficient?

### Exercise 2 — Absolute vs. Sliding TTL

A hot key is read every 20 seconds with a 60-second sliding TTL. Without invalidation, how long can the entry stay alive? Propose a separate absolute max-age.

### Exercise 3 — Soft/Hard TTL

Design an entry with `freshUntil=30s` and `serveStaleUntil=90s`. Describe behavior at t=20, 50, and 100 seconds, including refresh, stale-if-error, and source timeouts.

### Exercise 4 — Redis CLI

Write Redis commands to `SET` with a 45-second TTL, `GET`, `TTL`/`PTTL`, `EXPIRE`, and `DEL` for key `product:shop-a:p-101`. Explain how Redis expiration differs from eviction.

### Exercise 5 — Dangerous Sliding TTL

An app uses `GETEX` to continuously extend cached permissions. A user's access is revoked, yet cached `ALLOW` survives for a long time. Describe a safer permission design.

### Exercise 6 — Cache-Aside

Diagram hit/miss read paths and source update paths. List failures possible if cache set/invalidation fails.

### Exercise 7 — Stale Refill Race

Construct a timeline where Reader R reads v18, Writer W commits v19 + DEL, and R SETs v18. Why is post-commit DEL insufficient? Propose version guards or versioned keys.

### Exercise 8 — Lost Version Floor

The cache recorded rev20, yet DEL erased both payload and version metadata. An old reader SETs rev19. Explain the issue and how to retain generations/floors outside the volatile entry.

### Exercise 9 — Double Delete

A team runs DEL right after commit, waits 500 ms, and DELs again. Construct a 3-second GC pause timeline that still leaves stale data and evaluate the heuristic's limits.

### Exercise 10 — Outbox Invalidation

MongoDB commits a new price, then the app crashes before Redis DEL. Design transactional outbox/CDC and a retry consumer, specifying where `operationId`/revision belong.

### Exercise 11 — Out-of-Order Events

A consumer receives `ProductUpdated` v20 before v19. Write the condition blocking v19 from overwriting v20. With `DELETE v21`, how do you stop v20 from resurrecting the record?

### Exercise 12 — Cache Stampede

10,000 requests miss a single hot key simultaneously. Design singleflight, bounded waits, distributed coordination where needed, TTL jitter, and source load shedding.

### Exercise 13 — TTL Jitter

Base TTL is 300s with a random multiplier from 0.8 to 1.0. Compute the resulting TTL range. Why can a random multiplier up to 1.2 violate a freshness budget?

### Exercise 14 — Negative Caching

Key `p-999` is cached as `NOT_FOUND` for 60 seconds; 5 seconds later the product is CREATED. Design invalidation and TTLs to curb false 404s.

### Exercise 15 — Inventory

Cache displays 5 items left while the source is out of stock. Why must `ReserveStock` use a conditional write instead of decrementing the cache?

### Exercise 16 — Pricing

Display prices tolerate 15s staleness; checkout prices must match an authoritative quote. Design the read flow and contract when prices just changed.

### Exercise 17 — Permission Caching

A user has permissions revoked while API instances still hold cached `ALLOW`. Design an authorization policy and handle CDN/browser caches so content stops leaking.

### Exercise 18 — L1/L2

Redis L2 was invalidated while JVM L1 still holds v18. Propose invalidation mechanisms, TTLs, and per-tier measurements.

### Exercise 19 — Query Cache Dependencies

Query list `category=shoes sort=price` has 20 cached pages. A product changes both price and category. Design tag invalidation or namespace generations and identify affected keys.

### Exercise 20 — Multi-Region

Source in Region A commits rev20 while WAN to Region B drops for 10 minutes. B keeps serving cached rev19. Describe which guarantees cannot be promised if availability is retained and how to degrade safely.

### Exercise 21 — Read-Your-Writes

A user updates a product to rev20 and immediately runs GET while the cache holds rev19. Design a `requiredMinVersion` or bypass-cache flow returning at least rev20.

### Exercise 22 — Source TTL vs. Cache TTL

Compare a DynamoDB item with TTL `expiresAt`, a Redis entry with `EX 60`, and a MongoDB TTL index. Why can't physical deletion timing guarantee "unreadable after exactly 60 seconds"?

### Exercise 23 — Java Pseudocode

Implement cache-aside carrying cached `sourceVersion`, `freshUntil`, `serveStaleUntil`, and conditional fills. Show where auth, version checks, and stale-if-error apply.

### Exercise 24 — Redis Lua

Evaluate the version-compare/HSET/EXPIRE script in this lesson. Which races does it prevent, and which can it not prevent if the key was deleted and the source lives in MongoDB?

### Exercise 25 — Capacity and Hit Ratio

A system gets 100,000 GETs/minute at a 90% hit rate. Calculate source reads/minute in the ideal model. If Redis fails and all requests miss, how should rate limiting, bulkheads, and fallbacks work?

### Exercise 26 — Freshness SLO

Product sets an SLO: "99.9% of price updates visible under 5 seconds." Define `t_commit`/`t_visible`, denominators, dashboards, synthetic probes, and budget-burn alerts.

### Exercise 27 — Debugging Stale Data

A user sees price v18 after the source committed v20. Write a runbook checking Redis TTLs, local caches, browser/CDNs, CDC lag, source read consistency, stale refills, and event ordering.

### Exercise 28 — Policy Rollout

A team wants to raise TTL from 60s to 600s to boost hit ratio. Propose canary testing, freshness/latency/source-load measurements, and rollback criteria before approving.

### Exercise 29 — Cache Schema Migration

An app migrates cached payload schema v2 to v3 without changing business `sourceVersion`. Design cache keys/versioning, warm-up, and stampede protection during deployment.

### Exercise 30 — Complete Design

A system has a MongoDB source, Redis L2, JVM L1, CDN, and mobile offline clients; data includes product catalog, prices, inventory, and permissions. Build:

1. A freshness and TTL classification table per data type.
2. Absolute/soft/hard TTL, stale-while-revalidate, and stale-if-error policies.
3. Cache key scoping by tenant, currency, permission, and schema.
4. CDC/outbox, `operationId`, event versions, and delete semantics.
5. Protections against stale refills after DEL and out-of-order updates.
6. Stampede prevention, jitter, and negative caching.
7. L1/L2/CDN invalidation and offline client handling.
8. Authoritative price, inventory, and authorization decisions.
9. Commit-to-visible, hit ratio, and source-protection metrics.
10. Fault injection, runbooks, canaries, and rollbacks.

Do not just say **"set a 60-second TTL and delete the cache on updates."** Prove staleness bounds per endpoint, define when stale copies may be served, and protect operations where stale data breaks business logic.

---

**Conclusion:** Designing NoSQL caching is not merely picking a **TTL** to boost hit ratios. TTL defines part of an entry's lifecycle; the **staleness budget** defines how long old data may be shown; and **invalidation** keeps the cache aligned with source mutations. All three must sit inside the **business contract**, especially for prices, inventory, DELETEs, and permissions. Cache-aside, read-through, write-through, and write-behind have distinct failure modes; the **source commit → invalidate** order matters yet is insufficient because **stale refills** can occur after DEL. Versioned keys, high-watermarks, atomic guards, CDC/outbox, and idempotent consumers help tame races; SWR, jitter, singleflight, and negative caching balance latency against source load. A dependable design accounts for **every cache tier, staleness bounds, fallback capability, security, freshness metrics, and fault tests**, choosing TTLs from measured behavior instead of one blanket number across all data.
