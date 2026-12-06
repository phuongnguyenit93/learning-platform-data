# Impact of Reading from a Lagging Replica

> **Module:** DATA_CACHING · **Chapter:** Data Consistency

Caches are commonly placed in front of a database to reduce latency and source read volume. Yet the "read source" is not necessarily the latest primary database: an application may read from an asynchronously replicated **read replica**, an event-updated search index, or a queue-processed projection. When the read source lags behind where writes happen, **the cache can store a stale answer the moment it populates**. Worse, that stale entry receives a brand-new TTL, hiding the primary's committed state even longer than the original replication lag.

In the **DATA_CACHING** module, we want to use cache keys, TTL, eviction, invalidation, and distributed caching to cut latency/origin load while preserving **correctness, freshness, and capacity**. This lesson explains how replica lag impacts cache-aside, negative caching, pagination, access control, and read-your-writes; it then covers primary/replica read routing, replication progress checks, versions/generations, and operating with Redis, Caffeine, and Spring Cache.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why a primary can commit while a replica still returns an older version or "not found."
2. Draw a timeline showing **replication lag + cache miss + cache fill**, including TTL "refreshing staleness."
3. Distinguish **eventual consistency**, **bounded staleness**, **read-your-writes**, **monotonic reads**, and **strongly consistent reads**.
4. Choose among reading primary, conditionally reading replicas, waiting for replica catch-up, or bypassing caching on sensitive paths.
5. Apply versions/commit positions to decide whether a cache hit or replica load satisfies a request.
6. Prevent false negative-caching, stale fills after invalidation, concurrent-request stampedes, and staleness across Redis/Caffeine tiers.
7. Design metrics, tests with intentionally delayed replicas, and SLO criteria to prove the system behaves correctly.

## 2. What Is a Lagging Replica?

Suppose a data system uses one **primary** handling writes and one or more **read replicas** serving read queries. Under asynchronous replication, the primary can acknowledge a committed transaction before replicas apply all changes:

~~~mermaid
flowchart LR
    W["Writer / Command API"] --> P["Primary database"]
    P -->|"Log/WAL or change stream"| R1["Read replica 1"]
    P -->|"Log/WAL or change stream"| R2["Read replica 2"]
    Q["Query API"] --> C["Redis / Caffeine cache"]
    C -->|"Cache miss"| R1
~~~

**Replication lag** is how far behind a replica trails the primary's committed state. It can be measured in elapsed time, log position distance, or delay of a specific transaction, though those metrics are not strictly synonymous.

### 2.1. Timeline of a Write Operation

~~~text
10:00:00.000  Primary: product 735 is at version 41, price=1,200,000
10:00:00.100  Writer commits version 42, price=1,100,000 on primary
10:00:00.110  Write API returns success per contract
10:00:00.200  Replica is still at version 41
10:00:01.500  Replica applies version 42
~~~

Between 10:00:00.100 and just before 10:00:01.500, a request reading the replica **may** receive version 41, even though the primary already committed version 42. This is not necessarily a database bug; it can be expected behavior under asynchronous replication.

### 2.2. Which Source Is "Latest"?

| Component | What it holds at 10:00:00.200 | What it can guarantee |
| --- | --- | --- |
| Primary | Committed version 42 | Committed state under chosen isolation/read semantics |
| Replica 1 | Possibly still version 41 | State replayed up to a certain progress point |
| Replica 2 | Possibly already version 42 | Depends on replica 2's own lag |
| Redis | Whichever version was cached most recently | Does not automatically know primary changed |
| Per-instance Caffeine | Local value, may differ from Redis | Does not sync automatically across instances |

Do not assume all replicas are at the same progress. A load balancer may route consecutive requests to a fast replica and then a slow replica: the user sees the new price, then **sees the old price again** if the read path lacks monotonic-read guarantees.

### 2.3. Replica Lag Does Not Happen Only in Databases

Search indexes, materialized views, and event-built read models are also read sources that can lag:

- A PostgreSQL replica has not replayed a transaction yet.
- A search index has not received the newly created product event yet.
- A CQRS read projection has not applied the latest order message yet.
- A downstream service keeps a local cache or polls periodically, continuing to return stale versions.

Every path loading caches from an **eventually consistent** source must ask: "At what progress point is this answer valid, and is that progress sufficient for the current request?"

## 3. Especially Dangerous Consequence: Cache Miss Repopulates Stale Data

Suppose the app uses cache-aside with a 10-minute TTL and evicts the key on update:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant P as Primary DB
    participant C as Redis cache
    participant R as Read replica
    participant Q as Query API
    W->>P: UPDATE product version=42
    P-->>W: COMMIT succeeded
    W->>C: DEL product:735
    Q->>C: GET product:735
    C-->>Q: Cache miss
    Q->>R: SELECT product 735
    R-->>Q: Version 41 (replica has not caught up)
    Q->>C: SET version=41 EX 600
    Q-->>Q: Returns version 41
    Note over C,R: Replica catches up to version 42 afterward
