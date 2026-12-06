# In-Process L1, Shared L2, and Data Source Model

> **Module:** DATA_CACHING · **Chapter:** Multilevel Caching

An application can use a local cache directly inside the JVM for ultra-fast reads while using Redis so multiple instances share loaded data. Only when both tiers lack the value does the application query the database or source service. This architecture is commonly known as **multilevel caching**, where **L1** is the in-process cache, **L2** is the shared cache, and **source** is the authoritative system of record for the data.

Adding L1 can reduce network round trips to Redis and improve p95/p99 latency for hot keys. However, it also introduces **multiple copies that do not stay in sync automatically**: a Caffeine instance can still hold an old version even after Redis has deleted the key and the database has committed a new version. A cache miss at L2 can also load stale data from a read replica. Therefore, this model must be designed as **an intentional read-write and consistency system**, not merely by gluing two cache libraries together.

In the **DATA_CACHING** module, we learn how to reduce latency and source load while controlling **correctness, freshness, and capacity**. This lesson covers the L1 → L2 → source read/write path, cache keys, TTL, eviction, invalidation, cache stampede prevention, multi-instance patterns with Caffeine and Redis, the role of Spring Cache, common pitfalls, measurement, and a hands-on exercise.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the role, sharing scope, and durability of **Caffeine L1**, **Redis L2**, and the **data source**.
2. Draw the **L1 hit**, **L1 miss/L2 hit**, and **L1+L2 miss** flows accurately; identify where reads occur and where writes are returned.
3. Distinguish **physical TTL** from **data age at the source**, and set staleness bounds when data is replicated across tiers.
4. Design post-DB-commit invalidation to Redis and L1 caches, while identifying propagation lag, missed events, and **stale fill**.
5. Prevent cache stampede within a single JVM and across multiple instances without overloading the data source.
6. Understand why Spring `@Cacheable` or `CompositeCacheManager` does not automatically create a complete L1 → L2 pipeline.
7. Quantify hit ratios, source read counts, expected latency, memory, and test critical failure modes.

## 2. Basic Three-Layer Structure

~~~mermaid
flowchart TD
    Client["Client / HTTP request"] --> Router["Load balancer"]
    Router --> A["API instance A"]
    Router --> B["API instance B"]
    A --> L1A["Caffeine L1 of A"]
    B --> L1B["Caffeine L1 of B"]
    L1A -->|"Local miss"| L2["Shared Redis L2"]
    L1B -->|"Local miss"| L2
    L2 -->|"Shared miss"| DB["Authoritative data source"]
    DB -->|"Value / version"| L2
    L2 -->|"Value"| L1A
    L2 -->|"Value"| L1B
~~~

The arrows describe the **logical flow**. An application may choose not to write every result to both tiers (for example, entries that are too large are not admitted into L1), and the write/invalidation path needs to be designed separately.

| Layer | Location | Benefits | Limitations to Remember |
| --- | --- | --- | --- |
| **L1 — In-process** | Heap of each JVM; e.g., Caffeine | Very fast access, no network round trip | Each instance has a different copy; lost on restart; consumes heap/GC |
| **L2 — Shared cache** | Redis over the network, shared across instances | Shares copies; reduces source access on L1 miss; supports unified TTL and key structure | Network latency, Redis resources, connection errors; does not automatically clean L1 caches |
| **Source** | PostgreSQL primary/replica, service, or read model | Retrieves/verifies true data according to contract | Slower and more expensive; may have replica lag or transient errors |

The **data source** is not always the "latest primary database." If L2 misses and the loader reads from a replica, search index, or asynchronously updated projection, the freshness of **the read source itself** must be evaluated against API requirements.

### 2.1. L1 Is Not Default Redis Client-Side Caching

In this lesson's model, L1 is an **application-managed** cache, such as a Caffeine `Cache<K,V>` in the JVM. Redis offers client-side caching/tracking in certain specific modes, but you should not assume it is enabled automatically or equivalent to Caffeine L1. Coupling invalidation between L1 and Redis must be configured or programmed intentionally.

### 2.2. "One Shared Redis" Does Not Mean "One Cache State"

Suppose API A and API B run the same application build:

~~~text
Redis L2 : product 735 = version 42
API A L1 : product 735 = version 42
API B L1 : product 735 = version 41
Database : product 735 = version 42
~~~

If a request hits API B and gets an L1 hit, **no Redis GET command happens**. Even though Redis already holds v42, it cannot fix the v41 response served from B's L1. This is the core problem that must be solved in a multilevel architecture.

## 3. Standard Read Flow: L1 → L2 → Source

Whenever a request needs data, the application should have a **consistent rule** to classify hits/misses and select tiers.

### 3.1. Case 1 — L1 Hit

~~~text
Request -> validate scope/authorization -> Caffeine L1 HIT
        -> check required freshness/version -> return value
~~~

Advantage: no Redis connection or database query needed, usually achieving very low latency. However, an L1 hit is only safe when the value matches the **tenant, locale, contract version, permissions, and freshness limit**. A value still within its local TTL may already be wrong because the source changed; if an endpoint requires strong consistency, there must be an appropriate verification mechanism instead of blindly trusting L1.

### 3.2. Case 2 — L1 Miss, L2 Hit

~~~text
Request -> Caffeine MISS -> Redis HIT -> validate envelope
        -> optionally populate L1 -> return value
~~~

"Warming" L1 from Redis often helps subsequent requests avoid the network. However, metadata such as `loadedAt`, `sourceVersion`, `hardExpiresAt`, or generation must be preserved if the system has freshness limits. An L2 entry that has already lived for 119 seconds must not be treated as **fresh data at age 0** just because it was promoted into L1.

### 3.3. Case 3 — Both L1 and L2 Miss

~~~text
Request -> Caffeine MISS -> Redis MISS
        -> coordinate loader by key
        -> read source matching consistency requirement
        -> write valid value to Redis
        -> depending on policy, populate Caffeine
        -> return value
~~~

This is the **most expensive** path because it may query the database, call another service, or compute a projection. When a hot key misses, multiple instances can enter this same branch and trigger a **cache stampede**.

