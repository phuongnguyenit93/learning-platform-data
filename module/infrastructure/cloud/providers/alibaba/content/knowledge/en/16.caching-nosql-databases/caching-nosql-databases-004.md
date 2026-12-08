# Cache-Aside and Handling Cache Penetration, Breakdown, and Avalanche on Alibaba Cloud

> **Chapter:** Caching and NoSQL Databases
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Learning context:** Learn how to build and operate applications on Alibaba Cloud—from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Learners practice designing secure, scalable, observable, and cost-controlled infrastructure.

An online learning platform runs a Spring Boot API on **Alibaba Cloud ECS/ACK**, stores course and enrollment records in **ApsaraDB RDS**, and stores media assets in **Object Storage Service (OSS)**. During registration season, a course overview page receives tens of thousands of views per minute, while its title, instructor, and price rarely change. To cut latency and load on RDS, the team adds **Tair (Redis OSS-compatible)** as a caching tier.

As user volume grows, three failure patterns emerge:

- **Cache penetration:** many requests query **nonexistent IDs**; the cache holds no value and the database is queried repeatedly.
- **Cache breakdown (hot-key stampede):** one **very hot key** expires or is deleted; countless requests simultaneously read the database to rebuild it.
- **Cache avalanche:** **many keys** expire at the same time or the entire cache becomes unavailable; misses hit the database in a massive wave.

All three share the outcome **cache miss → database overload**, yet their **origins, blast radii, and mitigations differ**. A resilient system needs more than Redis/Tair and TTLs; it must manage **consistency, concurrency, limits, fallbacks, observability, and recovery**.

**Scope:** Cache-aside (lazy loading) for read-heavy data in Spring Boot + RDS/Tair apps, including Lua/Java/Redis CLI examples, security, benchmarks, runbooks, and exercises. Never use cache as the sole store for payments, inventory, access control, or transactions requiring strict correctness. All TTLs, QPS, Pod counts, addresses, and bucket names are **hypothetical study values**, not SLAs or official pricing.

## 1. Learning Objectives

After this lesson, learners can:

1. Diagram the **cache-aside GET/SET/DELETE** flow, explaining RDS as the **source of truth** and Tair as rebuildable **derived state**.
2. Design keys with namespace/tenant/schema version, value serialization, TTL, null sentinels, and invalidation policies.
3. Explain via a timeline why **updating the database then deleting cache** is standard practice and why race conditions can still occur.
4. Distinguish penetration, breakdown, and avalanche by **cache hit/miss pattern, key count, traffic shape, and DB symptoms**.
5. Defend against penetration using **input validation, authorization, short-lived negative caching, Bloom filters**, and rate limiting.
6. Defend against breakdown using **per-key singleflight/mutex, double-check, soft/logical TTL, background refresh**, and hotkey mitigation.
7. Defend against avalanche using **TTL jitter, staggered prewarming, retry budgets, rate limits, circuit breakers, bulkheads, HA, and graceful degradation**.
8. Understand TairBloom edition limits; never assume Bloom is available on every Redis OSS-compatible instance.
9. Configure Spring Boot/Redis clients without hardcoded AccessKeys/passwords and enforce bounded timeouts.
10. Measure **cache hit ratio, negative hits, DB miss amplification, hotkey QPS, eviction rate, p95/p99, memory**, and run safe drills.
11. Design concurrency and failure-injection tests for all three failure modes without impacting production.

## 2. Which Data Should and Should Not Be Cached?

### 2.1. Classification by Acceptable Staleness

| Data | Read/Write Frequency | Acceptable Staleness | Initial Recommendation |
|---|---|---|---|
| Public course description | Very high read, rare edits | Tens of seconds to minutes per SLA | Cache-aside TTL + invalidate on publish |
| Course categories, search tags | High read, periodic edits | A few minutes | Cache-aside with versioned keys or prewarm |
| Remaining seat count | High read and frequent updates | Accuracy on **write** is mandatory | RDS transaction/atomic inventory source; cache for display hint only |
| Payment status | High transactional accuracy | Cannot accept wrong state on confirmation | Query transactional source; cache only for non-decisive views |
| Course access permissions | Per-tenant/user, mutable | Security-sensitive | Authoritative auth check before serving content; avoid poorly scoped shared keys |
| Course recommendation index | Very high read, recomputable | Can lag updates | Cache + async rebuild |
| Video/image files | Large binary media | Content-dependent | OSS + CDN; **never** stuff large binaries into Tair by default |
| Database sequences/idempotency records | Transaction-decisive writes | Must not be lost/overwritten | DB/transactional storage; never rely solely on a TTL cache |

**Caching optimizes performance; it does not replace transactions.** Reading `remainingSeats=1` from Redis does not authorize two concurrent requests to sell the last seat; writes require proper constraints/locking/transactions at the source store.

### 2.2. Define SLOs Before Picking TTLs

Example targets for `GET /courses/{id}` in a lab environment:

| Metric | Illustrative Target | How to Measure |
|---|---:|---|
| API p95 | Under 120 ms | APM/metrics endpoint |
| Steady-state cache hit ratio | Over 90% | Hits / (hits + misses), separating negative hits |
| DB queries per valid cache miss | Close to 1 under normal load | Counter on repository/query |
| Max staleness for public course metadata | 60 seconds | Publish/update test |
| DB connection saturation | Below safe threshold | Hikari active/pending + RDS metrics |
| Redis timeout budget | Smaller than portion of latency budget | Redis client metrics |
| Degraded request ratio | Tracked/bounded | 429/503/circuit breaker counters |

These numbers are for practice; payment APIs and marketing pages carry different SLAs. Avoid a misleading "99% cache hit ratio" where the remaining 1% misses trigger tens of thousands of DB queries in a single second.

## 3. Where Does Tair Sit on Alibaba Cloud?

**Tair (Redis OSS-compatible)** is Alibaba Cloud's managed Redis-protocol service, spanning **Redis Open-Source Edition** and **Tair (Enterprise Edition)** options. Depending on needs, you can use:

- **Standard/master-replica:** simple single-shard cache with HA.
- **Cluster:** multiple shards when data/QPS exceeds one shard, in proxy or direct mode.
- **Read/write splitting:** read replicas per edition/architecture for very read-heavy traffic.
- **Tair DRAM-based:** extended data structures such as **TairBloom** on supported versions.
- **Tair Proxy query cache:** proxy-level hotkey result caching per edition, used only when needed and staleness is tolerable.

These are **configuration-dependent options**, not guaranteed features on every instance. Verify **Region, engine version, architecture, proxy mode, memory tier, quotas**, and admin tools before designing.

### 3.1. System Flow Diagram on Alibaba Cloud

```mermaid
flowchart LR
    Client["Browser / Mobile"] --> ALB["ALB / API Gateway"]
    ALB --> API["Spring Boot Pods on ACK\nor ECS"]
    API --> Cache{"Tair / Redis GET\ncache key"}
    Cache -->|"hit"| API
    Cache -->|"miss"| DB[("ApsaraDB RDS\nsource of truth")]
    DB --> API
    API -->|"SETEX / EX (TTL)"| Cache
    API -->|"update & after-commit DEL"| Cache
    API --> OSS["OSS/CDN for media files"]
    Metrics["CloudMonitor / Tair diagnostics\nSLS / APM"] -.-> Cache
    Metrics -.-> DB
```

- Keep **Tair in the same VPC/Region** as the app whenever possible, connecting via VPC endpoint and allowlists; do not default to public Redis endpoints.
- RDS is the **durable source of truth**. Cached data can expire, get evicted, or be lost on failover.
- Tair does not inherently know which RDS row changed; the application, outbox/CDC, or event-driven invalidation must drive updates.
- A badly scoped cache key can leak another tenant's data even inside a private VPC; application authorization remains mandatory.

## 4. Cache-Aside: App Checks Cache First, Loads on Miss

### 4.1. Standard Read Path

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot API
    participant C as Tair/Redis
    participant D as RDS
    U->>A: GET /courses/42
    A->>C: GET course:v2:tenant1:42
    alt Cache hit (valid value)
      C-->>A: JSON metadata
      A-->>U: HTTP 200
    else Cache miss
      C-->>A: nil
      A->>D: SELECT ... WHERE tenant_id=? AND id=?
      D-->>A: Course row
      A->>C: SET key value EX baseTTL+jitter
      A-->>U: HTTP 200
    end
```

Key principles:

1. First perform **authentication/business authorization and input validation**, then look up the tenant-scoped key.
2. Valid cache hit: deserialize with schema validation and return per policy.
3. Cache miss: query the database, populate Tair, and return the response.
4. No row found: **never query the DB on every repeat miss**; use negative caching or Bloom filters where appropriate.
5. Tair failure: never blindly forward unlimited traffic to the DB; enforce timeouts, rate limiters, and circuit breakers/fallbacks.

### 4.2. Standard Write Path: Database First, Cache Invalidation Second

```mermaid
sequenceDiagram
    participant U as Admin
    participant A as Spring Boot
    participant D as RDS
    participant C as Tair
    U->>A: PATCH /courses/42
    A->>D: BEGIN; UPDATE row; COMMIT
    D-->>A: COMMIT success
    A->>C: DEL course:v2:tenant1:42
    C-->>A: invalidated
    A-->>U: Operation complete
    Note over A,C: After DEL, next read repopulates from DB