~~~

At this point both primary and replica hold version 42, yet Redis keeps **version 41 with a brand-new TTL**. Without another invalidation, requests can see the old price until the entry expires or is evicted.

### 3.1. Why Is This Worse Than Replication Lag Alone?

Suppose the replica lags by **1.4 seconds**, while the cache TTL is **600 seconds**. A cache miss during the lag window can store the old version long enough to stretch observed staleness to **nearly 10 minutes**, not just 1.4 seconds. TTL bounds *cache entry age from load time*, **not how far behind the primary the entry is**.

~~~text
t0       Primary commits v42
t0+0.1s  Cache miss -> replica returns v41 -> cache SET v41 TTL 600s
t0+1.4s  Replica replays v42
t0+600s  Cache entry v41 finally expires if not deleted earlier
~~~

**Conclusion:** "Low replica lag" does not automatically imply "low cache staleness." Combine replica lag monitoring with controlling **how the app uses replica results to populate caches**.

### 3.2. Is Setting a Short TTL Enough?

Shorter TTLs reduce how long **one** stale-filled entry lasts, yet do not guarantee every subsequent load is fresh. If the replica stays behind or misses keep reading stale snapshots, stale entries get recreated with new TTLs.

If the business SLO says "a user who just updated must see new data on the next request," a TTL-only solution, however short, fails to prove *read-your-writes*.

## 4. Types of Divergence Caused by Reading a Slow Replica

| Scenario | On primary | Lagging replica may return | Cache-aside consequence |
| --- | --- | --- | --- |
| **Update** | Price changed to B | Value A | Cache stores A with a fresh TTL |
| **Create** | New ID exists | No row found | Writes a false `NOT_FOUND` sentinel |
| **Delete** | Record deleted | Old record still exists | Cache "resurrects" deleted object |
| **Relationship change** | ID moved from category 42 → 43 | Still in category 42 | Cached pages/queries for both categories have wrong membership |
| **Publish status change** | Record switched to PRIVATE | Still PUBLIC | May expose data no longer permitted publicly |
| **Permission revocation** | User lost access | Replica still reports allowed | Access decisions can fail critically |
| **Ranking/sort change** | New ranking score | Old ordering | Paginated pages have duplicate/missing items |
| **Multi-table write** | Transaction committed all on primary | Replica has not replayed transaction | Queries see pre-commit state; cache stores old projection |

For log-based replication with proper transaction replay, a replica typically does not expose **half a committed transaction** under a consistent snapshot; the issue is that it can be at a **pre-transaction state**. Never assume all replication tools, read models, or downstream projections share identical transactional guarantees.

## 5. Choose the Consistency Model Before Choosing the Cache

**Consistency** defines the required relationship between write timing and read outcomes. Specify it per API:

| Guarantee level | Practical meaning | Impact on replicas / caches |
| --- | --- | --- |
| **Eventual consistency** | If updates stop and convergence runs normally, readers eventually see the new state | May read stale replicas/caches for an unspecified interval |
| **Bounded staleness** | Returned data is no staler than a clearly defined bound | Must verify age/version/progress, not infer solely from TTL |
| **Read-your-writes** | Once a client writes successfully, its subsequent reads never revert before that write | Requires minimum requested version, primary routing, or waiting for replica |
| **Monotonic reads** | Once a client reads a newer version, subsequent reads never see an older version | Maintain session watermarks; do not arbitrarily hit slower replicas |
| **Strong / read-after-write per contract** | Requests starting after write completion see the change or newer within defined scope | Typically needs authoritative source reads/checks; async cache alone is insufficient |

### 5.1. Same System, Different Requirements

- Public course descriptions can tolerate several seconds of eventual consistency.
- Search pages can tolerate index lag and short TTLs.
- Course authors typically expect **read-your-writes**.
- Access permission updates / account locks generally require strong-enough decision consistency; never use stale caches/replicas to grant unauthorized access.
- Checkout, payments, and inventory limits need source/invariant checks at write time.

Do not declare every endpoint "strongly consistent" or "eventual" without stating **which observations are guaranteed**, **which failure modes are accounted for**, and which source/cache paths are used.

### 5.2. "Read-After-Write" Differs from "Fast Cache Hit"

If the cache holds v41 while the client just committed v42, a GET cache hit returns v41 **without ever touching a replica**. Thus routing **only cache misses** to the primary is insufficient for read-your-writes: **cache hits must also be checked against minimum required versions**, or the request must bypass that cache.