### 3.4. Sequence Example for First Read

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API A
    participant L1 as Caffeine A
    participant L2 as Redis
    participant DB as Source
    C->>A: GET course 735
    A->>L1: get(key)
    L1-->>A: MISS
    A->>L2: GET key
    L2-->>A: MISS
    A->>DB: Load course 735
    DB-->>A: CourseView v42
    A->>L2: Conditional SET value v42 + TTL
    A->>L1: put value v42 with valid deadline
    A-->>C: 200 CourseView v42
    C->>A: Next GET course 735
    A->>L1: get(key)
    L1-->>A: HIT v42
    A-->>C: 200 from L1
~~~

In practice, you must define the behavior when Redis `SET` fails after the source read succeeds: can the value be returned to the client without caching? Usually, the **valid source result** can be returned and a cache failure metric recorded; policies for sensitive data or transaction-dependent operations must be defined specifically.

## 4. Controlled Read Path Pseudocode

~~~text
readCourse(request, requirement):
    principal = authenticate(request)
    authorize(principal, request)
    key = canonicalKey(
        tenantId, courseId, locale, cacheContractVersion, visibilityScope)

    l1Entry = l1.getIfPresent(key)
    if usable(l1Entry, request, requirement):
        metric("l1_hit")
        return l1Entry.value

    l2Entry = l2.getBestEffort(key)
    if usable(l2Entry, request, requirement):
        metric("l2_hit")
        maybePutL1(key, l2Entry, remainingAllowedLifetime(l2Entry))
        return l2Entry.value

    metric("source_miss")
    result = coordinatedLoad(key, requirement, lambda:
        source.readMeetingRequirement(request, requirement))

    if result is SOURCE_ERROR:
        return errorByPolicy(result)

    if result is CONFIRMED_NOT_FOUND:
        maybeNegativeCacheWithSeparatePolicy(key, requirement)
        return NOT_FOUND

    envelope = wrapWithSourceVersionAndDeadlines(result)
    publishResult = publishIfVersionAndGenerationAllow(key, envelope)
    if publishResult is ACCEPTED:
        maybePutL1(key, envelope, remainingAllowedLifetime(envelope))
    else:
        # Do not put rejected version into L1; if needed, re-read newer version.
        invalidateL1IfOlder(key, envelope.sourceVersion)

    if not satisfiesConsistencyRequirement(result, requirement):
        return CONSISTENCY_NOT_SATISFIED
    return result.value
~~~

This is **design pseudocode**, not a complete implementation to copy straight into production. Functions like `usable`, `coordinatedLoad`, `publishIfVersionAndGenerationAllow`, and `source.readMeetingRequirement` must be implemented with appropriate transaction semantics, atomicity, timeouts, and freshness policies.

**Easy-to-forget detail:** After a loader waits on coordination, it should **re-check the cache** before reading the source; another worker may have already filled the key. Also, a request whose deadline has expired must not keep waiting indefinitely on a Redis lock or Future.

## 5. Cache Key Design and Sharing Scope

A shared key must accurately represent **the exact same response** for requests allowed to share that data.

Example for a public course:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Explanation:

- `course-public`: projection/value type, not synonymous with caching the entire entity.
- `v3`: cache contract/schema version; change when the value structure or semantics become incompatible.
- `tenant=17`: isolates data scope across tenants.
- `locale=vi`: separates localized content.
- `id=735`: course identifier.

A per-user cache may also need `userId` or role/pricing tier if the representation varies along those dimensions. **Never put raw tokens or secrets directly into the key**; use normalized identifiers/scopes or an intentional hash, and still perform authorization checks separately.

### 5.1. Both Tiers Must Understand the Same Contract

If L1 and L2 build keys differently, issues can occur:

- Redis evicts `course-public:v3:t17:vi:735`, while Caffeine stores key `735` and fails to delete properly.
- The L1 key omits locale, causing an English request to receive a Vietnamese response.
- L1 DTO v3 reads L2 bytes v2 and deserializes incorrectly.
- A negative sentinel/`null` is misinterpreted as a cache miss.

It is best to use a single **canonical key function** and define a clear envelope/serializer. In Spring Cache, the `@Cacheable` key and the key used in `@CacheEvict` must match exactly if you expect the right entry to be evicted.

### 5.2. Never Pool Data That Cannot Safely Be Shared

Do not cache "user is allowed to view course 735" under a key containing only `courseId=735` and store it in shared Redis for everyone. Authentication and authorization must be enforced per contract even on an L1 hit. Some security decisions require reading from the authoritative source rather than relying on stale L1/L2.

## 6. L1 and L2 TTLs and Data Age Limits

A common starting rule is **L1 TTL shorter than L2 TTL**, for example:

~~~text
Caffeine L1 expireAfterWrite: 15 seconds
Redis L2 EX:                120 seconds
Data source:                PostgreSQL
~~~

This causes L1 to stop holding the local copy relatively early while Redis can still serve hits on subsequent L1 misses. However, **a shorter TTL does not prove L1 is always fresher than L2**: when L1 loads from Redis, it merely copies whatever value Redis holds at that moment.

### 6.1. The Age-Reset Trap When Promoting L2 to L1

~~~text
t0       Redis loads snapshot v41, TTL 120s
t0+119s  API B L1 misses, fetches v41 from Redis
t0+119s  API B puts into L1 with a fresh 15s TTL
t0+120s  Redis expires
t0+130s  API B can still hit v41 from L1
~~~

If the business requires that a copy must not be served more than **120 seconds after the source load**, the design above exceeds that budget. The proper approach is to store `loadedAt` or `hardExpiresAt` in the envelope and calculate age **across all tiers**:

~~~text
remainingLifetime = max(0, hardExpiresAt - now)
localLifetime = min(configuredL1Ttl, remainingLifetime)
~~~

For Caffeine with a cache-wide fixed TTL, you can check a **logical deadline on every hit** rather than assuming dynamic per-entry `expireAfterWrite`. If using per-entry expiration / the `Expiry` API, implement it carefully and test timing behavior. Either way, a stale L2 entry does not become fresh just because it was copied into L1.

### 6.2. Physical TTL Is Not Invalidation