```

**Order:** update DB first, invalidate only after **commit succeeds**. Deleting cache before updating DB lets concurrent readers miss, read old data, and write back stale values right before COMMIT, leaving stale cache until TTL expires.

**Never update cache first then write DB as independent steps:** if the DB rolls back while cache holds the new value, readers observe state that never existed in the source of truth.

### 4.3. Distinguishing Read-Through, Write-Through, and Write-Behind

| Pattern | Who Reads/Writes DB on Cache Miss/Write? | Risks/Benefits |
|---|---|---|
| **Cache-aside (lazy loading)** | **Application** orchestrates DB GET, cache SET, post-write DEL | Explicit control; standard with Spring Boot + Redis |
| Read-through | Cache/provider fetches DB automatically | Simpler app code if supported; needs custom integration |
| Write-through | Writes go through cache and sync DB per design | Must handle dual-failure modes; higher write latency |
| Write-behind/write-back | Cache accepts write and flushes to DB later | Data loss risk if cache dies before flush; unsafe for financial transactions without strong guarantees |

**Standard Tair/Redis does not natively know how to `SELECT` from RDS on a GET miss.** Calling a two-tier Redis/RDS stack "read-through" just because Redis sits in front is inaccurate.

## 5. Designing Keys, Values, and TTLs Before Load Optimization

### 5.1. Keys Must Encode Data Scope

Template:

```text
<app>:<environment>:<schema-version>:<entity>:<tenant-id>:<entity-id>
```

Examples:

```text
lms:prod:v2:course:t-13:42
lms:prod:v2:course:t-13:404
lms:prod:v2:course:t-28:42
lms:prod:v2:category:t-13:math
```

**Never use bare `course:42`** if course IDs are only unique per tenant or responses vary by user permissions. Personalized content keys must include the **exact identity/permission/locale partition** or avoid shared caching altogether.

Normalize and cap key lengths so attackers cannot inject arbitrarily long parameters into Redis, wasting memory/bandwidth. Never embed access tokens, passwords, emails, PII, or query strings holding secrets in keys; logs/metrics routinely print key names.

### 5.2. Values Should Carry Explicit Metadata

A cached JSON payload for a course:

```json
{
  "schemaVersion": 2,
  "entityId": 42,
  "tenantId": "t-13",
  "title": "Spring Boot Basics",
  "priceDisplay": "199000",
  "rowVersion": 17,
  "cachedAt": "2026-11-29T03:00:00Z"
}
```

- **`rowVersion`** helps detect stale cache entries when version-aware updates are used.
- **`cachedAt`** aids staleness observability and soft-TTL logic, but must not replace Redis TTL for memory reclamation.
- Price in JSON is for display only; **checkout must verify authoritative prices transactionally**, never trusting cache.
- Serialization must enforce version/type validation. Never use Java native deserialization on untrusted Redis payloads.
- Cache only strictly needed fields, minimizing PII and avoiding big keys.

### 5.3. Physical TTL vs. "Logical TTL"

- **Physical TTL:** Redis returns nil once expired; keys may also be evicted **before TTL** via memory policy, failover, or manual deletion.
- **Logical/soft TTL:** values carry `refreshAfter`, letting the app serve stale copies per policy while refreshing asynchronously; **physical TTL must still cap lifetime** so data never lingers forever.
- **Hard expiry:** beyond the hard limit, stale copies must never be served—especially for sensitive or revoked content.
- **Null TTL:** negative cache lifetime for nonexistent IDs should be shorter than positive TTLs so newly created records aren't masked too long.

Initial examples:

| Object | Illustrative Physical TTL | Additional Measures |
|---|---:|---|
| Public course metadata | 5–10 min + jitter | Invalidate on publish/update events |
| Category list | 10–30 min + jitter | Batch prewarm |
| Null (nonexistent ID) | 30–90 s + jitter | Rate limiting and invalidate upon ID creation |
| Hot course page | 2–5 min + singleflight, or soft TTL | Hotkey tracking, async refresh |
| Payment state | Never rely on TTL cache as payment proof | Authoritative DB |
| Access rights | Avoid shared cache without explicit scoping | Auth check + key scoped by subject/policy version |

**Always verify TTL units:** `EX 600` is **seconds**, `PX 600` is **milliseconds**. Mixing units expires keys in 0.6 seconds instead of 10 minutes.

### 5.4. TTL Jitter to Avoid Simultaneous Expiration

Do not assign `600 seconds` to every key warmed at 08:00. Instead:

```text
effectiveTTL = baseTTL + UniformRandom(0, jitterRange)

Example: baseTTL = 600 s
         jitterRange = 180 s
         effectiveTTL ∈ [600, 780] s
```

In code, generate the random offset **per key or per write**—never reuse one fixed offset for an entire batch. If an SLA demands a **hard max staleness of 600 seconds**, subtract or budget jitter within the limit (e.g., base 540 + jitter [0, 60]), or rely on invalidation; never exceed the SLA ceiling and claim compliance.

**Jitter flattens expiration spikes**, but does not protect against a full Tair outage or mass memory eviction.

## 6. Consistency: Race Conditions That Corrupt Cache Even When Order Looks Right

### 6.1. Race Between Read Fill and Write Invalidation

An important timeline:

```text
T1: Reader A GET cache miss
T2: Reader A starts DB SELECT, reads row version=17 (not yet finished)
T3: Writer B UPDATE row version=18; COMMIT
T4: Writer B DEL cache (key already empty)
T5: Reader A SETs cache with version=17; TTL 600 seconds
T6: Reader C GETs cache → version 17 (stale), though DB is at version 18
```

Thus, **DB commit then DEL** lowers risk yet **does not guarantee strong consistency** if a slower concurrent read fill lands afterward. Staleness can last the full physical TTL in the worst case.

### 6.2. Consistency Mitigations by Requirement

| Mitigation | When to Use | Limitations |
|---|---|---|
| Short TTL + post-commit invalidate | Low-churn metadata tolerating brief staleness | Race remains; higher miss rate |
| Outbox/CDC invalidation from DB | Multiple writers/services needing reliable replay | Must handle event delay, duplicates, out-of-order |
| Key includes **version** or epoch | `rowVersion` exists and authoritative source provides current version | Needs version lookup/coordination |
| CAS/version-aware cache update | Version field + atomic compare | Requires Lua/CAS support and clean key design |
| Per-key lock for cache fill | Concurrent hot-key misses | Doesn't stop write/read races unless writers also participate |
| Cache bypass for critical reads | Payments, inventory, newly revoked permissions | Higher DB load, guaranteed accuracy |
| Delayed double-delete | Narrows race windows in some systems | **No strict guarantee** across arbitrary latencies/retries; not an absolute consistency solution |

### 6.3. When Post-Commit DEL Fails

Scenario:

1. `UPDATE RDS` has COMMITted.
2. Tair times out; `DEL` fails or its outcome is unknown.
3. App returns HTTP 200 while cache retains the old version.
4. Until TTL or retry invalidation succeeds, subsequent readers see stale data.

Options:

- For metadata allowing eventual consistency: **bounded retries**, increment metrics, let TTL bound staleness, alert on sustained failures.
- For stricter requirements: **transactional outbox** recording the invalidation inside the DB transaction; an idempotent consumer replays when Tair recovers; still design ordering and staleness bounds.
- For zero-staleness data: **bypass cache** or version-check against authoritative DB.

You cannot roll back a database COMMIT simply because `DEL` failed unless a dedicated saga/compensating workflow exists.

## 7. The Three Classic Failures: Exact Definitions and Signals

| Dimension | **Penetration** | **Breakdown** | **Avalanche** |
|---|---|---|---|
| Affected keys | Many **nonexistent** keys | One/few **hot keys** | **Massive number of keys** |
| Trigger | Random IDs, bots, deleted-resource lookups | Hot key expires/evicts/invalidates | Synchronized TTLs, cache outage, mass eviction |
| Cache pattern | Repeated negative lookups, nulls uncached | Miss spike on one key | Miss spike across many keys |
| DB pattern | Many SELECTs returning zero rows | Many identical SELECTs for same row | Many SELECTs across many rows |
| Primary defense | Validation, negative cache, Bloom, rate limits | Per-key singleflight/lock, soft TTL, prewarm | TTL jitter, isolation/rate limits, HA, load shedding, warm-up |
| Dangerous pitfall | Stale null masks newly created record | Hot key bottlenecks on misconfigured lock | Entire DB/connection pool exhausted |
| Distinguishing metrics | Not-found DB ratio, unique invalid IDs | QPS/key, concurrent loader count | Multi-key misses, evictions, Redis errors |

**Examples:**

- 50,000 callers hit `/courses/99999999` with no DB record: **penetration**.
- 50,000 callers hit `/courses/42` the instant key 42 expires: **breakdown**.
- 100,000 course keys are preloaded with a 10-minute TTL and all expire 10 minutes later: **avalanche**.
- The entire Tair instance becomes unreachable and every request hits the DB: **infrastructure avalanche**, regardless of TTLs.

## 8. Cache Penetration: Stopping Queries for Nonexistent Data

### 8.1. Why Nonexistent Lookups Are Expensive

Naive read path:

```text
GET /courses/99999999
→ Redis GET course:99999999 → nil
→ SELECT * FROM courses WHERE id=99999999 → no row
→ HTTP 404
→ Cache NOT updated
→ Next request repeats the entire cycle
```

At 20,000 QPS for nonexistent IDs, **20,000 DB SELECTs/second** hit RDS even if each SQL query is fast individually. Random unique IDs also amplify cache misses and index scans.

### 8.2. Layer 1 — Input Validation and Authorization

- Restrict ID format and length (valid UUID, positive integer within bounds, allowed character set).
- Enforce tenant scope/ownership via business rules—**never** let cache dictate access control.
- Enforce per-user/IP/API-key/tenant quotas and bot protection at API Gateway/WAF.
- Cap batch lookup ID counts; reject oversized query lists.
- Never turn a 403 unauthorized error into a shared cached `NOT_FOUND` visible to authorized users.
- If IDs are guessable, ensure error bodies/latencies do not inadvertently leak existence of sensitive resources.

Validation **cannot** distinguish syntactically valid IDs that simply have no DB row; negative-lookup defenses are still needed.

### 8.3. Layer 2 — Short-TTL Negative Caching

When the DB returns no row, store a **null sentinel**:

```text
GET course:t-13:99999    → nil
SELECT DB                → no row
SET course:t-13:99999 "__NIL__" EX 45
HTTP 404

Repeat GET within 45 seconds → "__NIL__" → HTTP 404, DB untouched
```

**Never use Java `null` to represent "cached non-existence"** if your cache API also returns `null` for a key miss. Use a distinct sentinel and schema/key version.

When a course is newly created under a previously negative-cached ID, **invalidate the sentinel** or overwrite the key post-commit; otherwise users see 404 for up to 45 seconds. Avoid long negative caches for IDs allocated immediately in user workflows.

**HTTP 401/403/500/network errors do not mean "row does not exist"**; never write negative cache entries on errors. For private data, apply 404 masking per auth policy separately from tenant-wide null caching.

### 8.4. Layer 3 — Bloom Filter When Valid ID Sets Are Large

A Bloom filter answers:

- **Definitively absent:** bit test fails → based on loaded data, the ID is not in the set.
- **Possibly present:** bit test passes → the ID *may* exist; proceed to cache-aside/DB.
- False positives can occur; a Bloom filter **never proves an ID currently exists**.

Placing Bloom in front of the DB:

```mermaid
flowchart TD
    Req["GET course ID"] --> Validate{"Input + auth OK?"}
    Validate -->|"No"| Reject["400/401/403/429"]
    Validate -->|"Yes"| Cache["Redis GET course key"]
    Cache -->|"Hit: JSON / NIL"| Reply["Return data / 404"]
    Cache -->|"Miss"| Bloom{"Bloom definitely absent?"}
    Bloom -->|"Yes"| NotFound["Return 404 per policy\nskip DB query"]
    Bloom -->|"No / possibly present"| DB["Query RDS"]
    DB --> Fill["SET JSON or NIL + TTL"]
    Fill --> Reply