## 6. Strategy 1: Read from Primary for Flows Needing Fresh Data

The clearest solution is choosing the primary (or a read endpoint with equivalent guarantees) for reads that must see new state:

~~~text
POST /courses -> primary COMMIT -> response includes state/version
GET /courses/{id} right after POST -> reads primary / proven-fresh cache
Public catalog GET -> can use cache + replica
~~~

**Pros:** avoids replica lag for critical flows; simpler than tracking replication progress on every read.

**Cost:** increases primary reads; can impact latency, CPU, connection pools, and scalability. Measure actual load; do not route all GETs to primary unnecessarily.

### 6.1. Post-Write Sticky Reads

One option records that a client/session recently wrote and routes its GETs to the primary for a bounded window:

~~~text
Session just wrote -> route reads to primary for a short window
After window -> try replica if caught up or eventual is acceptable
~~~

This is a **heuristic** if based purely on time: replicas can lag longer than the window, especially during replication stalls or failovers. To guarantee read-your-writes, attach a **minVersion/commit token** and switch to replicas only after verifying they meet the requirement.

### 6.2. Do Not Confuse `@Transactional(readOnly = true)` with Replica Routing

In Spring, `@Transactional(readOnly = true)` expresses read intent and may pass optimization hints to the transaction layer. It **does not automatically route queries to a read replica**. Routing requires separate setup (`DataSource` routing, proxy/driver read-write split, or separate repositories). Conversely, auto-routing every read-only transaction to a replica can break read-your-writes if consistency tokens are ignored.

## 7. Strategy 2: Only Read Replicas Caught Up to a Required Milestone

In systems exposing log positions / commit tokens, each request can carry the minimum progress it must see.

For instance, a write confirms on primary and the system issues a **commit watermark** after transaction commit:

~~~text
write response:
    productId: 735
    sourceVersion: 42
    minCommitPosition: P42
~~~

Read path:

~~~text
if cacheEntry is present and proves version/progress >= required:
    serve cacheEntry
else:
    if replicaReplayPosition >= requiredCommitPosition:
        read from replica using a snapshot at/after that position
    else:
        wait bounded time for catch-up OR route primary
~~~

### 7.1. LSN/GTID and Watermarks Are Not Arbitrary Numbers

- In PostgreSQL, WAL locations/LSNs reflect WAL write/flush/replay progress. A **replica replay position reaching the commit position tied to the write** can be a strong signal under verified configuration and snapshot conditions. Capture the token strictly after commit, not before the transaction.
- In some MySQL setups, GTID sets / executed progress serve the corresponding role; never compare GTIDs as plain integers or mix terminology with PostgreSQL.
- After failover, timelines/topologies and token formats can shift; define verification or fallback rules instead of comparing raw numbers across different log streams.
- "Replica lags by 1 second" **does not prove** a specific write has replayed, especially under low traffic or clock skew.

**Key point:** replica progress and the transaction snapshot must be properly bound together. Querying a replay metric and then opening a read transaction via another proxy without binding can send the query to a slower replica. With multiple replicas, inspect **the exact replica serving the read** or route to a path guaranteeing min-position.

### 7.2. How Long to Wait for a Replica?

When a replica hasn't reached the watermark, choose one of three branches by budget:

1. **Bounded wait:** pause briefly for the replica to catch up, then read.
2. **Primary fallback:** once wait budget expires, read primary if resources and request deadline allow.
3. **Explicit failure:** if primary isn't permitted or is unavailable, return an appropriate error rather than silently returning wrong data.

Never wait indefinitely: requests tie up connections/threads and turn replication lag into API stalls. Enforce timeouts, backpressure, circuit breakers, and fallback-rate metrics.

## 8. Strategy 3: Check Cache Entry Versions

An envelope stored with the value:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T10:00:02Z",
  "value": {
    "name": "Mechanical Keyboard",
    "price": 1100000
  }
}
~~~

If the client requires `minSourceVersion=42`, an entry with `sourceVersion=41` must be **skipped** even if its TTL hasn't expired. Version 42 can be served if scope, schema, and permissions match, and the version covers the requested data slice.

### 8.1. Distinguish Per-Record Versions from Commit Positions

`product.version=42` is the version of **one product**. It does not prove a list query spanning many products or a promotions table reflects all other mutations. For multi-table queries, track **source snapshot/commit positions** or projection generations rather than assuming one object's version validates the entire query.

For "ID not found" results, **there is no record holding `product.version`**. Confirming the absence of a newly created object requires an authoritative source or a snapshot/namespace-wide watermark. A sentinel may store `checkedAt`, yet that timestamp does not prove a replica caught up to a write.