- Redis `EX` controls when a key expires in L2.
- Caffeine `expireAfterWrite` bounds age since the L1 put.
- `maximumSize` and Redis `maxmemory` can cause early eviction due to RAM limits.
- **Invalidation** is driven by source changes and may need to remove a key well before TTL expires.
- **Soft TTL / SWR / SIE** are policies for conditionally serving stale values; they do not emerge automatically from setting a physical TTL.

When data is highly sensitive, even a 5-second TTL does not guarantee you will not return a wrong result **right after a mutation** if an invalidation window or stale loader still exists.

### 6.3. Should L1 TTL Ever Equal or Exceed L2 TTL?

Special use cases can exist, but expectations must be stated explicitly: when L2 expires or is evicted, is L1 still allowed to serve? Under a policy where "L2 is the shared copy receiving authoritative invalidation," letting L1 outlive L2 without generation checks can make staleness hard to control. **TTL relationships do not replace source version checks and invalidation propagation.**

## 7. Calculating Hit Ratios and Two-Tier Benefits

Let:

- `h1`: probability of an **L1 hit** across all requests.
- `h2`: conditional probability of an **L2 hit given an L1 miss**, not the hit ratio over total requests.
- `R`: read requests per second.

Assuming every miss traverses the tiers sequentially:

~~~text
P(L1 hit)      = h1
P(L2 hit)      = (1 - h1) * h2
P(Source read) = (1 - h1) * (1 - h2)

Source reads/s ≈ R * (1 - h1) * (1 - h2)
Redis GET/s    ≈ R * (1 - h1)
~~~

Suppose `R = 1,000 req/s`, `h1 = 80%`, `h2 = 75%` **of requests that missed L1**:

~~~text
L1 hits/s   = 1,000 * 0.80                   = 800
L2 hits/s   = 1,000 * 0.20 * 0.75             = 150
Source/s    = 1,000 * 0.20 * 0.25             = 50
L2 GET/s    = 1,000 * 0.20                    = 200

Overall cache hit ratio = (800 + 150) / 1,000 = 95%
~~~

Do not add "80% L1 hit + 75% L2 hit" to get 155%; `h2` is a **conditional** ratio. This calculation excludes Redis outages, background refreshes/reads, retries, and batching/pipelining.

### 7.1. Expected Average Latency (Simple Model)

Suppose `tL1 = 0.2 ms`, `tL2 = 2 ms`, `tDB = 30 ms`, ignoring other network/app overhead:

~~~text
E[cache-path latency]
  ≈ h1 * tL1
    + (1-h1) * [h2 * (tL1+tL2) + (1-h2) * (tL1+tL2+tDB)]

  ≈ 0.8 * 0.2
    + 0.2 * [0.75 * 2.2 + 0.25 * 32.2]
  ≈ 2.1 ms
~~~

This is an **assumed expected latency**, not a p95/p99 forecast. In production, distribution tails, serialization, network, TLS, connection pools, GC, and Redis/DB timeouts can push p99 far away from the mean. A good hit ratio also does not guarantee there will be no miss spikes when a hot key expires.

### 7.2. Is Adding L1 Worth It?

If Redis in the same cluster already meets p99 and cost targets, a large L1 may add more heap memory, invalidation paths, and operational overhead than the benefit it delivers. The decision should be **measurement-driven**:

- How many Redis GET/s and how much p95/p99 latency does L1 reduce?
- Does L1 increase stale responses?
- How much do heap/GC and per-instance memory grow?
- As instance count scales up, how does total L1 memory multiply?
- Does contention or duplicate load occur during L1 cold starts or L2 outages?

## 8. Write Path: Commit the Database, Then Handle Cache Copies

In cache-aside, the common write path is **write to the source first**, then invalidate related copies. Do not assume the DB, Redis, and Caffeine participate in a single atomic transaction.

~~~mermaid
sequenceDiagram
    participant W as Command API
    participant DB as Database
    participant E as Outbox publisher / event
    participant Redis as Redis L2
    participant A as Caffeine A
    participant B as Caffeine B
    W->>DB: Transaction UPDATE course and write outbox intent
    DB-->>W: COMMIT succeeds
    E->>DB: Read committed outbox event
    DB-->>E: CourseChanged v43
    E->>Redis: Evict key or bump generation
    E->>A: Invalidate local key
    E->>B: Invalidate local key
    Note over A,B: Fan-out steps may be delayed or fail
~~~

With an outbox, the event intent is written **in the same DB transaction before commit**, while the publisher delivers it to consumers after commit. The evict/bump generation commands and L1 notifications can still arrive late or fail; the diagram does not imply an atomic transaction across DB and cache. Without an outbox, a Redis evict executed after commit still has a failure gap between the two operations.

### 8.1. Evicting Before Commit Can Cause Corruption

~~~text
Writer starts transaction changing v42 -> v43.
Writer evicts Redis/L1 before commit.
Reader cache misses, reads database and still sees v42.
Reader writes v42 into Redis/L1 with a new TTL.
Writer COMMITs v43.
=> Cache still holds v42.
~~~

With cache-aside, invalidation after commit is usually preferable; a rollback is not treated as a successful mutation. Yet **after commit is still not enough** to eliminate all races.

### 8.2. Stale Fill Still Happens After Commit

~~~text
Reader A                         Writer
-------------------------------- --------------------------------
Misses both L1 and L2.
Reads source v42, pauses.
                                 COMMITs source v43.
                                 Evicts Redis.
                                 Broadcasts L1 invalidation.
Reader A resumes and SETs v42 into Redis with a new TTL.
Reader B GETs and sees v42.
~~~

This is **stale fill after invalidation**. Adding L1 means v42 can also be copied into multiple JVMs. Backup TTLs bound entry age per tier, but do not prove immediate fresh reads after commit.

### 8.3. Which Dependencies Must Be Invalidated?

A course changes category 42 → 43 and publish status:

~~~text
course-public:id735              (if DTO includes category/status)
category-page:c42:*              (loses a member)
category-page:c43:*              (gains a member)
category-count:c42 / c43         (totals change)
featured-courses                 (if selection criteria are affected)
search-results:related-filters   (membership/sort changes)
~~~