```

**Major risk if Bloom falls out of sync:** theoretically Bloom has zero false negatives for *added items*, yet a newly inserted RDS record **not yet added to Bloom** will test "absent" and trigger false 404s. For creation workflows:

1. Design **DB commit → Bloom add/invalidate** or an ordered outbox event.
2. Until Bloom is guaranteed fully built/synced, **never let "absent" block DB lookups** for new/unsynced keys.
3. Consider time-windowed/generational rebuilds; note standard Bloom filters **cannot delete individual elements**.
4. Bloom service errors must **degrade safely**, never defaulting every lookup to "not found."
5. Measure false positives via DB no-row hits following Bloom "possibly present."

### 8.5. TairBloom Is Not Available on Every Instance

Per Alibaba Cloud 2026 docs, the **Bloom module is supported on Tair (Enterprise Edition) DRAM-based instances**. Never assume a Redis Open-Source Edition or persistent-memory/ESSD instance supports `BF.*` commands. Before adopting:

- Verify edition/Region/engine and **TairBloom command support**.
- Size memory, item counts, and false-positive rates; Scalable Bloom Filters auto-scale and can grow into big keys.
- Where unavailable, rely on negative caching, managed app-side Bloom, or well-engineered alternatives, weighing operational/update costs.
- Never treat Bloom as a firewall, authorization layer, or source of business truth.

## 9. Cache Breakdown: Hot-Key Expiry and Thundering Herd

Suppose course "2027 Admissions" receives 10,000 requests/second, the DB query takes 15 ms, and its Redis key expires. Within the first 15 ms, roughly **150 concurrent requests miss** (simplified, ignoring queueing/concurrency) and hit RDS simultaneously without coordination. With heavier queries or higher p99, the concurrent herd grows larger.

**Breakdown requires concurrency control on the *same key*.** Simply upgrading Redis CPU/instance size does nothing to stop duplicate queries hitting the database.

### 9.1. Per-Key Singleflight: One Loader, Many Waiters

**Singleflight** shares **one active DB load** among concurrent requests for the same key; waiters either receive the shared result or wait within tight bounds.

- Single JVM: use `ConcurrentHashMap<Key, CompletableFuture<...>>` or Caffeine async loaders; guard against memory leaks/poisoned futures.
- Multiple Pods/ECS: local singleflight **does not** coordinate across instances; add a distributed per-key lock or global DB concurrency throttling.
- If lock acquisition fails: bounded retry + jitter re-reading Redis, or serve allowed stale data / 503 when budget expires.
- **Never spin-lock indefinitely and never release all waiters to hit the DB** if the loader is slow.

### 9.2. Proper Redis Mutex Mechanics

Acquiring a per-key lock:

```redis
SET lock:lms:prod:course:t-13:42 <RANDOM_REQUEST_TOKEN> NX PX 3000
```

- `NX`: create lock only if absent.
- `PX 3000`: 3,000 ms lease—never infinite.
- Random token unique per holder; never use `userId` as the lock token.
- Only the holder loads from DB and populates cache; waiters re-read cache after a short jittered delay.
- **Lease must cover worst-case DB query + processing with timeout handling.** If a lease expires while a slow holder still runs, two loaders can overlap; this lock alone does not guarantee exactly-once execution or DB mutation isolation.
- On unlock, **compare token before `DEL`** via Lua; never run a blind `DEL lockKey`.

### 9.3. Soft TTL / Logical Expiration

If a hot course tolerates up to 30 seconds of staleness:

- Store `refreshAfter` (soft timestamp) and `hardExpireAt` inside the cached value.
- While fresh: return immediately.
- Past soft TTL but before hard expiry: return stale per policy while **one background worker** refreshes.
- Past hard expiry: stop serving stale; fall back to mutex, bounded DB load, or controlled rejection.
- Set physical TTL slightly above hard logical TTL for grace—**never "infinite TTL."**
- When an admin **unpublishes/revokes** a course, enforce invalidation/versioning so revoked content is never served stale.

**Stale-while-revalidate is unsafe for account balances, payment status, or newly revoked permissions** where staleness causes business or security errors.

### 9.4. An Ultra-Hot Key Can Still Bottleneck Redis

DB thundering herds and **hotkey CPU/network saturation on Redis** are closely related yet occur at different layers:

- While the key lives: 100,000 GET/s hitting one Redis shard creates skew, slowing neighboring keys on that shard.
- When the key expires: the DB takes a herd without per-key coordination.

Mitigate both using short-lived local L1 caches, read replicas/proxy hotkey caching where supported, micro-sharding for pure-read data, or CDN for cacheable content. Every added cache tier introduces **consistency and invalidation paths** that must be measured before enabling.

## 10. Cache Avalanche: Mass Key Loss or Full Cache Unavailability

### 10.1. Two Primary Origins

**Synchronized-TTL avalanche:** a job preloads 200,000 course keys at 07:00 with a 3,600-second TTL. Around 08:00, all expire together; concurrent misses flood RDS.

**Cache-outage avalanche:** VPC/endpoint failure, Tair unavailability, cluster failover, mass eviction, or client pool timeouts. Every caller treats failures as misses and queries RDS. No amount of TTL jitter prevents a service-wide outage avalanche.

### 10.2. Multi-Layer Defense

| Layer | Mitigation | Effect / Limitation |
|---|---|---|
| TTL strategy | Jitter, staggered prewarming | Prevents synchronized expiry; **does not** protect against total outage |
| Cache capacity | Right-size memory, monitor evictions, fix hot/big keys | Prevents mass eviction/OOM |
| Cache HA | Master-replica/multi-AZ, cluster where needed | Eliminates single points of failure; failover window remains |
| Application | Timeouts, circuit breakers, bulkheads, bounded retries | Prevents unbounded queues and retry storms |
| Database | DB connection pool caps, rate limits, load shedding | Protects DB capacity for high-priority transactions |
| Business fallback | Degrade noncritical endpoints, safe L1 stale copies | Requires clear freshness and security policies |
| Warm-up | Rate-limited batch prewarming after recovery | Avoids slamming RDS the instant cache returns |
| Observability | Hit/miss, Redis errors, DB connections, p99 | Early detection before saturation |

**Never implement a fallback saying "Redis error ⇒ forward all requests directly to DB without limits."** That turns a cache outage into a database outage. Enforce a miss budget (e.g., max 150 DB loader requests/sec per service in lab) and return `429/503` or safe stale responses for excess load.

### 10.3. Circuit Breakers and Bulkheads Are Different Tools

- **Circuit breaker:** when Redis fails repeatedly, trip open to skip repeated timeout waits; in half-open, probe lightly. Once open, never let unthrottled traffic flood the DB.
- **Bulkhead/semaphore:** caps **concurrent cache-miss loaders** or noncritical DB queries, reserving DB connections for critical flows.
- **Rate limiter:** caps incoming requests by user/tenant/key/API, defending against both penetration and avalanches.
- **Timeout:** aborts hung Redis/DB calls; must sit well below the API request SLA.
- **Retry:** few attempts with exponential backoff + jitter and hard deadlines; synchronized retries across thousands of Pods create **retry storms**.
- **Load shedding:** fail fast under overload rather than letting every service thread hang until timeout.

## 11. Combined Strategy Matrix by Data Criticality

| Data Group | Penetration | Breakdown | Avalanche | Consistency |
|---|---|---|---|---|
| Public course metadata | 45 s negative cache + validation | Singleflight; soft TTL ≤30 s if allowed | TTL jitter, prewarm, rate limits | Invalidate after publish |
| Popular categories | Bloom if built/synced reliably; negative cache | Hotkey L1 / background refresh | Staggered batch preloads | Versioned category snapshots |
| User course progress | Auth + scoped key, cautious negative cache | Per-user keys rarely hot; lock if needed | Fail closed/degrade; never leak cross-user | Read authoritative on key updates |
| Enrollment capacity | Validate, rate limit | Cache display hints only | Protect DB from overload, queue | DB transaction decides |
| Payment confirmation | Never cache global 404s | No stale serving | Protect DB, preserve transactions | Authoritative transaction |
| OSS/CDN video metadata | Version/tenant key, sensible negative cache | CDN/Tair hotkey mitigation | Seasonal prewarm | Exact object version & access policy |

**No single TTL or distributed lock fits every data type.** Choose based on access SLOs, staleness bounds, and acceptable cost.

## 12. Selecting Tair Instances and Configurations to Match Workload

### 12.1. Never Assume One Redis Tier Solves Every Load

Tair offers several deployment models trading off cost, availability, and command support:

| Design | When to Choose | Notable Limitations |
|---|---|---|
| Standard/master-replica | Small/medium API cache wanting simple HA | Single shard; memory/throughput ceiling |
| Cluster, proxy mode | Large keyspace, multi-shard, simple client endpoint | Proxy overhead; hotkeys still skew one shard |
| Cluster, direct mode | Cluster-aware client wanting direct routing | Must handle MOVED/ASK, hash slots, failover |
| Read/write splitting | Very read-heavy workloads on supported editions | Replicas can lag; verify consistency needs |
| Tair Enterprise DRAM | High demand, supported TairBloom/advanced types | Cost, edition-specific modules/limits |
| Persistent-memory / ESSD tiers | Different memory/durability/cost trade-offs | Command/eviction/latency differences; verify upfront |

**HA does not mean zero disruption:** a master-replica switchover resets connections, may lose un-replicated writes, or drop keys. Cache-aside must rebuild from RDS, guarded by **rate limiting and throttled warmup** so the DB stays healthy.

### 12.2. Tair Proxy Query Cache for Hotkeys

Tair 09/2026 documentation notes **Proxy query cache** caches hotkey request results at the proxy, enabled via `query_cache_enabled` on compatible architectures/editions (Tair Enterprise memory-optimized or persistent-memory-optimized in proxy/RW-splitting modes). It differs from app-side cache-aside:

- The proxy returns cached Redis replies quickly without hitting data shards.
- Proxy-cached values **can go stale during the cache window**; backend mutations do not immediately invalidate proxy cache.
- Cache windows are short (typically milliseconds up to 60 seconds per parameter) with separate overhead.
- Never assume availability on **every Redis Open-Source Edition** or **direct-cluster** instance.
- For APIs checking live permissions/prices, test freshness before enabling.

**Proxy cache does not prevent DB penetration** when a key is absent from Redis and the app queries the DB directly. It primarily relieves Redis shard hotkey pressure once Redis holds the key.

### 12.3. Eviction Differs from Expiration

- **Expiration:** key carries `EX`/`PX` and expires by wall clock; Redis reclaims on access or background cycles.
- **Eviction:** under memory exhaustion, keys are removed per `maxmemory-policy`, **even before TTL expires** (depending on policy).
- **Noeviction:** when full, writes fail; reads work partially, yet cache fills fail.
- Tair Redis OSS-compatible **does not share one default eviction policy across all series**. Per 2026 docs, Redis OSS/DRAM defaults to `volatile-lru`, persistent-memory defaults to `noeviction`, and ESSD does not support in-memory-style eviction.
- With no-TTL keys and `volatile-*`, eligible eviction candidates can run out, causing write failures.

**When misses spike, inspect both `expired_keys` and `evicted_keys`.** If evictions jump while TTLs are well jittered, the root cause is not simply "synchronized TTL avalanche."

### 12.4. Redis Cluster Key-Slots for Lua and Multi-Key Operations

In native Redis Cluster, multi-key atomic commands and Lua scripts require keys to share the **same hash slot**. Use hash tags:

```text
cache:{course:t-13:42}:payload
lock:{course:t-13:42}:rebuild
meta:{course:t-13:42}:version
```

Matching `{...}` substrings map keys to the same slot. However, forcing **many unrelated entities into one fixed hash tag** creates a hot shard; group only when atomic multi-key semantics are strictly needed.

Tair proxy mode supports certain cross-slot commands under specific rules, yet **never assume multi-key operations are atomic across shards** or deploy untested Cluster Lua scripts. The sample Lua lock here touches **one lock key**, avoiding cross-slot issues.

## 13. Secure Connectivity from ACK/ECS to Tair

### 13.1. VPC/Private Endpoint Setup

1. Provision a **Tair (Redis OSS-compatible) lab instance** in the target Region and a VPC reachable from ECS/ACK.
2. Pick an appropriate HA edition/architecture; record engine version, instance type, shard count, and billing.
3. Copy the **private endpoint and port** from the console; never guess Redis hostnames from instance names.
4. Configure the **Tair IP whitelist** with only app source IPs/CIDRs. For ACK using Terway/CNI, verify exact egress source IPs or security group associations.
5. Create a dedicated app Redis account/password rather than operator credentials; restrict commands/keys via Redis ACLs if supported.
6. **Enable TLS** where supported and configure clients to verify certificates/CAs. Never leave `sslVerify=false` permanently.
7. Enable client connection pooling and timeouts; test node failover behavior and TLS handshake overhead.
8. Never open public endpoints or whitelist `0.0.0.0/0` just to work around initial connectivity issues.

Alibaba Cloud 07/2026 docs confirm TLS support varies by instance type; read prerequisites before enabling. Turning on TLS can change endpoints/ports and connection behavior—plan a controlled client cutover for production.

### 13.2. Do Not Confuse Two Permission Layers

- **RAM:** who can create/modify Tair instances, whitelists, parameters, resizing/backups/diagnostics.
- **Redis account/ACL/password:** can the app invoke `GET`/`SET`/`DEL`/`EVAL` on the target keyspace?
- **VPC/SG/allowlist:** can the process reach the TCP endpoint?
- **Application auth:** which user may view a specific course; a Redis cache hit does not prove business authorization.
- **RDS account:** app SQL permissions; Redis permissions grant zero DB rights.

For apps only needing to cache data, never grant RAM `AliyunKvstoreFullAccess`. If Pods call Alibaba Cloud APIs for secrets/metadata, use scoped RAM roles/RRSA; **Redis protocol connections** still require dedicated Redis credentials per product rules.

### 13.3. Data Inside Cache Still Needs Protection

- Never cache raw passwords, access tokens, secrets, payment card numbers, or full PII unless strictly necessary.
- Avoid key tags/logging that expose tenant IDs or sensitive object keys.
- Never allow end users to inject arbitrary Redis commands or key names.
- Never run `KEYS *`, `FLUSHALL`, or `FLUSHDB` on shared/production instances; they affect all tenants and can trigger immediate avalanches.
- Use bounded `SCAN` with proper read permissions if key inspection is required.
- Protect backups, audit logs, SLS retention, and operator access with least privilege.

## 14. Spring Boot Configuration: Redis Client, Timeouts, Metrics

### 14.1. Components

A Spring Boot app typically uses:

- `spring-boot-starter-data-redis` (Lettuce default in modern releases) or compatible Jedis driver.
- `StringRedisTemplate`/`RedisTemplate` for explicit cache-aside control.
- Micrometer/Actuator for cache hit/miss, latency, and DB loader counts.
- HikariCP/RDS driver and tenant-scoped repositories.
- Resilience4j or platform-selected limiters/bulkheads.
- If using `@Cacheable`, verify serializers, null-value handling, TTL, eviction, key generation, and invalidation; **annotations do not solve breakdown/avalanche automatically**.

### 14.2. Illustrative application.yaml

**Spring Boot 3.x example**; verify property bindings against your exact version:

```yaml
spring:
  application:
    name: course-api
  data:
    redis:
      host: ${REDIS_VPC_HOST}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD}
      timeout: 250ms
      connect-timeout: 250ms
      ssl:
        enabled: true
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: course-api