### 8.2. Limits of Version Checks on Cache Hits

If the client carries **no** minVersion and the system doesn't query the source, seeing `sourceVersion=41` does not tell you whether it is stale: the primary could still be at 41 or already at 42. Versions inside values verify freshness **when paired with a trusted reference milestone**, not as magic detecting every unseen update.

Checking current source versions on every GET erodes cache benefits. Verify by group/generation, via sampling, or specifically on requests requiring read-after-write, depending on the SLO.

## 9. How Post-Commit Invalidation Interacts with Replica Lag

Typical cache-aside write path:

~~~text
Primary COMMIT v42
       |
       +--> Evict Redis key
       |
       +--> Request cache MISS -> reads replica v41 -> SET v41
~~~

This is a **stale refill** caused by a slow read source, even though post-commit invalidation ran properly. Fallback TTLs limit only the newly populated entry's lifetime without eliminating the issue.

### 9.1. Coordinating Invalidation with Source Freshness

Options:

- **After mutation, load from primary:** requests within the freshness window use primary; public requests may use replicas if business accepts it.
- **Version/generation fences:** mutations bump an authoritative epoch/keyspace; old loaders writing old-generation keys aren't read by the new generation.
- **Block publishing if source fails minVersion:** when a cache miss requires a specific version, never write a v41 result into a cache slot expecting v42.
- **Re-invalidate after replica catch-up:** only a mitigation if tracked; does not solve all races, lost events, or new keys by itself.
- **Do not cache sensitive reads:** especially permissions or operations needing immediate consistency.

### 9.2. Version Fences Must Guard the Right Moment

~~~text
R1 starts loading v41 from replica.
W  COMMITs v42 and bumps generation g20.
R2 uses g20, loads v42, caches v42.
R1 finishes late and writes v41 into key g19.
~~~

If all new readers fetch generation g20 from an authoritative source, R1 writing g19 does not poison g20. Yet if R1 **writes v41 into key g20** unchecked, generations fail to protect. Conditional puts using `sourceVersion`/epoch must execute **atomically** (CAS, Lua scripts by design) so "read version then SET" doesn't split into two racing commands.

More importantly: CAS only blocks **v41 from overwriting an existing v42**. If cache key g20 is empty, v41 can still slip in unless the loader checks **minVersion/generation of the read source**. Thus preventing stale refills requires both **sufficiently fresh read sources** and/or rules refusing to publish old copies.

## 10. Negative Caching: "Not Found" from a Replica Can Be Wrong

Scenario where a user creates a course:

~~~text
t0: Primary COMMITs course 9999.
t1: Replica has not replayed create yet, returns 0 rows.
t2: Cache-aside writes NOT_FOUND sentinel with 60s TTL.
t3: Replica catches up 1s later.
t4: Requests keep hitting NOT_FOUND -> 404 until sentinel expires.
~~~

A 1-second lag turned into **60 seconds of false 404s**. If the system requires creators to see the course immediately, this is a serious bug even though both Redis and the replica behaved "as configured."

### 10.1. Negative Caching Rules with Replicas

1. **Never turn timeouts or source errors into NOT_FOUND.** Failure to read does not mean non-existence.
2. **Never treat 0 rows on an async replica as absolute proof** for requests needing to see recent creates.
3. For read-your-writes, read primary or wait until the replica meets the commit watermark before trusting absence.
4. Under eventual consistency, keep negative TTLs short and invalidate on create/restore; disclose temporary 404 risk.
5. Negative keys must include tenant/proper scope; never cache hidden `403`s as shared "truly does not exist" 404s.
6. A loader that got NOT_FOUND from a replica before create can write the sentinel **after** create/evict. Control the race or skip negative caching on strongly consistent read paths.

### 10.2. Positive Staleness vs. Negative Staleness

Positive caches retain old versions on updates; negative caches can **hide newly created data**. Both need TTLs/invalidation, yet negative entries usually need shorter lifetimes and stricter source verification when objects can be created at any time.

## 11. How Are Queries, Pages, and Collections Affected?

Caching one object by ID is relatively easy to version. Caching queries/pages is harder because mutations cause items to **enter** or **leave** filter criteria.

Example after creation:

~~~text
Primary: category 42 has IDs [101, 102, 103, 9999] (9999 just created)
Replica: category 42 still has IDs [101, 102, 103]
Cache page: GET category=42&page=0 -> replica returns 3 IDs -> cached TTL 5m
~~~

For 5 minutes, the page can miss ID 9999 even though the replica caught up one second later. Similarly, updating a `sortKey` shifts items across pages: deleting only the object cache is insufficient.

### 11.1. Membership, Counts, Sorting, and Filtering