Evicting only the object cache does not update query/page/collection caches automatically. A query that previously **did not contain** course 735 can also become wrong once it **starts** matching the filter criteria. You need a dependency map and can use group generations instead of scanning/deleting every key.

## 9. Synchronizing Invalidation Across All Caffeine L1s

Redis can delete a shared key, but **has no default mechanism** to clear Caffeine across every JVM. Consider this timeline:

| Step | Redis L2 | API A L1 | API B L1 |
| --- | --- | --- | --- |
| Before mutation | v42 | v42 | v42 |
| DB COMMIT v43 | v42 | v42 | v42 |
| Redis evict | Miss | v42 | v42 |
| API A receives event | Miss | Miss | v42 |
| API B has not received event yet | Miss | Miss | v42 |
| API B receives event/TTL expires | Miss | Miss | Miss |

If API B only reads L1 and is unaware of the pending invalidation, it can serve v42 during the lag window. Therefore, you must decide the business consistency level:

- **Bounded eventual consistency:** accept a lag window; local TTL acts as a safety net, and actual lag must be measured.
- **Read-your-writes:** requests from the client that just wrote must bypass entries below `minSourceVersion` or check a sufficiently fresh version/source route.
- **Access permissions or decisions needing strong consistency:** do not rely on async events or L1 TTL as proof of freshness.

### 9.1. Pub/Sub Can Drop Notifications for Offline Instances

One approach is publishing `CourseChanged(tenant=17,id=735,version=43)` over a pub/sub channel so each JVM evicts L1. However, if an instance is offline, disconnected, or not yet subscribed, best-effort pub/sub **does not guarantee replay** of missed messages.

Complementary measures include:

1. **Short L1 expire-after-write TTL** as a fallback cap for existing entries.
2. **Resync on reconnect:** clear L1 or verify shared generation before resuming service.
3. **Durable event stream/outbox** when more reliable delivery is required; consumers need idempotency, retries, and lag monitoring.
4. **Version/generation on the read path** if you need to know whether an entry belongs to the active generation.
5. **Tracking invalidation lag** from DB commit until instances process the event.

Do not equate "event was published" with "every L1 has evicted."

### 9.2. Transactional Outbox Solves Only Part of the Problem

A more reliable pattern:

~~~text
BEGIN DB TRANSACTION
  UPDATE course ...
  INSERT outbox(eventId, courseId, sourceVersion, affectedGroups)
COMMIT

Outbox worker:
  publish event -> retry if broker fails

Invalidation consumer:
  delete L2 / bump generation / fan-out to L1
  dedupe event if needed -> ACK
~~~

Event intent and mutation commit together, reducing the chance of a DB commit without a trace to emit. Still, there remain **consumer lag**, duplicate events, Redis outages, and offline L1s. An outbox alone does not guarantee every GET after commit sees the new version. That requirement needs read-path verification or a stronger consistency protocol.

## 10. Source Version and Generation: Preventing Regressive Writes Across Tiers

### 10.1. Envelope Tagged with Source Version

Example value returned from Redis/L1:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "courseId": 735,
  "locale": "vi",
  "sourceVersion": 43,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {
    "title": "Cache Design",
    "categoryId": 43,
    "status": "PUBLIC"
  }
}
~~~

`cacheContractVersion` protects the schema/serializer; `sourceVersion` represents the object's version at the source; `loadedAt` and `hardExpiresAt` help control data age across tiers.

### 10.2. Conditional Put / Compare-and-Set

To stop a v42 loader from overwriting a v43 cache entry, you can require:

~~~text
publish(entry):
    if current entry exists and incoming.sourceVersion < current.sourceVersion:
        reject stale publish
    else if entry belongs to current generation and contract/scope matches:
        accept according to duplicate/version policy
~~~

The check and write must be **atomic** in Redis, such as via a Lua script or suitable CAS mechanism. Separate `GET version` followed by `SET` across multiple instances still has a race. Two **different payloads with the same sourceVersion** should be treated as an anomaly or version-contract violation, not casually accepted as valid duplicates.

**Important limitation:** If the cache key is empty after eviction, comparing against the current value will not detect that the primary has already committed v43. A loader reading v42 from a replica can still publish v42. Thus, CAS is insufficient without **minVersion/commit watermarks** or a sufficiently fresh read source.

### 10.3. Cache Group Generation

For categories with multiple pages and filters:

~~~text
category-generation:t17:c42           -> 20
category-page:v4:t17:c42:g20:p0:s20   -> [course IDs...]
~~~

When membership changes, the category's generation increments to 21. New requests must read generation 21 and use keys `...:g21:...`; g20 pages may remain in Redis until TTL but are no longer referenced. Old loaders writing to g20 will not poison the g21 namespace.

However, generation must be read from a **sufficiently fresh authority**. If a JVM caches generation 20 for too long, it can keep using the old key. And if a g21 loader still reads from a lagging read replica, it can populate **g20 content under the g21 key**. Generation and source freshness are two problems that must be solved together.

## 11. Cache-Aside Reading from a Lagging Replica

A source may consist of a PostgreSQL primary and read replicas:

~~~text
Primary COMMITs course version 43.
Redis/L1 receive invalidation.
GET misses both tiers.
Loader reads replica not yet replayed, gets version 42.
Loader SETs Redis version 42 with TTL 120s, then populates L1.
Replica catches up to version 43 after 1.5 seconds.
Cache can still return version 42 until expiry or another invalidation.
~~~

A brief replication lag gets **amplified by the TTL**; Redis and Caffeine both behave according to their storage configuration, yet the response can violate business requirements.

### 11.1. Choosing the Source by Consistency Requirement

| Read Requirement | Source / Strategy | What Must Be Proven |
| --- | --- | --- |
| Public metadata tolerating eventual consistency | Can read replica on miss | Stale budget is declared and monitored |
| Read-your-writes after update | Primary or replica caught up to commit watermark | Cache hits must also meet `minSourceVersion` |
| Client monotonic reads | Cache/replica never returns lower version than observed | Preserve minVersion/session token |
| Revoked permissions needing immediate effect | Read/verify permissions at sufficiently consistent source | Never allow access from stale positive permission cache |
| Payment/inventory decisions | Transactions and invariants at authoritative source | Cache only assists display, never makes final decisions |