app:
  cache:
    course-base-ttl: 600s
    course-jitter-max: 180s
    negative-base-ttl: 45s
    miss-loader-max-concurrency: 12
```

Connection settings here use **Spring environment placeholders** (`spring.data.redis.host`, `spring.datasource.password`) injected at runtime, containing no literal passwords. Never commit passwords/credentials to Git. In environments needing CA verification or custom certs, configure truststores/SSL contexts matching Tair certificates; `ssl.enabled` alone may not enforce enterprise CA validation.

**Do not treat 250 ms / 12 threads as universal defaults.** Measure p95 Redis RTT, client/node counts, API SLAs, RDS connection pools, and rollback plans. When cache slows down, overly long timeouts combined with retries can exhaust servlet threads.

### 14.3. Avoid Opening a New Connection per Request

Use a singleton/pooled Redis client managed by Spring Boot rather than calling `new RedisClient`/`connect()` on every GET. For Tair failover:

- Clients must reconnect with backoff, avoiding tight retry loops against failed endpoints.
- Cap max/idle/timeout pool settings; scaling Pod replicas multiplies total connections.
- For cluster direct mode, ensure cluster-aware slot routing and topology refresh; for proxy mode, connect to the published proxy endpoint.
- Health/readiness probes should not necessarily mark **every Pod** NotReady during a transient Redis blip; if bounded degradation works, align probes with real capability to prevent cascading restarts.

## 15. Java Cache-Aside Example with Negative Caching and Jitter

This is **illustrative Spring Data Redis code** focusing on the read path. Interfaces/DTOs are simplified; real projects require imports, DI, repositories, and proper business authorization.

```java
// CourseCacheService.java — read example; not a complete production system.
@Service
public class CourseCacheService {

    private static final String NULL_SENTINEL = "__COURSE_NOT_FOUND__";
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final CourseRepository courses;
    private final CourseAuthorization authorization;

    public CourseCacheService(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            CourseRepository courses,
            CourseAuthorization authorization) {
        this.redis = redis;
        this.mapper = mapper;
        this.courses = courses;
        this.authorization = authorization;
    }

    public Optional<CourseView> find(String tenantId, long id, Caller caller) {
        if (id <= 0 || id > 9_000_000_000_000L) {
            throw new IllegalArgumentException("Invalid course id");
        }
        // Authorization belongs to the application; NEVER skip it on a cache hit.
        authorization.assertCanReadCourse(caller, tenantId, id);

        String key = "lms:prod:v2:course:" + tenantId + ":" + id;
        String cached = null;
        try {
            cached = redis.opsForValue().get(key);
        } catch (RuntimeException cacheUnavailable) {
            // Record metric; fall back to DB only via outer limiter/bulkhead.
            // Never log tokens, user secrets, or credentials.
        }

        if (NULL_SENTINEL.equals(cached)) {
            return Optional.empty();
        }
        if (cached != null) {
            try {
                CourseView view = mapper.readValue(cached, CourseView.class);
                if (view.id() == id && view.tenantId().equals(tenantId)) {
                    return Optional.of(view);
                }
            } catch (Exception invalidPayload) {
                // Ignore corrupt payload; optionally schedule async key invalidation.
            }
        }

        // In production, wrap this branch in a per-key singleflight/bulkhead.
        Optional<CourseView> fromDb = courses.findPublicByTenantAndId(tenantId, id);
        long ttlSeconds = fromDb.isPresent()
                ? 600 + ThreadLocalRandom.current().nextLong(0, 181)
                : 45 + ThreadLocalRandom.current().nextLong(0, 16);

        String toStore;
        try {
            toStore = fromDb.isPresent()
                    ? mapper.writeValueAsString(fromDb.get())
                    : NULL_SENTINEL;
        } catch (JsonProcessingException serializationProblem) {
            // Skip caching on serialization error, still return DB data.
            return fromDb;
        }
        try {
            redis.opsForValue().set(
                    key, toStore, Duration.ofSeconds(ttlSeconds));
        } catch (RuntimeException cacheWriteFailed) {
            // Best-effort cache write. Log metric and cap DB fallback externally.
        }
        return fromDb;
    }
}
```

**Intentional limitations of this snippet:** omits singleflight, Redis outage bulkheads, read/write race prevention, retries, and outbox. Use it only to study **cache-aside + null sentinel + TTL jitter + tenant/authorization**. Do not deploy verbatim to production expecting full breakdown/avalanche immunity. Types `CourseView`, `CourseRepository`, `Caller`, and `CourseAuthorization` are domain interfaces learners define themselves.

### 15.1. Never Let Negative Caching Mask Operational Errors

- DB timeouts/500s are not `Optional.empty()`; separate exceptions from missing rows.
- When a user lacks permission, return 403/404 per policy **before cache lookup**; never write unauthorized results into a shared null sentinel.
- When creating an entity under a previously negative-cached ID, trigger invalidation.
- Never store full HTTP responses containing auth headers or tokens in Redis.
- Emit `cache.lookup.hit`, `cache.lookup.negative_hit`, `cache.lookup.miss`, `cache.db_load`, and `cache.redis_error` metrics.

### 15.2. Adding a Concurrency Guard to the Read Loader

Wrap the DB query branch above with a bounded **singleflight/miss-loader**:

```text
read(key):
  validate + authorize
  v = redis.GET(key)
  if v is positive/negative hit: return v

  if !bulkhead.tryAcquireWithin(deadline):
      return stale_if_business_allows_else_429_or_503

  if localSingleflight.existingFuture(key):
      return awaitFutureWithin(deadline)

  if redis.SET(lockKey, randomToken, NX, PX, lease):
      try:
          v2 = redis.GET(key)  // double-check after acquiring lock
          if hit: return v2
          dbValue = database.get(key)
          redis.SET(cacheKey, dbValue_or_nil, EX, jitteredTTL)
          return dbValue
      finally:
          releaseLockIfOwner(token)
  else:
      wait small jitter, retry redis GET limited times
      if still unavailable: degrade within policy, NOT unlimited DB fallback