| Cache unit | What replica lag breaks | Approaches to consider |
| --- | --- | --- |
| Object ID | Stale fields, deleted or missing objects | Primary/read tokens/versions or appropriate TTL |
| Query result | Missing/extra IDs as filters run on old snapshot | Generations, revalidation, or eventual per SLO |
| Page/cursor | Shifted pages, stale order, mismatched counts | Keys with full filter/sort/page/version; group invalidation |
| Collection / top-N | Stale rankings and membership | Rebuild from fresh-enough source; group generations |
| Negative cache | Replica returns 0 rows for new ID | Do not negative-cache without fresh-enough proof |

A dependency event must know **before and after values** (e.g., moving category 42 → 43) to invalidate both groups. If invalidation bumps the generation yet new loaders still query an un-caught-up replica, **the new group can still be populated with old data**. Generation and fresh-enough sources are two independent requirements.

## 12. Multi-Tier Caches: Caffeine L1 and Redis L2

~~~text
Request
   |
   v
Per-JVM Caffeine L1
   |
   v
Shared Redis L2
   |
   v
Read replica (with lag) / Primary
~~~

A response can be stale due to **three compounding causes**:

1. Redis holds a value loaded from a slow replica.
2. Caffeine L1 retains that stale Redis value longer due to local TTL/invalidation lag.
3. When L1 and L2 expire, the loader queries a replica that still hasn't reached the required consistency.

Do not reset "source age" when copying a value from L2 into L1. If an L2 entry was loaded 5 minutes ago and L1 caches it with a fresh 5-minute TTL, total data age can exceed expectations unless `loadedAt`/sourceVersion and deadline logic are preserved.

### 12.1. When an Instance Misses Invalidation

Redis deletes the key yet Caffeine on API 3 still holds v41. API 3 does not automatically know Redis evicted. Options:

- Broadcast invalidation with proper replay/resync.
- Set short L1 TTLs per freshness SLO.
- Read/check shared generations when required.
- Omit L1 for decisions needing immediate permission updates.

Plain Pub/Sub does not guarantee offline instances recover missed messages. Strict staleness bounds require state verification on reconnect or reading an authoritative store.

## 13. Implementing in Spring Boot: Expressing Consistency Requirements

Spring Cache makes cache-aside quick via `@Cacheable`, yet **does not automatically ensure data from read replicas is fresh enough**.

### 13.1. Error-Prone Example

~~~java
@Cacheable(
    cacheNames = "productPublicV3",
    key = "#tenantId + ':' + #productId"
)
public ProductView getPublic(long tenantId, long productId) {
    // Under this config the repository routes to a read replica:
    return replicaRepository.findByTenantAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);
}
~~~

If a miss happens right after an update, this method can load an old version into the cache. `@CacheEvict` on the write path may have succeeded and this bug still occurs. `@Cacheable` also does not check a client-passed minVersion unless the app **explicitly** designs suitable keys, conditions, and loaders.

### 13.2. Separating Read Policy from Read Source

A more controllable architecture uses **application-defined** interfaces:

~~~java
public record ReadRequirement(
    long minSourceVersion,
    boolean requireReadYourWrites
) {}

public interface ProductSourceReader {
    ProductView readPrimary(long tenantId, long productId);

    // Returns only when replica is verified to meet the requirement
    // (including NOT_FOUND cases).
    ProductView readReplicaIfCaughtUp(
        long tenantId, long productId, ReadRequirement requirement);
}
~~~

These methods are **illustrative abstractions**, not built-in Spring APIs. Implementations must route datasources properly, verify watermarks/sources, and distinguish confirmed `NOT_FOUND` from timeout errors.

### 13.3. Cache-Aside Flow Accepting a Consistency Token

~~~text
readProduct(tenant, id, requirement):
    authorize(tenant, id, requester)
    key = cacheKey(tenant, id, contractVersion)
    cached = cache.get(key)

    if cached exists
       and cacheScopeCompatible(cached)
       and cached.sourceVersion >= requirement.minSourceVersion
       and invalidationPolicyAllows(cached):
        return cached.value

    if requirement.requireReadYourWrites:
        result = readPrimaryOrVerifiedReplica(tenant, id, requirement)
    else:
        result = readReplicaWithDefinedEventualPolicy(tenant, id)

    if result is TIMEOUT:
        return SOURCE_UNAVAILABLE             # do not cache NOT_FOUND

    if result is CONFIRMED_NOT_FOUND:
        cacheNegativeOnlyIfPolicyAllows(result, requirement)
        return NOT_FOUND

    if result.sourceVersion < requirement.minSourceVersion:
        return CONSISTENCY_NOT_SATISFIED     # or fallback primary

    putIfNotSuperseded(key, result)           # atomic version/epoch check
    return result.value