Do not confuse a replica's transaction isolation level with replication progress: `REPEATABLE READ` on a replica does not make it magically have the latest primary version. If using PostgreSQL WAL/LSN or MySQL GTID to verify replica catch-up, use the right commit token type, check the exact replica serving the query, and handle failover appropriately.

### 11.2. When the Source Returns NOT_FOUND

Zero rows from a replica that has not replayed a CREATE does not always prove the record does not exist. Negative caching must distinguish:

~~~text
CONFIRMED_NOT_FOUND from reliable source -> may cache short sentinel
Timeout / connection drop / 503           -> SOURCE_UNAVAILABLE, not NOT_FOUND
Replica hasn't replayed CREATE            -> missing state may be transient
403 masked as 404 by policy               -> must not be cached globally as not-found
~~~

A wrong sentinel in L2 can also be copied into L1, causing 404 errors to persist across instances. On CREATE/RESTORE, negative entries must be invalidated or mechanisms used to guarantee read-after-create per SLO.

## 12. Preventing Cache Stampede at Both L1 and L2

When a hot Redis key expires or is evicted, L1 caches can miss nearly simultaneously too:

~~~text
API A: 100 requests -> local cache miss -> 1 local loader
API B: 100 requests -> local cache miss -> 1 local loader
API C: 100 requests -> local cache miss -> 1 local loader

=> Without extra coordination, 3 loaders still miss Redis and query DB together.
~~~

### 12.1. Single-Flight Within One JVM

Caffeine provides atomic per-key APIs such as `Cache.get(key, mappingFunction)` to coalesce loading within a single cache instance:

~~~java
Cache<String, CoursePublicView> l1 = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .build();

CoursePublicView value = l1.get(
    key,
    ignored -> loadFromRedisOrSource(key)
);
~~~

This is a short example of **local single-flight** with a mapping function; authorization and valid freshness checking should be separated in real usage. It does not synchronize API A's Caffeine cache object with API B's. For data with logical deadlines, an L1 entry must also be checked against `hardExpiresAt`/generation on hit rather than relying solely on `get`.

### 12.2. Shared Misses Need Their Own Policy

At L2, you can:

1. Tolerate a few duplicate loaders if the DB has headroom and coordination overhead outweighs the benefit.
2. Use a per-key Redis lease/lock when the source is very expensive.
3. Use shared in-flight coordination in a dedicated service or refresh pipeline if appropriate.
4. Use refresh-ahead/prewarming for **hot keys** to avoid cold misses.
5. Use SWR for data allowed to be stale, with an explicit hard cutoff and without bypassing invalidation.

Example Redis lease:

~~~text
SET load-lock:course:t17:id735 <ownerToken> NX PX 3000
~~~

`NX` acquires the lock only if absent; `PX` sets a 3-second lease (example). An **owner token** is required to release the lock safely using atomic compare-and-delete. If the lease expires while the old loader is still running, the token only protects the unlock step; **version fencing** is still needed so the old loader cannot overwrite a newer version.

### 12.3. Do Not Let Followers Wait Forever

Followers should retry L2 GET with backoff/jitter within their deadline; if the leader fails to finish, a follower can attempt to acquire the expired lease or return a controlled error/fallback. Do not let all followers query the DB at once upon timeout—that brings the stampede back. A **global/bulkhead source-load limit** is also needed because many different keys can miss simultaneously during a Redis outage.

## 13. Does Spring Cache Automatically Provide an L1 → L2 Model?

**Not by default.** Spring Cache is an abstraction over cache names and operations like `get`, `put`, and `evict`. A method such as:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CoursePublicView getCourse(
        long tenantId, String locale, long courseId) {
    return repository.loadPublicView(tenantId, courseId, locale);
}
~~~

interacts with the `Cache` provided by a `CacheManager`. If the manager returns a Caffeine Cache, it primarily interacts with Caffeine; if it returns a Redis Cache, it primarily interacts with Redis. **Simply registering both managers in the application does not mean a Caffeine miss automatically checks Redis before calling the repository.**

### 13.1. CompositeCacheManager Is Not Automatically a Two-Level Cache

`CompositeCacheManager` looks up a cache by name from a list of managers, returning the first manager that provides a matching cache. That differs from a `Cache` that **reads L1 → reads L2 → loads source, backfills, and evicts both**. Mistaking composite lookup for tier chaining can result in Redis never being queried when Caffeine misses.

To build a true pipeline, you need:

- A **decorator/custom Cache** enforcing tiering under an explicit contract; or
- A **multilevel cache service** using Caffeine and Redis APIs directly; or
- A verified library/component that genuinely supports multilevel read/write/invalidation.

### 13.2. Contract for a Custom Two-Level Cache

| Operation | Minimum Semantics to Define |
| --- | --- |
| `get(key)` | Read L1, on miss read L2; on L2 hit populate L1 with freshness check |
| `put(key,value)` | Write L2/L1 with appropriate version and deadline; handle partial failures |
| `evict(key)` | Make entry unusable in L2 and relevant L1 caches |
| `clear()` | Namespace scope and impact across all instances; never flush all of Redis indiscriminately |
| `get(key, Callable)` | Coalesce loaders per key within promised scope; does not inherently provide a distributed lock |
| Null/negative result | Dedicated sentinel/TTL; never confuse source error with not-found |
| Serialize/deserialize | Contract version, schema, multi-version compatibility |
| Timeout/error | Redis outage, source timeout, fallback, backpressure, and clear metrics |

If `@Cacheable(sync = true)` is used, it requests loader synchronization for the same key **if the provider supports it**. Do not assume it automatically provides distributed single-flight across multiple instances. A custom Cache must implement synchronization properly to offer that guarantee.

### 13.3. Spring Proxies, Transactions, and Cache Eviction

In typical proxy configurations, calling `this.getCourse(...)` within the same bean bypasses `@Cacheable` (*self-invocation*). When writing preload or warm-up jobs, verify whether the method goes through the proxy or invoke the service/cache API directly as designed.

`@Transactional` does not enlist Redis/Caffeine operations into the DB transaction. `@CachePut` before commit can leak uncommitted values; `@CacheEvict` before commit can allow readers to reload stale snapshots; post-commit eviction still has a stale-fill race. Use after-commit/outbox mechanisms and version validation as required—do not treat annotations as an end-to-end consistency guarantee.