```

This is **descriptive pseudocode**, not copy-paste Java/Redis Lua. Combining local singleflight with a distributed lock helps when each Pod receives 10,000 req/s, yet waiters still consume memory/sockets/threads if blocking synchronously; enforce strict queue bounds and deadlines.

## 16. Safely Releasing Distributed Locks with Lua

Never release a lock with `DEL lockKey` without verifying ownership. Example:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = random token set by holder via SET NX PX
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Because the script executes atomically on **a single Redis key** where `EVAL` is supported, an expired old holder cannot accidentally delete a new holder's lock.

Example scenario:

```text
T1: Pod A SET lock token=A NX PX 3000 → OK
T2: Pod A RDS query stalls for 4 seconds
T3: Lease A expires after 3 seconds
T4: Pod B SET lock token=B NX PX 3000 → OK
T5: Pod A runs Lua GET==A? No, value is B → does not delete
T6: Pod B retains valid lock
```

**Caveat:** at T5, Pod A may **still write a stale cache value** without version checks if a writer ran concurrently. Safe unlock alone does not guarantee read consistency. For strict ordering, add version fencing/CAS or bypass cache; never treat a simple Redis mutex as a distributed transaction lock for RDS mutations.

### 16.1. Do Not Abuse Lock Leases and Retries

- Too short a lease allows overlapping loaders; too long stalls waiters when a holder crashes.
- Never extend leases indefinitely. Renewal requires owner/deadline/shutdown handling.
- Never use one global lock for the whole app; it serializes all misses and causes meltdowns.
- Waiters need independent deadlines, bounded queues, and business-appropriate fallbacks.
- In Redis Cluster, scripts/keys must respect slot rules; verify Tair command support.
- Locks cannot fix a DB outage: if the DB is down, even the lock holder fails—waiters must fail cleanly within bounds.

## 17. Spring Boot Write Path: Timely Invalidation

### 17.1. Transactional Update and After-Commit Listener

In Spring, a simple pattern for single-writer applications:

```java
// Illustrative code (domain event + listener).
public record CourseChanged(String tenantId, long courseId, long rowVersion) {}

@Service
public class CourseCommandService {
    private final CourseRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void publishCourse(String tenantId, long id, CourseUpdate request) {
        CourseEntity row = repository.findForUpdate(tenantId, id)
                .orElseThrow();
        row.applyValidatedUpdate(request); // Mutate inside DB transaction.
        repository.save(row);
        publisher.publishEvent(
                new CourseChanged(tenantId, id, row.getVersion()));
    }
}

@Component
public class CourseInvalidationListener {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCourseChanged(CourseChanged event) {
        String key = "lms:prod:v2:course:"
                + event.tenantId() + ":" + event.courseId();
        try {
            redis.delete(key);
        } catch (RuntimeException redisFailure) {
            // Record failure metric & alert; use durable outbox/retry for
            // data that cannot tolerate prolonged staleness.
        }
    }
}
```

This skeleton needs constructors/DI/imports and error policies before building. `@TransactionalEventListener(AFTER_COMMIT)` prevents pre-commit deletes yet **is not durable**: crashing between COMMIT and the listener, or a failed Redis DEL, drops invalidation without replay. For strong guarantees, use a **transactional outbox** or CDC + idempotent consumer.

### 17.2. Out-of-Order Events Also Cause Stale Cache

If two transactions A/B modify the same course, version 19 may arrive via queue before version 18; if an older consumer rebuilds cache after the newer one, cache reverts to stale data. Enforce:

- **Idempotency** by event ID.
- **Ordering** by entity key/partition where required.
- **Version-aware compare-and-set**; reject payloads older than the cached version.
- Freshness bounds, retries with backoff, and monitored dead-letter queues.
- **Event loss protection** when queues fail or producers crash.
- Separate **invalidation** (usually idempotent) from **rebuilding** (requires version checks under concurrent writers).

### 17.3. TTL Does Not Replace Invalidation

A 10-minute TTL is merely the **latest automatic disappearance time** assuming no eviction; after DB updates, users see stale data for up to 10 minutes without invalidation. For revoked access or unpublished content, prioritize data correctness and security over raw hit rate.

## 18. Hands-On Bloom Filter on Tair Enterprise DRAM

**Run only if your lab Tair instance supports TairBloom.** Illustrative commands over a client configured with private endpoint, auth, and TLS:

```redis
BF.RESERVE bloom:lms:course:t-13:v1 0.01 100000

BF.ADD bloom:lms:course:t-13:v1 42
BF.ADD bloom:lms:course:t-13:v1 43

BF.EXISTS bloom:lms:course:t-13:v1 42
BF.EXISTS bloom:lms:course:t-13:v1 999999

BF.INFO bloom:lms:course:t-13:v1
```

Expected results:

- `BF.EXISTS ... 42` → 1 (**possibly present**, as it was added).
- `BF.EXISTS ... 999999` → 0 (**absent from the added set**) in a clean lab, unless a false positive returns 1.
- Getting 1 for an unadded ID demonstrates a **false positive**, not proof the record exists.
- `BF.INFO` displays layers/capacity/entries to anticipate autoscaling.
- Do not call `BF.RESERVE` again on an existing key if unsupported; use a new versioned key when rebuilding.

**Never rely on Bloom negative results to return 404 for newly created objects if the pipeline hasn't added the new ID yet.** For high-mutation sets, pair negative caching with DB checks, or use generational Bloom snapshots plus a fallback path for recent IDs.

TairBloom uses scalable Bloom filters; calling `BF.ADD` before `BF.RESERVE` starts with a small default capacity, creating many layers and extra memory overhead. Pre-reserve expected capacity for large sets. TairBloom **cannot delete single items**; use versioning/rebuilds/rotation by design.

## 19. Metrics: How Do You Verify the Cache Works Properly?

### 19.1. Key Application Metrics

| Metric | Definition | What It Reveals |
|---|---|---|
| `cache_get_total{result=hit}` | Positive cache hits | Hit ratio |
| `cache_get_total{result=negative_hit}` | Null sentinel hits | Penetration absorbed |
| `cache_get_total{result=miss}` | Cache misses triggering DB/fallback | Breakdown/avalanche |
| `cache_load_inflight` | Active DB loaders | Herds or lock contention |
| `cache_load_suppressed_total` | Requests throttled by limiter/singleflight | DB protection active |
| `cache_refresh_duration` | Cache refresh latency | Readiness/soft TTL budget |
| `cache_redis_errors_total` | Timeout/connect/auth/TLS/command errors | Redis outages/switchovers |
| `cache_stale_served_total` | Intentional stale responses served | Consistency exposure |
| `cache_invalidation_failed_total` | Post-commit DEL / outbox consumer failures | Stale windows |
| `cache_bloom_negative_total` | Bloom rejects avoiding DB queries | Penetration defense |
| `cache_bloom_false_positive_total` | Bloom maybe-present, DB no-row | Real-world FPR |
| `db_query_total{source=cache_miss}` | SQL driven by cache misses | DB amplification |
| `db_pool_pending_threads` | Hikari waiting threads | DB pool exhaustion |
| `api_response_total{status}` | 2xx/4xx/5xx/429 | Degradation and user impact |

**Never attach `tenantId` or `courseId` to every time-series label**: high cardinality slows down and spikes costs in Prometheus/SLS. Use sampling or Tair diagnostics for hotkey analysis instead of generating millions of metric series.

### 19.2. Tair/RDS/ACK Metrics

- Tair instance CPU, memory utilization, fragmentation, bandwidth, connections, read/write QPS.
- `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`, slowlog.
- Per-shard load, hotkey/largekey analytics, proxy stats if supported.
- RDS CPU/IOPS, active connections, slow SQL, lock waits, read latency.
- ACK/ECS Pod CPU, memory, restarts, autoscaler/node capacity, network latency.
- API Gateway/WAF rate limits, ALB 5xx, app p95/p99.
- CloudMonitor/SLS, RDS, Tair memory/shards, and ECS/autoscaler costs.

Per Tair 04/2026 docs, **Real-time Key Statistics** and slow/audit logs depend on edition; never assume every architecture provides per-hotkey query dashboards out of the box.

### 19.3. Comparing Hit Ratios Carefully

Formulas:

```text
positiveHitRatio = positiveHits / (positiveHits + negativeHits + misses)
overallCacheHitRatio = (positiveHits + negativeHits) / allCacheLookups

DB amplification =
    number of DB load queries / number of distinct legitimate cache misses