~~~

In real systems, `readPrimaryOrVerifiedReplica` needs clear deadlines and fallbacks; "not found" may lack a record version, requiring verification of commit progress/source before trusting. `putIfNotSuperseded` stops backward writes **when cache already holds a newer copy**, yet does not stop loading stale data into an empty key unless the read source itself is verified fresh enough.

### 13.4. Practical Spring Notes

- `@Transactional(readOnly = true)` does not select a replica without explicit routing.
- Proxy-based `@Cacheable` may skip interception on **self-invocation** within the same bean.
- Keys must include tenant, locale, price/permission tier when values vary across them.
- Source version is not DTO schema version; serializer/contract changes need separate cache namespaces.
- Never catch timeout exceptions and return `Optional.empty()`, turning errors into 404s.
- Redis/Caffeine cache managers govern physical TTL; TTL does not replace version validation.
- With long snapshot transactions, inspect isolation and snapshot creation time: an earlier-started transaction can still see stale state even when querying after a new commit.

## 14. Measuring Replication Lag and Freshness Properly

### 14.1. Never Rely on a Single "Lag" Number

| Logical metric | Question | Limitation |
| --- | --- | --- |
| Replay / commit position gap | How many log bytes behind primary is the replica? | Byte distance does not convert directly to seconds; does not prove a query read the right snapshot |
| Time-based replay delay | How late is the replica applying updates? | Hard to interpret during low traffic, clock skew, or when reporting only last-replayed timestamp |
| Read-your-writes success | Do GETs after POST see the new version per requirement? | Must correlate with operation tokens/traces |
| Cache `sourceVersion` lag | How far behind verified source version are served values? | Requires an authoritative version source to compare against |
| Cache fresh/stale hits | How many requests were served from stale cache? | Overall hit rate does not distinguish valid vs. stale |
| Replica-fallback-to-primary | How many reads diverted to primary due to lagging replicas? | Adds extra load on primary |
| Negative-cache false 404 | ID exists on primary yet cache returns NOT_FOUND | Requires safe testing/auditing against source |
| Commit-to-visible latency | From commit until GET observes new version | Directly measures user-facing SLO across cache/replicas |

In PostgreSQL, WAL progress and replay timestamps help, yet `pg_last_xact_replay_timestamp()` reports the timestamp of the most recently replayed transaction; subtracting it from current time **does not prove** the replica is lagging by that amount in quiet periods. With sparse writes, an old timestamp reflects inactivity, not backlog. Evaluate replay positions, primary progress, workload, heartbeats, and real probes together per your database tooling.

### 14.2. Why P95 Replication Lag Is Not Enough

A system with 400 ms P95 lag can still suffer 20-second spikes at P99.9, while a 60s negative TTL or 10m object TTL amplifies that staleness. Measure **commit visibility lag at the API** plus served-entry age, not replication lag alone.

### 14.3. Minimum Dashboard

~~~text
Replica:
  replay position / progress
  apply lag, long-tail, replication errors
  per-replica health, failover events

Cache:
  hit/miss per cache name, L1/L2
  sourceVersion, age of served values (sampled safely)
  negative hits, stale refill attempts, version-fence rejects
  expired/evicted keys, memory, refresh failures

Read routing:
  replica reads / primary fallbacks
  bounded-wait latency, consistency requirement failures

Business:
  read-your-writes violations, false 404 after create
  revoked-access exposure checks
  API p95/p99, error rate, source QPS
~~~

Metric labels must not contain tokens, full cache keys, user IDs, or operation IDs due to high cardinality and data-leak risk. Use access-restricted traces/logs to debug individual requests and compare version/commit tokens.

## 15. Impact on Origin Load and Cache Stampede

Routing to primary when replicas lag increases write-source load. **Hypothetical** example:

- API handles 200 GETs/second.
- Cache hit ratio = 80% → ~40 misses/second.
- During a replica lag spike, 60% of misses require a minVersion the replica hasn't reached yet.

Estimated primary fallbacks:

~~~text
40 miss/s × 60% = 24 primary reads/s
~~~

This estimates possible extra reads under these assumptions, not a performance guarantee. If a Redis outage forces all 200 GETs/second to bypass cache, primary load spikes much higher. Plan capacity, concurrency limits, and deadlines. Never turn replica lag into **infinite retries**.

### 15.1. When the Same Key Is Invalidated

Many requests may concurrently miss `product:735` right after commit. If all check a lagging replica and fall back to primary simultaneously, the DB suffers a *thundering herd*. Mitigations:

1. Per-key single-flight inside each instance to share load results.
2. Cross-instance coordination where needed; locks/leases with timeouts and fencing, never unbounded locks.
3. Concurrency/load limits and jittered retry backoff.
4. Cache values with versions so requests sharing a minVersion can reuse a fresh-enough copy.
5. Controlled prewarming from primary after commit for ultra-hot keys if cost-effective.

TTL jitter spreads simultaneous expirations across many keys, yet does not stop concurrent misses on **one** hot key. Refresh-ahead/SWR should be used only if contracts allow stale data; never apply it to revoked permissions.

## 16. Security and Correctness Must Not Depend on Stale Replicas

### 16.1. Permission Revocation

Suppose primary just committed `AccessRevoked(user=991, course=735)`. A replica still holds `ALLOWED` for a few seconds. If the API uses the replica to build a 5-minute TTL positive authorization cache, a miss right after commit can re-grant revoked access in the cache. **This is not merely "acceptable staleness"**—it is a security vulnerability.

For access requiring immediate revocation, never let potentially stale replicas/caches make the final decision. Use an authoritative check/version mechanism at the required consistency level, or define bounded revocation windows and verify compliance.

### 16.2. Do Not Confuse Masked 403s with 404s

An API may intentionally return 404 instead of 403 to hide resource existence. If it caches a 404 sentinel keyed only by ID, an authorized user can wrongly receive 404 because an unauthorized user created the negative entry. Keys must isolate tenant/authorization scope, and **never cache permission-denied 404s as global NOT_FOUND**.

### 16.3. Never Mix Data Across Tenants or Schemas

Replica lag is not the only cause of skew. Missing tenant in `product:735`, changed DTO `price` types, or local caches missing events all cause bad results. Include all business dimensions in cache keys, separate schema version from `sourceVersion`, and never skip permission checks on cache hits.

## 17. Testing Failure Modes with Deliberate Timelines

| Test case | Setup | Outcome to observe |
| --- | --- | --- |
| Update + replica lag | Primary commits v42, replica holds v41 | Reads requiring v42 never get cache/replica v41 |
| Cache miss after evict | Evict right after commit while replica lags | Does not publish v41 as valid for RYW paths |
| Stale cache hit | Redis holds v41, client requires v42 | Bypasses/refetches or validates; never returns v41 |
| Create + negative cache | Primary created ID, replica returns 0 rows | Never writes false 404 for read-after-write clients |
| Delete + replica lag | Primary deletes ID, replica still sees it | Does not "resurrect" object on strong paths |
| Category move | Product moves 42 → 43 | Old and new queries/pages reflect semantics properly |
| Replica switch via load balancing | Replica A at v42, B still at v41 | Client monotonic reads preserved if promised |
| Bounded wait expires | Replica misses watermark deadline | Falls back to primary or controlled error, never hangs indefinitely |
| Primary fallback overloaded | Many misses forced to primary | Bulkhead/backpressure and metrics reflect load |
| Late v41 refresh | Loader got v41, writer commits v42 then another reader writes v42 | Does not regress cached v42 |
| Empty cache key g20 | Loader holds new generation yet stale replica | Does not use g20 to "legitimize" v41 |
| L1 retains entry long | Redis invalidated, Caffeine holds v41 | Does not violate committed freshness SLO |
| Transaction rollback | Writer attempts update then rolls back | Never treated as committed write demanding new minVersion |
| Primary/replica failover | Roles or timelines shift mid-read | Tokens/progress never miscompared; follows fallback policy |
| Source timeout | Replica unresponsive, Redis miss | Never turns error into NOT_FOUND |
| Concurrent misses on one key | 500 GETs await cache refill | Loaders bounded, DB avoids uncontrolled stampede |
| Quiet source | Old replay timestamp yet zero backlog | Does not falsely report huge lag |
| DTO schema change | New reader, old v2 bytes in Redis | Never misparses cache contract |

### 17.1. A Controlled Test

~~~text
T0: Primary/replica = product 735 version 41; cache holds v41.
T1: Intentionally pause replication on replica in test environment.
T2: UPDATE primary -> commit version 42.
T3: Invalidate cache key.
T4: GET with minSourceVersion=42.
    Assert: never returns v41 even if Redis misses or replica returns v41.
T5: Resume replication, wait for replica to replay commit v42.
T6: GET with minSourceVersion=42.
    Assert: returns v42; cached entry written has version >= 42.
T7: Repeat calls, including switching replicas/instances.
    Assert: user never observes version < 42.
~~~

Never pause replication in production to test. Use integration environments, controlled fault injection, or explicit delay harnesses. When testing WAL/GTID and transaction guarantees, use matching real DB configurations rather than mocking repository methods.

## 18. Case Exercise

An online learning platform runs 8 Spring Boot instances, Redis L2, Caffeine L1, and PostgreSQL primary + 2 read replicas. Cached data:

- `course-public:v3:tenant:id:locale`: public metadata, 10m TTL.
- `course-page:v2:tenant:category:sort:page`: catalog pages, 2m TTL.
- `course-not-found:v1:tenant:id`: missing course sentinel, 60s TTL.
- `user-enrollments:v3:tenant:user`: courses a learner may access, 5m TTL.

After an instructor creates course 9999 on primary, the API returns success; replica 1 lags by 8s, replica 2 lags by 200ms. A GET right after POST misses cache, routes to replica 1, and sees "not found." Simultaneously, an admin revokes student 991's access to a course; some instances still hold old Caffeine entries.

**Questions:**

1. Why can GET course 9999 return 404 even though POST succeeded?
2. With a 60-second `NOT_FOUND` cache TTL, how can an 8-second lagging replica prolong the error?
3. For the course creator, would you pick primary routing, session stickiness, or commit watermarks? What conditions ensure read-your-writes?
4. In what ways can L1/L2 keep data stale longer than replica lag?
5. For catalog list pages, why is `sourceVersion` of **one** course insufficient to validate the whole page?
6. Should revoking student 991's access be decided using lagging replica/cached results?
7. When replicas haven't caught up, how do you cap primary fallbacks to avoid bottlenecks?
8. Propose at least six metrics/test cases verifying freshness and performance.

### 18.1. Suggested Solutions

**1.** Primary committed before replica 1 replayed; the cache miss read the slow replica and observed non-existence in an old snapshot.

**2.** The sentinel keeps returning 404 until its TTL expires, even after replica 1 catches up at 8 seconds. Negative caching amplifies lag into the entry's TTL duration.

**3.** The simple path routes the creator's requests to primary until replica catch-up verification exists. Time-based stickiness is a heuristic; to guarantee RYW, use commit tokens/versions and query replicas only once replay reaches the watermark, else fall back to primary or error per contract.

**4.** Redis can load stale values with a fresh TTL; local Caffeine holds values longer and can miss invalidations; copying L2 → L1 while resetting "freshness" timestamps hides true source age.

**5.** Pages depend on membership, sorting, and multiple records. Inspect source snapshot/commit progress or appropriate group generations instead of relying on one course's version.

**6.** Never rely on stale replicas/caches for final access decisions if immediate revocation is required; verify access via an authoritative point or consistent mechanism at the right level.

**7.** Bounded waits, concurrency caps, backpressure, per-key single-flight, bounded routing, and tracking primary fallback rates. Never retry endlessly.

**8.** Measure commit-to-visible, read-your-writes violations, false negative cache hits, `sourceVersion` lag, per-replica replay progress, primary fallback rate, per-tier hits/misses, stale response age, DB QPS, p95/p99; test failovers, slow replicas, creates/deletes, stale refills, revoked permissions, and multi-instance behavior.

## 19. Cache Design Checklist When Reading from Replicas

~~~text
Which endpoints allow eventual consistency? Which mandate RYW/strong?
What does write ACK mean and what token/version is issued post-commit?
Are cache hits checked against minVersion when client wrote recently?
Which queries truly read primary vs. which replica?
How is replica catch-up verified via token/commit position?
Is the read snapshot bound to the verified progress?
If replica falls short, how do bounded wait / primary fallback / failure behave?
Are timeouts, concurrency caps, and backpressure set for fallbacks?
Do cache keys include tenant/locale/filter/sort/contract version?
Do envelopes hold sourceVersion, loadedAt, and deadline logic?
Are single-object versions misused to validate multi-table queries/pages?
Can negative caching from replicas produce false 404s after creates?
Can source timeouts mistakenly turn into NOT_FOUND?
Can old loaders SET stale data after post-commit eviction?
Do generation/version fences block both regressions and empty-key fills?
Do Caffeine L1 and Redis L2 sync invalidation and source age?
Are revoked permissions checked at a fresh-enough trusted point?
Can clock skew, failovers, or replica load balancing break tokens?
Do metrics track replication progress, commit-to-visible, and stale age?
Have long replica lag, read-after-create, deletes, rollbacks, failovers, stampedes been tested?
Is the freshness SLO proven via integration tests and observability?
~~~

**Key takeaway:** When cache-aside reads from a lagging replica, **a cache miss does not guarantee loading fresh data**. Entries can be built from stale snapshots and receive brand-new TTLs; negative caches can prolong false 404s; queries/pages and permissions can break even when post-commit invalidation ran. Controlling these risks requires explicit consistency contracts, picking the right read source per request, verifying minVersion/commit progress when needed, blocking stale refills, and measuring actual user-observed lag. Fast caches help only when **answers remain accurate enough and fresh enough**.