## 14. Should You Write to L2 First or L1 First?

Suppose a loader just read source v43 and wants to place it in both tiers. Neither one-way order **automatically creates atomicity**:

| Order | Potential Advantage | Failure Mode |
| --- | --- | --- |
| **L2 then L1** | Shares value with other instances first; L1 loads what is already in L2 | L2 succeeds but L1 put fails; request can still return source value |
| **L1 then L2** | Current instance can hit locally sooner | L2 put fails: other instances still miss; if source was stale, errors can spread |
| **L2 only** | Fewer copies needing invalidation | Adds Redis RTT per request |
| **L1 only** | Fast local reads | Other instances reload independently; no data sharing |

What matters is establishing **invariants**:

1. Never publish uncommitted values when the business forbids it.
2. Never overwrite a newer sourceVersion/generation with an older version.
3. Never return entries past their freshness deadline or already invalidated.
4. Partial failures must not turn the cache into the sole source of truth for mutations.
5. Have a way to observe and repair skewed copies across tiers.

The read path may return the **value from the source** even when cache puts fail, provided authorization and consistency have been verified. Never silently turn a source error into a cache miss/NOT_FOUND.

## 15. Negative Caching in a Multilevel Architecture

Negative caching reduces load for keys that genuinely do not exist, but risks multiply if a false sentinel is stored in Redis and replicated to every Caffeine instance:

~~~text
Primary: course 9999 was CREATEd and COMMITted.
Read replica: hasn't replayed yet, returns 0 rows.
Redis L2: caches NOT_FOUND TTL 30s.
Caffeine L1 API A/B: copies sentinel, TTL 15s.
New client: GET course 9999 -> 404 on one or more instances.
~~~

A negative policy should:

- Only record NOT_FOUND when a sufficiently reliable source confirms the object truly does not exist.
- Separate 404 for missing records from 404 intentionally masking `403` due to missing permissions.
- Use a dedicated negative TTL, typically shorter than positive TTL per business requirements.
- Invalidate negative entries after a successful CREATE/RESTORE.
- Never reset source age when copying a sentinel L2 → L1.
- Account for races: a loader reads NOT_FOUND before CREATE but puts the sentinel after invalidation.

If read-your-writes requires the creator to see the item immediately, bypass old negative caches or require a sufficiently new `minVersion/commit token`.

## 16. Tier Failures and How to Respond

| Failure | Remaining State | Handling Strategy |
| --- | --- | --- |
| **Caffeine L1 miss** | Redis may still hit | Read L2; no need to query DB |
| **L1 eviction due to heap full** | Redis may still hit | Measure memory/GC and admission; avoid duplicate source reloads |
| **Redis timeout with valid L1 hit** | L1 holds value | Can continue serving per policy; freshness/invalidation must hold |
| **Redis outage, L1 miss** | Must choose source or error | Limit concurrency/bulkhead; prevent all traffic from hitting DB |
| **DB timeout, sufficiently fresh L2 hit** | May not need DB | Serve cache per consistency contract |
| **DB timeout, all caches miss** | No data available | Return proper error; never turn timeout into NOT_FOUND |
| **Delayed invalidation event** | Redis/L1 may be stale | Backup TTL, lag metrics, version/generation checks |
| **Offline instance misses pub/sub** | Stale L1 on reconnect | Clear/resync generation before serving if SLO requires |
| **Read replica lag** | Loads old sourceVersion | MinVersion / primary / verified replica |
| **Redis evicts many keys** | Burst of cold misses | Single-flight, throttling, targeted prewarm |

### 16.1. Fail-Open vs. Fail-Closed Must Be Decided per Data Class

**Fail-open** may mean reading the source when Redis fails to preserve availability—accepting extra load that must be bounded. **Fail-closed** may mean rejecting requests when permissions or freshness cannot be verified—necessary on sensitive paths. Avoid a blanket rule like "if Redis breaks, just serve any stale L1 data" across all endpoints.

### 16.2. Why Can a Cache Outage Crash the DB?

With an 80% L1 hit rate, Redis L2 handles 200 req/s in the Section 7 example. When Redis suffers an outage and L1 entries gradually expire, load can jump from ~50 source reads/s to nearly **1,000 source reads/s** if unbounded—around a 20× increase under those assumptions. You need fallback capacity planning, source-load concurrency limits, timeouts, circuit breakers, and explicit overload policies.

## 17. Warm-Up, Capacity, and L1 Admission Strategy

L1 is fast, but memory is not free. If each Caffeine instance holds 20,000 entries averaging 2 KiB payload, raw data alone is:

~~~text
20,000 * 2 KiB = 40,000 KiB ≈ 39.1 MiB per JVM
8 JVMs -> ≈ 312.5 MiB cumulative raw data
~~~

This excludes object overhead, Caffeine metadata, keys, GC, serialization, and Redis copies. If payloads are too large or rarely accessed, putting everything into L1 can raise GC/eviction and reduce efficiency for hot keys.

### 17.1. L1 Should Only Admit Values Worth Caching Locally

Consider admission criteria:

- Values are read repeatedly within the same instance.
- Size fits the heap budget; avoid caching huge objects in every JVM.
- Keys have clear security scoping and manageable invalidation.
- TTL/freshness budget is long enough for local caching to be worthwhile.
- L1 has a `maximumSize` policy and eviction metrics.

Caffeine optimizes admission/eviction for local caches, yet "blindly `put`ting every value" can still bloat the working set and force RAM contention on hot entries.

### 17.2. Redis and Caffeine Warm-Up Differ

When rolling out 8 new instances:

~~~text
Preload Redis L2:       one shared set of hot keys
Warm-up Caffeine L1:    each instance builds its own local set
Data source:            accessed only within budget
~~~

Eight JVMs do not all need to hit the database to load the same 500 keys if Redis already holds a sufficiently fresh copy. Local warm-up can read from L2 into L1; still, 8 instances prewarming simultaneously can spike Redis QPS, so consider batching, jitter, and traffic ramping.

### 17.3. Preload Does Not Replace Invalidation