```

Example with 90 positive hits, 5 negative hits, and 5 misses out of 100 lookups:

- Positive hit rate = 90%.
- Overall hit rate = 95%.
- If those 5 misses had 100 concurrent callers each, the DB might run 100 queries instead of 5 due to breakdown.

**A high hit ratio does not prove the database is safe at peak.** Inspect concurrency, per-key loader counts, and DB connections during miss spikes.

## 20. Design-Level Cache Capacity and Cost Estimation

### 20.1. Baseline Memory Estimate

Suppose you cache 200,000 course metadata objects averaging 1 KiB payload:

```text
Payload = 200,000 * 1 KiB ≈ 195.3 MiB

Add key names, Redis object overhead, allocator fragmentation,
connection buffers, replica overhead, and headroom.

=> Do not pick a 200 MiB instance expecting 195 MiB of payload to fit.
```

Actual footprint varies by serializer, key length, Redis data type, Tair edition, cluster/proxy, replicas, and overhead. Measure `MEMORY USAGE` on sample keys in lab if supported, and compare against `used_memory`/`maxmemory`.

### 20.2. Cost Model

```text
Monthly cache-related cost =
    Tair instance (memory/edition/architecture/replicas/shards)
  + monitoring, audit log retention, snapshots/backup
  + app-side local cache memory and CPU
  + network between app, Tair, and RDS
  + RDS queries avoided (benefit)
  + DB queries from misses/rebuild/outages (risk)
  + cross-region replication/HA when required
  + operational effort, incident recovery