A preload job running before 09:00 does not ensure fresh data at 09:01 if the source just changed. Preload/refresh and event-driven invalidation must be designed together. If a preload job reads from a slow replica, it can even **regress** values updated by other requests. Version fencing is still required at publish time.

## 18. Metrics for a Multilevel Architecture

Do not just report "cache hit = 95%." You need to know **which tier hit**, **how much source QPS remains**, and **how many responses were stale**.

| Logical Metric | Breakdown / Unit | Purpose |
| --- | --- | --- |
| `cache_l1_requests_total` | hit, miss, error | Measure local Caffeine effectiveness |
| `cache_l2_requests_total` | hit, miss, timeout, error | Measure Redis after L1 miss |
| `source_reads_total` | primary/replica, success/error | Measure remaining source load |
| `cache_source_load_duration_seconds` | p50/p95/p99 | Detect slow miss paths |
| `cache_l1_fill_total` | from_l2, from_source | Where L1 fills come from; detect excessive churn |
| `cache_invalidation_total` | l2, l1, retry, failed | Track whether tiers received mutations |
| `invalidation_lag_seconds` | commit → cache tier processed | Freshness SLO and pub/sub delay |
| `cache_stale_response_total` | tier, age bucket, policy | Are stale responses exceeding limits? |
| `source_version_mismatch_total` | detected/rejected | Are regressions or lagging replica loads occurring? |
| `load_coalesced_total` / `source_load_inflight` | count / concurrency | Cache stampede protection |
| `cache_eviction_total` / memory | L1/L2, reason | Does the working set exceed RAM/heap? |
| `redis_rtt_seconds` | p95/p99/timeout | Is L1 significantly cutting network cost? |
| `api_request_duration_seconds` | p50/p95/p99 by endpoint | Evaluate user experience |

Metric names are illustrative and can be implemented via Micrometer, OpenTelemetry, or your existing stack. Never put full cache keys, user IDs, or tokens into metric labels due to cardinality and exposure risks; use sampled, access-controlled traces/logs to find hot keys.

### 18.1. What a Dashboard Should Answer

1. How many requests hit L1? How many **missed L1 but hit L2**?
2. How much Redis and database QPS is saved compared to having no L1?
3. Do L1 hits increase **sourceVersion lag** or stale age?
4. When a writer commits, how soon do Redis and all serving L1s receive invalidation?
5. Does a Redis outage trigger a **source-load surge**? Are bulkheads and overload errors working?
6. Do heap/GC, Redis memory, and evictions scale cleanly with instance count?

### 18.2. Illustrative SLO

For public course metadata, a team might set **hypothetical thresholds**:

~~~text
L1 conditional hit ratio:        per measured target
Overall hit ratio:              >= 95% on representative workload
API p95:                        <= 150 ms
Commit -> L2 invalidate p99:    <= 1 second under normal conditions
Source read QPS:                <= 100/s at target load
Stale age:                      within approved budget
Cache memory:                   below configured heap/Redis thresholds
~~~

These are examples, not universal standards. If an SLA requires seeing updates **immediately after commit**, a 1-second invalidation target is not enough; verify consistency on the read path rather than claiming strong consistency from a dashboard alone.

## 19. Testing a Multilevel System

Unit tests mocking `get`/`put` are insufficient to validate L1/L2 routing, invalidation, or distributed races. Use integration tests with real Caffeine, Redis, and database instances when proving these guarantees.

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| **L1 hit** | Entry present in Caffeine | No Redis or DB calls |
| **L1 miss, L2 hit** | Clear L1, keep Redis | One Redis GET; correct return; L1 populated per policy |
| **Both miss** | Clear both tiers, source has value | Source loaded once per coordination scope |
| **L2 hit near TTL expiry** | Redis entry age near hard cutoff | L1 does not extend source age past limit |
| **Stale L1 after DB commit** | Redis evicted, another instance's L1 stale | Does not violate freshness SLO or minVersion requirement |
| **L1 misses pub/sub** | Instance offline during mutation | Resync/local TTL protects per contract |
| **Stale fill after invalidation** | Reader loads v42, writer commits v43/evicts, reader puts late | Does not write v42 into active namespace against SLO |
| **Redis GET timeout** | L1 miss, Redis outage | Bounded source load/fallback or error; no DB overload |
| **Redis SET failure** | DB load succeeds, cache put fails | Response/failure follows policy; never report source as missing |
| **DB timeout** | Both tiers miss | Return proper error; do not negative-cache timeout |
| **Replica lag** | Primary v43, replica v42 | Request requiring v43 never receives v42 |
| **Negative cache after create** | NOT_FOUND sentinel in L2/L1 then CREATE commits | Does not keep returning false 404 beyond SLO |
| **Two tenants same ID** | Requests for tenant A/B with same courseId | No cross-tenant cached value leakage |
| **Query membership change** | Course moves 42 → 43 | Pages/counts for both old and new categories refresh |
| **Hot key burst** | 100 concurrent requests miss across instances | Loader/DB query count stays within budget |
| **Cache cold start** | Multiple JVMs start together | No stampede; readiness and memory measured |
| **Eviction pressure** | Working set exceeds L1/L2 budget | Evictions tracked; source remains protected |
| **Spring composite** | Two cache managers with same name | Test proves true L1→L2 path, not first-manager selection |
| **Schema change** | Reader v3, Redis has v2 bytes | No deserialization errors or wrong representations |
| **Revoked permissions** | L1 holds old positive decision | Does not bypass authorization policy |

### 19.1. Controlled Race Test

~~~text
T0: Source course 735 = v42; Redis/L1 both MISS.
T1: API A loads source v42, pauses before L2 SET.
T2: Writer COMMITs v43 and invalidates/bumps generation.
T3: API B loads from sufficiently fresh source, writes v43 to L2/L1.
T4: Release API A, letting A attempt SET v42.
T5: GET via API C requiring minVersion=43.

ASSERT:
  - v42 is not returned to requests requiring v43.
  - Conditional put/generation blocks stale fill.
  - L1 does not copy entries past hardExpiresAt.
  - Source loader count and latency stay within budget.
~~~

Tests should coordinate via barriers/latches or fault injection rather than fixed sleeps. Never disrupt production Redis/databases for testing; use an integration environment with resettable data and controlled event ordering.

## 20. Case Study Exercise

An online learning platform has:

- **8 Spring Boot instances**, each JVM using Caffeine L1.
- **Shared Redis L2 cache**.
- PostgreSQL primary handling updates; read replicas serving cache misses.
- 1,000 GET/s to the course API at peak.
- L1 TTL 20 seconds, Redis TTL 120 seconds.
- L1 hit rate 80%; L2 hit rate 75% **of L1 misses**.
- Course 735 transitions `PUBLIC → PRIVATE`; primary commits v43.
- Redis receives eviction after 200 ms, while API B misses the L1 invalidation notification.
- A loader on API C reads v42 from a replica and puts it into Redis after eviction.

The team is considering lowering L1 TTL from 20s to 5s and using `CompositeCacheManager` to combine Caffeine and Redis.

**Questions:**

1. Draw the L1 hit, L2 hit, and source miss flows. Under normal conditions, how many Redis GET/s and DB read/s are expected?
2. Can API B still return v42 after Redis has evicted it? Why?
3. Why is reducing L1 TTL to 5 seconds insufficient to prevent serving a PRIVATE course as PUBLIC?
4. Does `CompositeCacheManager` automatically do L1 miss → L2 hit → fill L1? State how it should be implemented.
5. If L1 loads from Redis when the Redis entry has 1 second left, how should L1 TTL and source age metadata be handled?
6. How can the loader reading v42 from the replica break correctness after eviction? Choose mechanisms to prevent this per requirements.
7. What other keys/queries/pages might be affected when the course becomes PRIVATE?
8. During a Redis outage, how should the read path fall back without turning 50 DB read/s into thousands of read/s?
9. Choose at least six metrics and five test cases to verify latency, freshness, security, and capacity.

### 20.1. Suggested Solutions

**1.** Redis GET/s ≈ `1,000 × 0.20 = 200`. DB read/s ≈ `1,000 × 0.20 × 0.25 = 50` in the simple model, excluding refreshes/retries/errors. L1 hits ≈ 800/s, L2 hits ≈ 150/s.

**2.** Yes. API B hits Caffeine L1 and never calls Redis; deleting from Redis does not clear local L1. Fan-out invalidation/resync or proper version/generation/authorization checks are required.

**3.** A 5s TTL still leaves a stale window, and a loader can reload v42 from a lagging replica with a fresh TTL. PRIVATE status and access control need sufficiently fresh verification, not just TTL.

**4.** Not by default. Composite managers typically pick a `Cache` by name from a matching manager; a true pipeline requires a custom multilevel Cache/decorator or service managing read-through and eviction across both tiers.

**5.** Do not reset source age: propagate `loadedAt`/`hardExpiresAt` and enforce a logical deadline; effective L1 TTL must not exceed the remaining allowed lifetime.

**6.** After eviction, the Redis key is empty; the loader reads v42 from the replica and SETs the key with a 120s TTL, resurrecting old data. Read the primary or a replica verified against a commit watermark/minVersion, combined with generation/fencing at publish time; CAS against an empty key alone is not enough.

**7.** Beyond the object cache, affected items include category pages, search results, counts, top lists, recommendations, and permission/visibility caches depending on PUBLIC status.

**8.** Valid L1 hits may continue serving per policy; L1 misses need short Redis timeouts, bounded source loads/single-flight/circuit breakers, preference for a sufficiently consistent source, and overload errors instead of unbounded bypass.

**9.** Measure L1 hit/miss, L2 hit/miss, DB QPS, p95/p99, invalidation lag, stale age/sourceVersion, coalesced loads, Redis RTT/errors, L1 eviction/memory, and false authorization/visibility hits. Test missed L1 events, stale fill, replica lag, Redis outage, L2 near TTL expiry, hot-key bursts, and multi-tenant isolation.

## 21. L1–L2–Source Design Checklist

~~~text
Is L1 a per-instance JVM cache or another cache type?
Is L2 a shared Redis cache; what are its topology, timeout, and memory budget?
Which source is authoritative; can read misses hit a lagging replica?
Does the read path actually traverse L1 -> L2 -> source or just pick one CacheManager?
Does the key include tenant, locale, permission scope, filters, and schema version?
Do L1 hits enforce authorization and freshness per contract?
Do L1 miss / L2 hit entries preserve sourceVersion, loadedAt, and hardExpiresAt?
Can L1 TTL exceed the logical deadline of L2/source?
Do simultaneous L1/L2 misses have local coalescing and system-wide loader limits?
Will a Redis outage flood the database with unbounded requests?
Does the cache-aside writer commit the source before invalidating?
Can events be lost on process crash; is outbox/retry used when needed?
Are Redis DELs fanned out to all Caffeine L1 instances?
Do offline/reconnecting L1s resync generations or clear safely?
Can a slow loader SET after a writer commits or evicts?
Do versions/epochs atomically guard PUTs in both Redis and L1?
Can an empty key after eviction be repopulated from a stale replica?
Do queries, pages, counts, and collections have full dependency invalidation?
Can negative entries be created erroneously from timeouts, replica lag, or 403s?
Do Spring @Cacheable/@CacheEvict annotations use the exact canonical key?
Is CompositeCacheManager mistakenly assumed to be a tiered cache?
Do instances warm up without causing a Redis/DB burst?
Are Caffeine heap/GC and Redis memory/eviction within budget?
Does the dashboard separate L1 hits, L2 hits, source misses, and stale responses?
Have outages, concurrency, rollbacks, stale fills, multi-tenancy, and replica lag been tested?
Is the SLO stated explicitly: eventual consistency, read-your-writes, or strong consistency?
~~~

**Key takeaway:** **L1 Caffeine** cuts per-instance network hops; **L2 Redis** shares copies across instances; the **source** determines authoritative correctness per contract. The read path is **L1 → L2 → source**, while invalidation and freshness must span **every tier**. Adding L1 alone does not increase consistency: TTLs, versions/generations, read source selection, event fan-out, and cache stampede handling decide whether the system is genuinely fast **while staying accurate, fresh, and within resource budgets**.