```

**TCO perspective:** A higher-spec Tair that lowers RDS capacity and p95 latency can yield lower total cost; an under-provisioned Tair causing evictions, DB overload, and downtime can yield a much higher TCO. Never invent unit prices; pull real Region/edition pricing from Alibaba Cloud Billing/Pricing.

### 20.3. Simple Avalanche Math

Normally at 10,000 requests/s with a 95% hit ratio, the DB serves ~500 queries/s (assuming 1 SELECT per miss).

If 80% of keys expire simultaneously and hit ratio drops to 20%, the DB faces **8,000 queries/s**—a **16×** jump. If the DB is sized for 1,000 queries/s without circuits/bulkheads/TTL jitter, the service can collapse.

After adding jitter and limiters, only a bounded portion of misses reaches the DB per window. Excess load receives **valid stale copies, async queueing, or 429/503** per policy; no trick can serve 10,000 fresh requests/s when the DB caps at 1,000 queries/s.

## 21. Pre-Production Architecture Checklist

1. **Clear source of truth:** RDS or another durable store—never treat Redis cache as transactional authority.
2. **Scoped cache keys:** include tenant/version/locale; prevent cross-tenant leaks or collisions.
3. **Budgeted TTL policy:** consistent positive TTL, negative TTL, jitter, and max staleness.
4. **Null sentinels in cache-aside:** avoid unbounded DB lookups on repeated absent IDs.
5. **Bloom only when justified:** matching TairBloom edition, reliable sync/rebuild, never used for auth.
6. **Hotkey strategy:** singleflight/per-key mutex, double-check, bounded waits, no blind unlocks.
7. **Write invalidation:** DB commit first, DEL second; outbox/replay if dropped events are unacceptable.
8. **Consistency contract:** explicit staleness tolerance, hard expiry, cache bypass rules.
9. **Circuit + bulkhead:** cache outages must never flood RDS.
10. **Tair HA:** proper topology/Region, tested failover/reconnects and quotas—never assume zero downtime.
11. **Network/TLS/ACL:** VPC endpoints, allowlists, dedicated Redis credentials, secret management, least-privilege RAM.
12. **Observability:** hits/misses/negatives/hotkeys/evictions/latency/cost metrics, alerts with owners.
13. **Deploy/canary:** feature flags to roll out layers progressively (negative cache → singleflight → Bloom), rollback configs.
14. **Warmup:** rate-limit prewarm QPS so the job itself never triggers a thundering herd.
15. **Runbooks:** clear DBA, cache operator, app owner, and incident escalation paths.

## 22. Lab A — Cache-Aside, Negative Caching, and TTL Jitter

**Goal:** Build a demo reading courses from RDS/Tair, confirm Redis caching cuts DB queries, verify negative caching curbs penetration, and verify TTL jitter spreads expirations.

### 22.1. Safety Conditions

- **Lab Tair (Redis OSS-compatible)** in a VPC using a private endpoint, tight whitelist, dedicated account, and TLS if supported.
- **Lab RDS MySQL/PostgreSQL** holding a synthetic `courses` table and a minimal `SELECT` account.
- Lab Spring Boot app in ECS/ACK in the same VPC with zero real student data.
- Authorized CI/terminal loading Redis credentials from a secret store—never pass passwords in CLI history.
- Tagged/owned resources with budget caps and a cleanup plan for RDS/Tair/ACK and logs.
- Write only keys prefixed with `lms:lab:*` **on a dedicated lab instance**. Never run `FLUSHALL` or `FLUSHDB`.

### 22.2. Seed Data and Baseline Measurements

On RDS using a **lab-only** migration/DBA account:

```sql
CREATE TABLE IF NOT EXISTS courses (
    id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO courses (id, tenant_id, title, version)
VALUES
(42, 't-13', 'Spring Boot Basics', 1),
(43, 't-13', 'Docker and Kubernetes', 1);
```

This SQL is MySQL-family illustrative syntax; PostgreSQL requires adjustments for types/UPSERTs. This table is simplified for demo; production needs proper unique constraints, transactions, and security columns.

Before enabling caching, call `GET /courses/42` 100 times under light load and record:

- Total SQL SELECT count in the repository.
- API p50/p95/p99.
- Redis hit/miss (initially bypassed or zero).
- RDS CPU/connection pool usage.
- Response payload and authorization verification.

### 22.3. Seed Cache with Jittered TTL Keys

The following Redis commands are **illustrative inside an authenticated lab CLI session** without putting passwords on the command line:

```redis
SET lms:lab:v2:course:t-13:42 "{\"id\":42,\"title\":\"Spring Boot Basics\"}" EX 600
GET lms:lab:v2:course:t-13:42
TTL lms:lab:v2:course:t-13:42

SET lms:lab:v2:course:t-13:99999 "__COURSE_NOT_FOUND__" EX 45
GET lms:lab:v2:course:t-13:99999
TTL lms:lab:v2:course:t-13:99999
```

In Spring Boot, calculate TTL jitter per cache fill. Never assign a flat 600 TTL to all lab keys when testing jitter effectiveness.

### 22.4. Basic Tests

1. Delete **only lab course 42**: `DEL lms:lab:v2:course:t-13:42`.
2. Call first GET: Redis miss, 1 RDS query, Redis populated afterward.
3. Call 100 more GETs: mostly cache hits, DB query count stays flat.
4. Call GET on ID `99999` once: DB returns no row, cache stores sentinel.
5. Call ID `99999` 100 times within the 45-second TTL: DB no-row queries do not climb.
6. Test the same course ID under a different tenant; verify a **distinct key is used and authorization is enforced**.
7. Update course 42 via write API using DB commit → cache DEL; subsequent GET returns the new version.
8. Create a course under a previously negative-cached ID; post-commit sentinel deletion lets GET return the new record.
9. Inspect TTL distribution across multiple filled keys rather than checking just one key.
10. Record hit rates in your report without logging sensitive fields.

**Key takeaway:** cache hits and negative hits **save DB queries**, yet null caching alone cannot block penetration across hundreds of thousands of unseen random IDs. Pair with rate limiting and potentially Bloom filters if IDs are cleanly maintained.

### 22.5. Safe Redis Inspection Commands

```redis
INFO stats
INFO keyspace
INFO memory
SLOWLOG GET 10
SCAN 0 MATCH lms:lab:v2:course:* COUNT 100
```

`SCAN` is cursor-based: one batch is not the whole keyspace; iterate until cursor returns 0. Restrict patterns to the lab prefix and avoid enumerating huge keyspaces on shared instances. Command availability varies by Tair edition and permissions.

**Never benchmark using `KEYS *`, `FLUSHALL`, `CONFIG SET`, or `DEBUG`.** Those commands carry broad blast radii and are unnecessary here.

## 23. Lab B — Controlled Breakdown and Avalanche Simulation

**Goal:** Measure the difference between 100 misses on **one key** vs. 100 misses across **many keys**, and demonstrate how per-key coordination, TTL jitter, and bulkheads reduce RDS pressure.

**Run only on an isolated lab cluster/DB** with synthetic data, hard caps on requests/concurrency/QPS, and supervision; never generate heavy load against shared/production instances.

### 23.1. Simulating Breakdown

1. Pre-populate `courses/42` in cache to verify baseline hits.
2. Add a lab endpoint/flag supporting short cache TTLs and a simulated repository delay—**never run heavy SQL `SLEEP` in a real database**.
3. Use at most 20 concurrent virtual users targeting key `42` right at expiration.
4. Measure `dbQueryCount`, `cacheMissConcurrent`, and p95 latency **without singleflight**.
5. Enable per-key local singleflight and repeat; measure the drop in DB loads.
6. Across multiple Pods, verify local singleflight cannot coordinate across Pods; enable the per-key Redis mutex or design-aligned refresh worker.
7. Simulate a slow/crashed holder in lab and verify the Redis lock expires by TTL so waiters don't hang forever.
8. Verify Lua unlock with a mismatched token returns 0 and preserves another holder's lock.
9. Update the DB mid-load; observe the stale-value race and explain why locking alone doesn't guarantee total consistency.
10. Revert lab feature flags/short TTLs afterward and confirm normal behavior.

Expected outcomes (not live measurements):

| State | Concurrent Requests on Same Key | Expected DB Loads |
|---|---|---|
| Uncoordinated | 20 | Approaches 20 in a tight window |
| Per-key local singleflight (1 JVM) | 20 | Near 1 within same process/window |
| Multiple Pods, local singleflight only | 20 | Up to 1 per Pod, not cluster-wide |
| Proper distributed per-key mutex | 20 | Near 1 while lease/timeouts behave well |
| DB down with mutex active | 20 | No fresh data possible; bounded degradation |

Never claim "guaranteed exactly one DB query": failovers, lease expirations, retries, and timeouts can still produce more than one loader.

### 23.2. Simulating Synchronized-TTL Avalanche

1. Prepare up to **100 small lab keys** without impacting other instances.
2. Mode A: load all nearly simultaneously with a flat 60-second TTL.
3. Around the expiration window, send light **bounded** traffic across these keys and record cache misses/DB QPS per second.
4. Mode B: load keys with `60 + Uniform(0..60)` seconds TTL or staggered schedules.
5. Repeat the exact request pattern and key count to compare miss distributions.
6. Compare peak DB QPS, API p95, and expired keys; verify whether jitter flattens peaks.
7. Enable DB loader limiters/bulkheads and observe bounded rejections/stale serving per SLO.
8. Simulate **cache unavailable** via a lab test double/feature flag—never shut down production Tair or wipe live caches.
9. Confirm the app never sends more than the configured max concurrent DB loaders while Redis is down.
10. Restore the mock Redis and **rate-limit batch prewarming** to avoid triggering a secondary avalanche.

**Mistake to avoid:** sending 100,000 concurrent requests to "test for real" without capacity plans or budget. The lesson is comparing behavior under the **same bounded load**, not overloading external infrastructure.

### 23.3. Simulating Penetration

- For **one repeated nonexistent ID**, compare DB SELECT counts with negative caching off vs. on.
- For **many distinct nonexistent IDs**, observe that negative caching only helps on repeat hits; enable request/tenant quotas.
- If using Tair Enterprise DRAM with synced Bloom, test `BF.EXISTS` on added vs. unadded IDs.
- Create a new course after building the Bloom snapshot and demonstrate the failure mode if Bloom lags and the app trusts "absent" prematurely.
- Verify the API never leaks cross-tenant data even when cache keys are guessed.

## 24. Cache Incident Runbook

### 24.1. Minutes 0–5: Protect the Database and Correctness

1. **Assess impact:** 5xx rate, API p95, Redis timeouts, DB connections/CPU, affected endpoints.
2. **Classify:** penetration (many absent IDs), breakdown (one hot key), or avalanche (mass misses/cache outage).
3. **Cap DB pressure:** activate pre-built bulkheads/rate limits/feature degradation, prioritizing critical transactions.
4. **Stop retry storms:** lower retries and block unbounded automatic fallbacks; do not raise timeouts blindly.
5. **Preserve correctness:** never serve stale data for payments/revoked access; shed non-critical features if needed.
6. **Never run `FLUSHALL` to "clear Redis"**—that turns a localized issue into a total avalanche.
7. **Check recent timeline and changes:** app deploys, TTL config updates, Tair failovers, RDS changes, or background prewarms.

### 24.2. Minutes 5–30: Fix Root Cause

**If penetration:**

- Inspect invalid ID patterns, WAF/bot/rate limits, null sentinel hits, and Bloom sync status.
- Ensure DB timeouts and permission denials are never cached as null.
- Tune negative TTLs/rate limits without exposing sensitive resources.

**If breakdown:**

- Use Tair hotkey analytics/metrics to pinpoint the key absorbing QPS.
- Enable tested per-key singleflight/mutex or soft TTL; verify safe token-checked unlocking.
- Investigate why the key expired/invalidated prematurely: deploys, write bursts, evictions, manual deletes.
- Inspect DB query plans and row locks for the hot course.

**If avalanche:**

- Inspect Tair availability, error rates, `expired_keys`, `evicted_keys`, memory/capacity, and endpoints.
- Replace uniform TTLs with jitter and staggered preloads.
- On Redis outages, follow Tair/Alibaba recovery procedures and use backed-off client reconnects.
- Warm cache **gradually with rate limits** after recovery while watching DB headroom.
- Evaluate Tair HA/cluster capacity instead of merely widening RDS read pools.

### 24.3. Post-Recovery

- Confirm p95/p99, hit ratio, DB connections, and query correctness return to baseline.
- Audit which requests degraded or served stale data and whether notifications/reconciliation are needed.
- Document SLO/RTO timeline, root cause, actions taken, and monitoring/alerting gaps.
- Add CI/CD guardrails: TTL jitter unit tests, invalidation contract tests, outage fault injection.
- Review Tair networking, vendor support, backup/log retention, and cost spikes.
- Fix event/outbox pipelines if post-write staleness was the root cause—**do not** just raise TTLs.

## 25. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Check and Remediate |
|---|---|---|
| High Redis hit rate yet DB CPU spikes | Brief hotkey breakdown or unrelated source load | Inspect per-second per-key misses/DB QPS, not 5-minute averages |
| Thousands of 404s and DB zero-row SELECTs | Penetration | Negative caching, validation, rate limits, Bloom sync |
| One course key expiry spikes DB | Breakdown | Singleflight, mutex, prewarm, query profiling |
| Many course keys expire hourly together | Synchronized TTLs | TTL jitter, staged warm-up |
| RDS CPU spikes right during Tair failover | Infrastructure avalanche | Bounded DB fallback, circuit breaker, Tair HA/reconnect |
| Continuous cache misses despite long TTL | Memory eviction, event deletes, or key mismatch | `expired_keys`/`evicted_keys`/key schema |
| User sees old price after update | Write/read race, failed invalidation, soft TTL | After-commit DEL, versioning/CDC, freshness policy |
| Unauthorized user fetches course via cache | Cache key lacks tenant/auth scope | Check auth before cache, scope keys, invalidate sensitive items |
| Newly created course returns 404 | Stale negative sentinel or unsynced Bloom | Invalidate on create, fix Bloom sync policy |
| Pod A Lua unlock deletes Pod B's lock | Blind `DEL` unlock | Lua compare token then `DEL` |
| 20 Pods still query DB 20 times | Local singleflight only | Distributed per-key guard or throttling |
| Redis lock expires before DB load completes | Lease shorter than p99 query | Tune lease, version-aware writes, bound timeouts |
| Redis returns OOM / rejects SET | Memory ceiling / eviction policy / `noeviction` | Memory metrics, sizing/TTL, verify edition policy |
| High Redis CPU, uneven shards | Hotkey/largekey/slot skew | Tair Real-time Key Statistics, shard metrics, key redesign |
| Redis client fails to connect | VPC/whitelist/TLS/password/endpoint | Verify Region/CNI source IP, CA, endpoint, account |
| `MOVED`/`CROSSSLOT` | Client/cluster mode or hash-slot mismatch | Cluster-aware client, proper key hash tags |
| Cached JSON fails deserialization | Schema version/serializer changed | Versioned keys, safe fallback, no unsafe deserialization |
| Bloom commands return unknown command | Edition is not supported Tair Enterprise DRAM | Check edition, fall back to negative cache/alternatives |
| High Bloom false-positive rate | Undersized capacity / high fill ratio | `BF.INFO`, reserve/rebuild/split properly |
| Tair Proxy query cache serves stale | Proxy cache TTL not synced with mutations | Reduce/disable feature, verify consistency SLA |
| High connections and slow Redis p99 | New connection per request, unbounded pool | Spring singleton/Lettuce pooling, network |
| Tair `noeviction` fails SETs | Memory exhausted | Increase capacity/TTLs; never force writes |
| Video objects missing after cache invalidation | Confused data sources | Cache never stores media; check OSS/versions/CDN |
| SLS logging costs jump | High-cardinality labels, long audit retention | Sampling, tag cardinality caps, retention, budgets |
| Cache outage causes 100% HTTP 503 | Overly strict degradation or no safe L1 | Review business rules, prioritize critical paths, capacity |

**Diagnose at the right layer:** Redis unavailable does not mean RDS lost data; high RDS load does not mean every Redis key missed; stale app responses do not mean Redis malfunctioned—races or invalidation logic may be at fault.

## 26. Technical and Security Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| T1 | GET valid course, cold cache | DB read once, SET with TTL |
| T2 | Repeat GET within TTL | Cache hit, zero DB queries |
| T3 | First GET for nonexistent ID | DB returns no row, SET short null sentinel |
| T4 | Repeated GETs for nonexistent ID | Negative hit, DB query count unchanged |
| T5 | GET 10,000 distinct nonexistent IDs (small sim) | Negative cache insufficient; evaluate limiters/Bloom |
| T6 | DB timeout treated as missing course | **Fail**: never cache null sentinel on DB errors |
| T7 | Create course under previously negative-cached ID | Sentinel invalidated post-commit |
| T8 | Successful course update | Cache DEL post-COMMIT, next GET gets new version |
| T9 | Update DB rollback | No after-commit invalidation emitted |
| T10 | Post-COMMIT cache DEL fails | Metric emitted, retry/outbox or TTL bound per policy |
| T11 | Stale reader SELECTs before writer COMMIT, SETs after DEL | Race occurs; requires versioning/consistency mitigation |
| T12 | Tenant A ID 42 and Tenant B ID 42 | Distinct keys, zero data leakage |
| T13 | Unauthorized user GETs cached course | Auth denies before reading cached payload |
| T14 | Flat 600 s TTL on batch-warmed keys | Miss spike at expiration instant |
| T15 | TTL 600 + random 0..180 s | Misses spread over time |
| T16 | One hot key expires with 20 clients | Singleflight/mutex cuts DB loads |
| T17 | Multiple Pods using local mutex only | At least one loader per Pod |
| T18 | Redis distributed lock with wrong token | Lua does not delete another holder's lock |
| T19 | Lock lease expires before query finishes | Two loaders can overlap; safe unlock alone lacks consistency |
| T20 | DB down during breakdown | Waiters time out cleanly, return controlled degraded/503 |
| T21 | Tair unavailable, all requests bypass to DB unbounded | **Fail**: requires bulkhead/circuit/rate-limit |
| T22 | Tair unavailable, limiter caps at 12 concurrent DB loaders | DB concurrency never exceeds service cap |
| T23 | Lab Tair master failover | Client reconnects with backoff, RDS not flooded |
| T24 | Cache memory full, evictions rise | Evictions and DB misses observed increasing |
| T25 | Proxy hotkey cache enabled | Edition verified and update staleness measured |
| T26 | TairBloom `BF.EXISTS` on added ID | Possibly present; still queries DB on cache miss |
| T27 | TairBloom `BF.EXISTS` on unadded ID | Possibly absent; verify Bloom sync/rebuild completeness |
| T28 | New ID created before Bloom updates | Must not falsely block DB if sync is unguaranteed |
| T29 | Redis OSS instance without BF commands | Clean fallback, never assumes module exists |
| T30 | RDS SELECT timeout | Never masked as 404 or negative-cached |
| T31 | Redis key schema evolves from v1 to v2 | No deserialization errors; migration/TTL plan for old keys |
| T32 | Bulkhead full while payment confirmation needed | Routed to dedicated authoritative capacity/resilience |
| T33 | Local L1 cache returns stale post-unpublish | Enforces invalidation/hard-expiry/revocation policy |
| T34 | Redis connection skips TLS/CA verification required by policy | **Fail** pre-production security check |
| T35 | Tair allowlist set to `0.0.0.0/0` | **Fail** security review |
| T36 | Load test creates many keys and skips cleanup | Causes cost/memory leaks; must clean up lab resources |
| T37 | Monitoring attaches `courseId` tag per time series | High cardinality; redesign labels/sampling |
| T38 | Prewarm 100,000 keys while DB is weak | Must throttle/stagger, avoiding new avalanche |
| T39 | 95% cache hit ratio yet hotkey miss spikes | Analyze per-second DB amplification, not 5-minute mean |
| T40 | Action needing exactly-once DB write uses Redis mutex alone | **Fail**: use DB transactions/idempotency/atomic operations |

**Disconnection drills, fault injection, and QPS spikes must run solely inside bounded labs/simulators**—never disrupt networks or flood shared/production Alibaba Cloud services.

## 27. Capstone Exercise for the Online Learning Platform

**Scenario:** A platform has 500,000 courses, 30 Spring Boot Pods on ACK, and an HA RDS MySQL backend. Course metadata APIs are 90% reads / 10% writes; on launch day one course hits 15,000 QPS. Tair cache currently sets an identical 600-second TTL on every key, and nearly all course keys prewarm at 08:00. A bot scans nonexistent IDs, driving up DB SELECTs. Product requires course titles to be stale by at most 30 seconds post-publish, while enrolled student rosters must strictly enforce accurate permissions.

### 27.1. Deliverables

1. Diagram cache-aside GET/DB/SET and write DB COMMIT/DEL, distinguishing RDS source of truth from Tair derived cache.
2. Classify the three symptoms: invalid IDs, 15,000 QPS hotkey expiring, and 500,000 prewarmed keys sharing one TTL.
3. Design tenant/version-scoped cache keys hiding PII; describe serializers and schema migration.
4. Choose jittered TTLs still satisfying **max 30-second staleness post-publish**, explaining why invalidation is required.
5. Design 30–60 s negative caching plus bot-blocking/rate-limit policies.
6. If using Bloom, identify supported Tair editions, new-ID insertion, rebuild/generation workflows, and false-positive checks.
7. Apply per-key singleflight and distributed locks only where needed; write safe-unlock logic and waiter deadlines.
8. Illustrate the read/write race where a reader SETs stale cache after writer DEL; propose versioning/outbox/CDC/hard TTL.
9. Design circuit breakers/bulkheads so a Tair outage never dumps all 15,000 QPS immediately onto RDS.
10. Compare Tair Proxy hotkey query cache vs. short-lived local L1 cache, documenting staleness risks.
11. Draft a breakdown/avalanche runbook assigning app owner/DBA/platform roles and alert thresholds.
12. Execute a bounded lab test recording cache hits/misses, DB query counts, p95, RDS CPU, and Redis evictions.
13. Estimate TCO across Tair memory/shards/HA, logging, RDS queries, node pools, and operations.
14. Propose config rollback steps if negative cache/Bloom/singleflight degrades freshness.
15. Ensure payment status and revoked permissions **never serve invalid stale data**.

### 27.2. Report Template

```text
Environment: ACK + Tair (Redis OSS-compatible) + RDS [LAB]
Owner / date:
Business data class and staleness SLO:
Cache key template:
Positive TTL / jitter:
Negative TTL / invalidation on create:
Bloom supported? edition/version:
Hotkey strategy (local / distributed):
Lock lease / wait deadline / double-check:
Write path (DB commit / invalidate / outbox):
Circuit / bulkhead / retry budget:
Concurrent readers and peak planned QPS:
Cache positive/negative hit rates:
DB queries per distinct cache miss:
Redis expired_keys / evicted_keys:
DB p95 / SQL count / connection pool:
Tair topology / cost estimate:
Failure injection scope (LAB ONLY):
Result vs SLO:
Open risks / next actions:
```

### 27.3. Self-Check Questions

1. **How does cache-aside differ from read-through?** The application explicitly queries the DB and populates cache on misses.
2. **Does Redis/Tair automatically detect updated DB rows?** No; you must invalidate or sync them.
3. **Is penetration caused by a hot key expiring?** No; penetration is mainly requests for nonexistent keys.
4. **How does breakdown differ from avalanche?** Breakdown hits one or a few hotkeys; avalanche hits many keys or drops the entire cache.
5. **What is the fastest way to stop repeated queries for absent IDs?** Short negative cache/sentinels paired with input validation.
6. **What risk does negative caching pose when a new record is created?** Stale 404s until TTL expires unless invalidated.
7. **Can a Bloom filter yield false positives?** Yes; "possibly present" does not prove a row exists.
8. **Does Bloom yield false negatives for successfully added items?** Theoretically no; however, out-of-sync pipelines can falsely reject newly added rows **not yet inserted into Bloom**.
9. **Does every Tair Redis OSS-compatible tier include TairBloom?** No; docs specify Tair Enterprise DRAM.
10. **Does a `SET NX PX` distributed mutex prevent all DB races?** No; lease expirations and stale cache fills still need handling.
11. **Why check the token before deleting a lock?** Prevents a stalled holder from deleting a new holder's lock.
12. **Can TTL jitter survive a full Tair outage?** No; you need HA, backpressure, circuits, and bulkheads.
13. **Are read-only Redis replicas guaranteed lag-free?** No; verify consistency per topology.
14. **What is the standard cache-aside write order?** Commit DB first, invalidate cache second.
15. **Why isn't an after-commit listener durable?** Process crashes or failed Redis DELs lose invalidations.
16. **Does delayed double-delete guarantee strong consistency?** No; it only narrows certain race windows.
17. **Can cached payment state decide whether to charge a customer?** No; check the authoritative transaction.
18. **Should Redis errors forward all traffic to RDS unbounded?** No; that triggers cascading failure.
19. **Does a 99% hit ratio rule out breakdown?** No; hotkey miss spikes can still overload the DB.
20. **Why distinguish `expired_keys` from `evicted_keys`?** One tracks TTL expiration; the other typically indicates memory-policy pressure.
21. **Is omitting tenant ID from a cache key risky?** Yes, it risks cross-tenant data leaks.
22. **When should stale-while-revalidate be avoided?** For permissions or transactional state requiring immediate accuracy or revocation.
23. **Is Tair Proxy query cache immediately consistent when keys change?** No; it stays stale for the proxy cache TTL window.
24. **During Tair failover, must applications reconnect?** Yes; client reconnects and backoffs must be tested.
25. **What defines lab completion?** ALLOW/DENY/failure evidence, before/after metrics, and zero production impact.

## 28. Official Reference Documentation and Verification

The sources below are Alibaba Cloud Tair/Redis OSS-compatible docs updated in **2026**. Before production rollout, verify exact **edition, architecture, engine version, Region**, and Spring Boot/Redis client behavior:

1. [Tair (Redis OSS-compatible) — Features](https://www.alibabacloud.com/help/en/redis/product-overview/product-function-node-kvstore-1): standard, cluster, read/write splitting architectures, security/observability.
2. [Tair — Instance specifications overview](https://www.alibabacloud.com/help/en/redis/product-overview/overview-4): instance/series types and reference limits.
3. [Tair — Standard master-replica](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): HA/failover and single-shard features.
4. [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances): proxy/direct modes and sharding.
5. [Tair — Tair Proxy features (09/2026)](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes): hotkey query cache, edition/architecture conditions, eventual staleness.
6. [Tair — Detect large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys): skew, DB breakdown, and key diagnostics.
7. [Tair — Observability (04/2026)](https://www.alibabacloud.com/help/en/redis/product-overview/observability): QPS, CPU, memory, hotkey/largekey analytics, slowlog, and audits.
8. [Tair — TairBloom commands (08/2026)](https://www.alibabacloud.com/help/en/redis/developer-reference/tairbloom-command): `BF.RESERVE`, `BF.ADD`, `BF.EXISTS`, Bloom scaling/memory.
9. [Tair — Bloom filter instance support](https://www.alibabacloud.com/help/en/redis/support/does-apsaradb-for-redis-support-bloom-filters): Tair Enterprise DRAM only per support docs.
10. [Tair — Key eviction policy](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default): `volatile-lru`/`noeviction` and series differences.
11. [Tair — Expiration and expired-key cleanup](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys): passive/active expiry, monitoring, and cache TTL.
12. [Tair — Connection preparation](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation): VPC, endpoints, and IP allowlists.
13. [Tair — Configure IP whitelists (08/2026)](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists): source IP limits and security groups.
14. [Tair — TLS connections (07/2026)](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled): certificates/CA, instance prerequisites, and clients.
15. [Tair — Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption): limitations by edition/architecture and migration impacts.
16. [Tair — Development and O&M standards](https://www.alibabacloud.com/help/en/redis/use-cases/development-and-o-and-m-standards-for-apsaradb-for-redis): key design, cache vs. in-memory DB, hotkeys, and operations.
17. [Tair — Change instance configurations](https://www.alibabacloud.com/help/en/redis/user-guide/change-the-configurations-of-an-instance): resize/switchover and connection interruption.
18. [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/): RedisTemplate, serialization, RedisCache abstraction, and client integration.
19. [Redis official — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, `PX`, and lock lease semantics.
20. [Redis official — EXPIRE](https://redis.io/docs/latest/commands/expire/): TTL and physical key lifetime.
21. [Redis official — EVAL](https://redis.io/docs/latest/commands/eval/): atomic Lua scripts and key-access rules.
22. [Alibaba Cloud RDS — Overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds): managed database as source of truth.
23. [Alibaba Cloud — Pricing](https://www.alibabacloud.com/pricing): retrieve actual prices by Region/SKU/edition before deciding.

**Takeaway:** cache-aside means **the app reads cache first, loads from the source and populates on miss, and commits DB then invalidates on write**. **Penetration** requires blocking nonexistent IDs, **breakdown** requires coordinating hotkey misses, and **avalanche** requires spreading TTLs and protecting the entire data tier during cache failures. Optimizing hit ratios only matters when **data stays correct per SLO, the database isn't overloaded, and the system has safe recovery paths**.
