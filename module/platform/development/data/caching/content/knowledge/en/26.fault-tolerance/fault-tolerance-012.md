# Building an Operational Plan When Both Cache and Source Are Slow

## 1. The Scenario: Cache Is Not Completely Dead, Source Is Not Dead, Yet Every Request Is Slow

A catalog API in a Spring Boot application typically has this read path:

```text
Client -> Spring Controller -> Caffeine L1
                                |
                                +-> Redis L2 -> Database / source API
```

In a healthy state:

- Caffeine L1 hits in JVM memory, fast yet small in capacity and unshared across pods.
- Redis L2 returns a recent snapshot; multiple pods share serialized data.
- The database or source API is called only on cache misses, invalidations, or when correctness checks require it.

Now suppose:

```text
Redis GET p99:          15 ms -> 450 ms
Database SELECT p99:    25 ms -> 900 ms
API deadline:           1,000 ms
Traffic:                4,000 requests/s
L1 hit rate:            30%
```

These numbers are **illustrative only**. When a request misses L1, it waits on Redis; when Redis is too slow, the request may fail over to the database, yet the database is also overloaded. If each layer times out after 800 ms and retries twice, processing exceeds the user deadline, thread/connection pools get pinned, new requests queue up, and ultimately **the whole service collapses even though neither cache nor source truly disconnected**.

The problem here is not just "low cache hit rate," but **dual slowness / correlated degradation**: neither cache nor source delivers data fast enough within allowed time and load. A proper fault-tolerance plan manages **the entire budget of time, resources, and data correctness**.

This lesson belongs to the **Fault Tolerance** chapter of the **DATA_CACHING** module: learning to design caches to cut latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTLs, eviction, invalidation, stampede prevention, and distributed caching; applying Caffeine, Redis, and Spring Cache and measuring operational effectiveness. The focus is **building an operational plan when both cache and source paths are slow**, not merely setting one Redis timeout.

After this lesson, you can:

1. Distinguish **cache miss, cache timeout, cache overload, source overload, and stale data**.
2. Build shared request deadlines allocating time across L1/L2/source instead of summing timeouts.
3. Define **degraded modes by data class**, determining where stale data is allowed vs where fail-closed is required.
4. Apply single-flight, bulkheads, bounded queues, rate limits, circuit breakers, and load shedding at the right layers.
5. Prevent retries/cancellations from inflating source work or causing cache stampedes.
6. Implement principles with Spring, Caffeine, Redis, and database/API clients with real timeouts.
7. Measure p95/p99, in-flight work, saturation, stale age, origin QPS, errors, and failover cost.
8. Design game-day/fault tests, load-shedding runbooks, and recovery plans avoiding thundering herds.

## 2. "Slow" Differs from "Error" and from "No Data"

Three kinds of outcomes must never be mixed:

| State | Example | Meaning |
| --- | --- | --- |
| **Valid cache hit** | Redis returns `ProductView` revision 42, within freshness limit | Usable data per contract |
| **Cache miss** | Key does not exist or already expired | Needs source or another tier |
| **Cache slow/timeout** | Redis fails to respond within granted budget | Unknown whether key exists; never conclude miss |
| **Cache invalid/stale** | Value exists yet fails schema/tenant/revision/age | Must not be used for operations needing fresher data |
| **Source not found** | DB/API confirms 404/no record | Business outcome eligible for negative caching per policy |
| **Source slow/timeout** | SQL waits on locks, pools, or network timeout | Unknown how far source processed; distinct from not found |
| **Source error** | 503, SQL connection failure | May trigger fallback if policy permits |
| **Overload rejection** | Semaphore/queue out of permits | Service actively rejects to prevent cascading collapse |

**Principle:** a `TimeoutException` from Redis does not make a key absent; a `TimeoutException` from the database does not prove a SKU does not exist. Caching error results as null or negative hits turns transient incidents into multi-minute "no data" errors.

### 2.1. Why Is Slowness More Dangerous Than Fast Failures?

When Redis refuses connections immediately, the application switches branches quickly and shields the source. When Redis **hangs for 800 ms**, every request holds a thread/future, socket, and sometimes a connection pool slot. Accumulated waiting requests form:

```text
Latency rises
  -> in-flight requests rise
  -> queues grow
  -> wait times rise further
  -> timeouts and retries rise
  -> actual requests hitting cache/DB rise
  -> even more latency
```

This is the **positive feedback loop of overload**. The fix is not merely raising timeouts because "the system needs time"; infinite timeout increases usually worsen outages.

## 3. Three-Budget Model: Time, Load, and Permitted Staleness

A degradation decision must answer all three together:

**Time budget:** How many milliseconds remain before the client or API gateway gives up?

**Load budget:** How many more requests, connections, transactions, loaders, and memory can Redis/source tolerate?

**Staleness budget:** Does business permit returning an old snapshot, and how old?

```mermaid
flowchart TD
    A["Request arrives with deadline"] --> B{"Caffeine L1 has valid value?"}
    B -->|Yes| C["Return fresh"]
    B -->|No| D{"Cache L2 has budget & capacity?"}
    D -->|Yes| E["Redis GET with own timeout"]
    D -->|No| F["Skip slow L2 / reject or fall back"]
    E -->|Fresh hit| C
    E -->|Miss/timeout| G{"Source has budget & load permit?"}
    F --> G
    G -->|Yes| H["DB/API load with deadline"]
    G -->|No| I{"Business-valid stale exists?"}
    H -->|Fresh result| J["Version-safe publish, return fresh"]
    H -->|Timeout/error| I
    I -->|Yes| K["Return labeled/age-measured stale"]
    I -->|No| L["Fast degraded/error response, no unbounded queue"]
```

The diagram expresses **an intent contract**, not forcing every request to try Redis then DB sequentially. When Redis's circuit is open and DB nears overload, skipping both to serve controlled stale data or rejecting early may apply when conditions fail.

### 3.1. Know Exactly Which Data May Go Stale

Examples:

| Use Case | Serve Stale When Both Redis & Source Are Slow? | Conditions |
| --- | --- | --- |
| Public catalog page | Possibly | Snapshot matches version/locale, within age cap |
| Public low-churn articles/metadata | Possibly | Not unpublished/revoked, defined stale budget |
| Minute-granularity analytics dashboard | Possibly | Attach `dataAsOf` and delayed-data notice |
| Reference price on product page | Very cautiously | Marked reference-only; checkout recalculates |
| Final checkout/payment price | Never arbitrarily stale | Authoritative quote/source with valid terms |
| Balances, permissions, token revocation | Usually fail-closed | Correctness/security outweighs availability |
| Inventory reservation / promo quotas | Never use cache to commit | Atomic validation and transaction/ledger |

**No single fallback mode fits an entire service.** L1 can serve public snapshots, yet slow sources never justify skipping authorization or recording bad financial numbers.

## 4. End-to-End Deadlines: One Shared Cap Instead of Summing Timeouts

Suppose the API must reply within 800 ms. A wrong approach:

```text
Redis timeout:         500 ms
Redis retry:           500 ms
Database timeout:    1,000 ms
Database retry:      1,000 ms
JSON/response:          50 ms
----------------------------
Worst-case total:    3,050 ms
```

Independent per-client timeouts **do not coordinate**. When multiple tiers slow together, total latency exceeds the deadline many times over.

An illustrative budget allocation:

```text
API hard deadline:                  800 ms
Edge/network/serialization reserve:  80 ms
Business logic reserve:              40 ms
L2 Redis attempt budget:            100 ms
Origin attempt budget:              450 ms
Remaining guard margin:             130 ms
```

Numbers are **illustrative**; measure real p95/p99 and network topology. You do not always need to wait 100 ms before trying the source: you can **bypass L2 when its circuit is open** or use controlled parallel/hedged reads after evaluating load.

### 4.1. Deadline Invariant

```text
requestEndTime = monotonicNow() + hardDeadline
remaining = requestEndTime - monotonicNow()

before any blocking operation:
  if remaining <= safetyMargin: reject or serve valid fallback

for each hop:
  hopBudget <= remaining - responseReserve
```

**Never reset deadlines when moving from Redis to the database or on retries.** A request that spent 500 ms waiting on cache must not automatically get a fresh 800 ms for the source.

### 4.2. Use Monotonic Clocks for In-JVM Wait Times

`System.nanoTime()` measures elapsed intervals suited for remaining budgets; `Instant.now()` is wall-clock time that can jump on NTP/system sync. For deadlines **within the same JVM**, use monotonic elapsed time. When passing deadlines across HTTP services, use a protocol-defined duration/budget accounting for clock skew—never send raw `nanoTime` across machines.

## 5. Queueing Is Part of Latency, Not "Free"

A request taking 800 ms does not mean Redis/DB actually executed for 800 ms:

```text
Waiting in servlet worker queue          100 ms
Waiting for Redis connection              90 ms
Redis network roundtrip                  150 ms
Waiting for DB pool permit               180 ms
SQL execution                             95 ms
JSON mapping/response                     25 ms
-----------------------------------------------
Total                                    640 ms
```

Measuring only `redisTemplate.opsForValue().get` without separating pool wait/network/deserialize misses true saturation. Similarly, a 20 ms SQL query waiting 700 ms on Hikari pool acquisition means **the source request path is still slow** due to pool exhaustion/lock contention/upstream overload.

### 5.1. Little's Law to Estimate Concurrent Work

In relatively steady systems, active tasks obey:

\[
L = \lambda W
\]

Where `L` is average concurrent requests, `λ` is throughput requests/s, and `W` is mean request duration (seconds).

At 2,000 req/s when mean latency rises from 0.05 s to 0.5 s:

```text
Before: L ≈ 2,000 × 0.05 = 100 requests in flight
After:  L ≈ 2,000 × 0.5  = 1,000 requests in flight
```

Assumes throughput holds and the system has not crashed. Under heavy saturation, queues grow unboundedly and steady-state formulas break down directly. Key takeaway: 10× latency drives **10× resource-holding in-flight work**.

### 5.2. Do Not Size Thread Pools Solely from CPU Cores

I/O-bound services may need more concurrent waits than CPU-bound services, yet thread pools cannot grow infinitely: each task consumes stack/memory, context switching, and connection demand. Measure real capacity of **Redis, DB, JVM executors, and downstreams** together; bound by the bottleneck rather than one CPU metric.

## 6. Two-Dimensional Matrix: Slow Cache and Slow Source

| Cache | Source | Viable Options | Risk |
| --- | --- | --- | --- |
| Fast, fresh hit | Slow | Return from cache immediately | Freshness/versions must still hold |
| Fast, miss | Fast | Load source, populate cache if allowed | Cache stampede on simultaneous misses |
| Fast, stale | Slow | Stale fallback within hard budget or fail-closed | Business error if stale past bounds |
| Slow | Fast | Fast cache timeout, bypass/skip cache when unhealthy | Miss flood shifting to source |
| Slow | Slow | Load shedding, bounded work, domain-driven fallback | Cascading saturation on unbounded retries |
| Timeout | Timeout | Fast degraded/error after budget | Cannot fabricate fresh authoritative data |
| Recovering yet cold | Recovering | Quota-bound warm-up, gradual traffic | Thundering herd during recovery |
| Unavailable | Unavailable | Read-only snapshots if valid; commands fail-closed | Staleness grows with elapsed time |

**All states need distinct telemetry.** "Slow source" may be database pool waits, SQL locks, HTTP APIs, or an inner dependency; "slow Redis" may be network, CPU, client GC, read replica lag, or contention.

## 7. Four Explicit Operational Modes

Instead of ad-hoc fallback branches, define a **degradation state machine** driven by measured signals:

```text
NORMAL:
  Cache and source meet deadlines; normal freshness policy.

CACHE_DEGRADED:
  L2 cache latency/errors high; throttle/bypass L2.
  Step up source protection; forbid unbounded mass fallback.

DUAL_DEGRADED:
  Both cache and source slow/saturated.
  Serve stale only for permitted domains; reject the rest fast.

RECOVERING:
  Dependencies show health; step traffic up gradually.
  Warm caches, taper fallbacks, avoid herds and circuit flapping.
```

### 7.1. Do Not Control All Traffic with One Contextless Global Flag

One system-wide Redis circuit breaker helps yet drags unrelated operations down together. For instance, `catalog` Redis GETs may slow due to huge payloads while `session` or `inventory` have distinct requirements. Partition by **dependency, endpoint class, and failure domain** when needed, while avoiding per-raw-key breakers causing unbounded cardinality and complexity.

### 7.2. Transition Conditions and Hysteresis

Flipping `DUAL_DEGRADED` on one p99 spike and back to `NORMAL` on one dip causes **flapping**. Use observation windows, minimum sample counts, asymmetric entry/exit thresholds, cooldowns, and stability tests. Never copy example thresholds here as production defaults.

## 8. Core Point: Do Not Add Extra Load When Losing the Cache

Suppose 5,000 req/s where Redis L2 serves 90% hits on requests missing L1. When slow Redis makes the app skip L2:

```text
5,000 req/s
L1 hit 20% -> 4,000 req/s to L2
Assuming Redis L2 hit 90%:
  Normal source load ~400 req/s

If bypassing Redis completely:
  Source load can rise to ~4,000 req/s
  Roughly 10x increase (simple model)
```

If the database is sized around 600 req/s, **unbounded cache bypass** turns a Redis issue into a database outage. Thus "if Redis fails, call DB directly" is safe only with **source capacity guards, admission/rate limits, timeouts, and degraded policies**.

### 8.1. Load Shedding Is Part of Fault Tolerance

A controlled choice:

```text
Origin max admitted loads = 500/s
Requests with valid stale public catalog -> return stale
Requests without stale -> 503/429 per contract
Critical checkout -> prioritized per business guarantees,
  still never bypassing transaction and DB protections.
```

Never accept work you cannot finish properly just to boast "100% HTTP 200." **Fast rejections** protect surviving components and let recovery happen.

## 9. Caffeine L1: Local Buffer When Both Redis and Source Are Slow

A small in-JVM Caffeine cache can return **hot, right-version, still-valid** snapshots without touching Redis/DB on every request.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<CatalogKey, CatalogSnapshot> catalogL1 =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

`CatalogKey` and `CatalogSnapshot` are immutable domain types to define separately. The 5-minute TTL is **illustrative retention**, not proof a snapshot stays fresh for 5 minutes. If the contract allows 30s fresh and 2-minute stale fallback, read code must check `loadedAt`, `freshUntil`, and `staleUntil` metadata before returning, regardless of Caffeine eviction timing.

### 9.1. What L1 Solves

- Redis latency spikes may spare **L1 fresh hit** requests.
- In some cases, L1 retains stale snapshots **eligible for fallback** even when Redis is unreachable.
- Cuts Redis read QPS and deserialization load under steady traffic.

### 9.2. What L1 Does Not Solve

- Right after pod restarts, **L1 is cold**; when both Redis and DB are slow, no fallback data exists.
- An offline pod misses invalidations; snapshots can go stale past correctness contracts.
- Caffeine holds Java object references; callers mutating DTOs corrupt snapshots for other requests.
- Does not guarantee identical revisions across pods.
- Independent L1 misses across pods still create **N source requests** unless coalesced.

**Never treat `expireAfterAccess` as automatically granting infinite stale rights on public snapshots.** Enforce hard maximum ages when business bounds staleness.

## 10. Redis L2: Detecting Slowness and Separating Network, Server, and Client

Rising Redis GET p99 does not necessarily mean the Redis server process is overloaded. The wait path includes:

```text
Wait for client connection/permit
  -> serialize key
  -> network RTT
  -> Redis command execution
  -> response transfer
  -> deserialize value
  -> optional snapshot/revision validation
```

Analyze at least:

| Bottleneck | Symptom | Investigation Path |
| --- | --- | --- |
| Connection pool/driver queue | High pool wait, low server CPU | Client metrics, connection limits, outstanding commands |
| Slow network/packet loss | High RTT, AZ-specific timeouts | Network latency and placement |
| Redis server CPU | High command duration/p99, high CPU | Slow commands, big keys, Lua/SCAN/KEYS |
| Redis memory pressure | High evictions/fragmentation | `used_memory`, `maxmemory`, policies, key/cardinality |
| Hot key/slot | One shard/node hotter | Hot-key distribution, Redis Cluster slots |
| Large payloads | High bandwidth/deserialization/GC | Value sizes, codec costs, compression trade-offs |
| TLS/client CPU | High JVM CPU/GC pauses | Thread/CPU profilers, TLS overhead |
| Failover/replicas | MOVED/ASK/reconnect spikes, lag | Topology logs, driver retries, promotions |

### 10.1. Never Diagnose Redis with Heavy Commands During Incidents

During outages, running `KEYS *` over huge keyspaces, long `MONITOR` sessions, or scanning everything adds severe load. Prefer existing metrics, bounded sampling, and observability tooling. Any `SCAN`/size sampling must enforce rate/concurrency budgets.

### 10.2. Redis Timeouts Do Not Mean the Key Was Deleted

If `GET` times out after the server processed the request, the application does not know whether data exists. Never immediately write a new null marker to cache to "block loads," turning unknown outcomes into negative caches. Separate **unknown**, **not found**, and **found but stale** in cache adapter APIs.

### 10.3. Do Not Route Everything to Redis Replicas When Primary Slows

Read replicas offload reads yet can lag or hold stale state during failovers; apps with read-your-writes or revision floors must never blindly read replicas just because they are fast. Fallback paths must check data revisions and consistency requirements.

## 11. Slow Data Source: Separating Pools, Locks, Queries, and API Dependencies

A database appearing "slow" despite tuned SQL can stem from:

- HikariCP or another pool exhausting connection permits;
- Long-running transactions holding locks;
- Replica lag, replication conflicts, or failover;
- DB CPU/IO/buffer pool pressure;
- Query plan regressions, missing indexes, high row counts;
- Application thread starvation before SQL even starts;
- Upstream source microservices hitting their own queues/circuit breakers.

### 11.1. Individual Requests Should Not Retry Pool Wait Errors

When the connection pool is full, app-level retries only create **more waiters**, not connection capacity. Return overload early on short deadlines, protect the pool with concurrency caps, and shed upstream traffic.

### 11.2. Curb Query Fan-Out

A product page might load prices, promos, inventory, and recommendations. When every source is slow, 4 sequential calls blow deadlines; unbounded parallel calls also overload. Design:

```text
Critical fields:
  mandatory auth/security info, checkout pricing

Optional fields:
  recommendations, banners, count/comment stats

Policy:
  Optional fields may omit/degrade quickly;
  critical commands never fake current data.
```

For composite pages, secondary blocks can render "updating" states rather than blocking the whole page on recommendations.

## 12. Bounded Stale Fallbacks: Freshness, Retention, and Business Validity

To keep old data usable when both L2 and source are slow, store **snapshots with metadata**:

```json
{
  "keySchemaVersion": 3,
  "tenantId": "tenant-A",
  "dataRevision": 42,
  "sourceCommittedAt": "2026-12-05T03:00:00Z",
  "loadedAt": "2026-12-05T03:00:02Z",
  "freshUntil": "2026-12-05T03:00:32Z",
  "displayStaleUntil": "2026-12-05T03:02:02Z",
  "payload": {"sku":"SKU-42","title":"Example"}
}
```

**Three concepts to separate:**

- **Freshness:** until when is the copy fresh enough for normal serving?
- **Stale fallback budget:** until when may stale copies serve in degraded mode?
- **Physical retention:** how long does the cache provider keep the value? Entries may evict early due to capacity.

If Redis sets TTL to 30 seconds while stale fallback expects 2 minutes, Redis loses the entry after 30 seconds. Use longer retention or a dedicated snapshot store. In Caffeine, long retention does not grant permission to serve entries past business validity.

### 12.1. Validate Exact Scope Before Using Stale

Minimum conditions:

```text
snapshot belongs to the authorized tenant and variant
AND snapshot schema can be decoded
AND snapshot not revoked / deleted by known generation
AND snapshot.revision >= caller.minRevision if required
AND now < snapshot.staleAllowedUntil
AND endpoint policy allows stale in this failure state
```

Public product staleness may be tolerable; stale user permissions, balances, checkout prices, or promo quotas break contracts. **Never let circuit-open flip every endpoint into "serve old cache" mode.**

### 12.2. HTTP Stale Directives Differ from Data Cache Staleness

HTTP `stale-if-error` and `stale-while-revalidate` are response directives for supporting browsers/CDNs/proxies. They do not tell Redis `GET` or Caffeine `Cache.getIfPresent` to serve past expiration. Application data-layer staleness requires explicit logic matching the model above.

### 12.3. When Source Degradation Persists

```text
t0:      fresh snapshot loaded
t0+30s:  fresh window ends
t0+100s: source slow, stale fallback allowed per policy
t0+180s: hard stale budget ends
t0+200s: source still slow
```

At t0+200s, never reset `loadedAt=now` on cache reads to extend indefinitely. Without timely data, return business-appropriate degraded/errors. An API may return pre-approved static content distinct from cached data, yet must **explicitly state it is not live current data**.

## 13. Single-Flight: Coalescing Same-Key Loaders Before Hitting the Source

If Redis times out across the board, thousands of requests for one SKU can hit the database together. *Single-flight* permits **one active load per logical key within a scope**, letting sibling requests wait or fall back.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant F as Single-flight registry
    participant DB as Origin DB
    A->>F: load(K)
    F->>DB: start one load(K)
    B->>F: load(K)
    C->>F: load(K)
    Note over F: B/C join existing flight
    DB-->>F: result revision 42
    F-->>A: result
    F-->>B: result (if deadline)
    F-->>C: result (if deadline)
```

### 13.1. One Pod Is Not the Whole Cluster

With 20 pods each running a local registry, they can still spawn 20 loaders for one key. Cross-pod coalescing can use coordination/distributed locks with owner tokens, TTLs, fencing, crash recovery, and fallbacks—never assuming the very Redis that is slowing down stays reliable as a **lock service**.

### 13.2. Per-Key Single-Flight Does Not Bound Distinct Key Counts

```text
1 key × 10,000 requests -> coalesces to 1 loader/pod
10,000 distinct keys × 1 request -> still 10,000 loaders
```

Therefore pair with **global concurrency limits** and **rate limits** on the origin, plus admission control for long-tail keys.

### 13.3. Never Let Waiters Exhaust Source Permits

Never grant a DB semaphore permit per request only to discover everyone awaits the same future. Proper order:

```text
lookup or create in-flight flight by key
  -> only flight creator obtains one origin-load permit
  -> joined waiters do not each consume origin permit
  -> every waiter has its own deadline
```

If the creator cancels, never kill the shared flight while other waiters still need results; manage future/flight lifecycles cleanly and evict from the registry only once work truly finishes.

## 14. Bulkheads and Bounded Concurrency: Keeping the Source Alive

*Bulkheads* partition resource boundaries so one dependency/endpoint cannot swallow all threads, connections, and queues.

Example:

```text
Redis read concurrent budget:      128 in flight/pod
DB fallback concurrent budget:      24 in flight/pod
Background refresh concurrent:       8 in flight/pod
Load queue max:                     32 tasks/pod
```

Numbers are **illustrative**; tune via load tests and per-pod capacity. Across 20 pods each permitting 24 DB fallback loads, total reaches 480 before other services' traffic. Never mistake 24/pod for a cluster-wide cap.

### 14.1. Bounded Queues Must Have Explicit Full-Queue Policies

```text
Admission:
  if in-flight/queue capacity available -> execute.
  else:
    public read with valid stale -> serve stale;
    optional data -> omit / degrade;
    critical fresh read -> reject/deadline exceeded;
    command -> fail-closed, safe retry policy.
```

Never build unbounded queues just to keep returning 200 longer. Once queue wait exceeds request deadlines, keeping tasks queued is useless.

### 14.2. Bulkheads by Class of Service

Separate catalog read permits from checkout commands. Yet splitting API thread pools **is insufficient** if both share one tiny Hikari pool at the DB: optional traffic still starves critical requests of connections. Analyze the full path and split connection pools/quotas or service boundaries when warranted.

### 14.3. Concurrency Caps Differ from Rate Limits

- **Concurrency cap:** active tasks running at one instant.
- **Rate limit:** tasks starting per unit time.

A 10 ms loader and a 1 s loader share identical concurrency caps yet differ 100× in throughput. Preventing excessive QPS during cache fail-open often requires **both**.

## 15. Separate Circuit Breakers for Cache and Source

Circuit breakers stop calling a consistently slow/failing dependency, giving it time to recover and returning errors/fallbacks faster. States:

```text
CLOSED:    pass through, track latency/errors.
OPEN:      fast-reject, skip calling dependency per policy.
HALF_OPEN: permit limited probes to assess recovery.
```

### 15.1. No Single Circuit Breaker Replaces All Logic

Separate at least:

- **Redis circuit:** should we try reading/writing Redis L2 right now?
- **Origin circuit:** should we call the DB/downstream source right now?
- **Endpoint policy:** when neither works, return stale, partial response, or 503?

```mermaid
flowchart TD
    R["Request misses Caffeine"] --> RC{"Redis circuit?"}
    RC -->|Closed/Half-open permit| RD["Redis read within budget"]
    RC -->|Open| OC{"Origin circuit + admission?"}
    RD -->|Fresh hit| OK["Return fresh"]
    RD -->|Miss/slow/error| OC
    OC -->|Closed & permit| OD["Origin read with deadline"]
    OC -->|Open/overloaded| S{"Safe stale snapshot exists?"}
    OD -->|Fresh| OK
    OD -->|Slow/error| S
    S -->|Yes, domain allows| ST["Serve stale and record reason"]
    S -->|No| RE["Reject/degraded with reason"]
```

**A cache miss is not a Redis circuit failure.** Fast `MISS`es are normal behavior and must not raise Redis failure rates. Conversely, a Redis GET succeeding after 700 ms may count as a *slow call* worth tripping on when budget is 100 ms.

### 15.2. In Half-Open, Never Unleash Full Traffic at Once

If the Redis circuit closes abruptly, 10,000 requests reopening together create a fresh spike. Use bounded probe counts, cooldowns, half-open sampling, and stepped traffic ramps. If errors persist, reopen; prevent flapping from isolated probes.

### 15.3. Open Circuits Are Not Proof Stale Data Is Valid

An OPEN Redis circuit only says "do not wait on Redis." **It grants no permission to serve old data** belonging to another tenant, past hard stale age, revoked, or below required `minRevision`. Fallbacks must pass independent **domain validation**.

### 15.4. Avoid Misusing Circuit Breakers for Database Pools

Circuit breakers detect failures yet cannot fix SQL locks, missing indexes, or pool starvation. Use them to reject early during outages while maintaining bottleneck diagnostics and **recovery probing** so healthy sources never stay locked out permanently.

## 16. Retry Budgets: Retries Must Not Multiply Load When Both Cache and DB Are Slow

A widespread operational mistake is multi-layer retries:

```text
HTTP gateway retries = 2
Service cache client retries = 3
Service origin client retries = 3
ORM/driver retries = 2
```

Total attempts per request grow multiplicatively when layers nest. Even "just one retry" per layer can push past capacity. There is no universal safe default.

### 16.1. Retry Time Model

```text
Attempt 1 cache timeout: 100 ms
Backoff:                  30 ms
Attempt 2 cache timeout: 100 ms
DB attempt:              450 ms
DB retry/backoff:        100 ms
Response overhead:        70 ms
-------------------------------
Total:                   850 ms
```

With an 800 ms request deadline, the second DB retry **must not start** just because the driver permits it. Retries must spend from **the same remaining deadline** and global retry budget.

### 16.2. Retry Only When Idempotent and Likely to Succeed

| Operation | Retry Acceptable? | Conditions |
| --- | --- | --- |
| Redis GET | Possibly, tightly bounded | Deadline/capacity remain; true transient error; no load explosion |
| DB read | Possibly, selectively | Idempotent read, not overloaded/pool-depleted |
| Background catalog refresh | Possibly with backoff/jitter | Must not choke foreground requests |
| Redis SET cache value | Possibly if version-aware/idempotent | Never regress revisions or mis-reset TTLs |
| Reserve inventory/charge payment | Never retry blindly | Idempotency keys + durable outcome/transaction reconciliation |
| Post-commit invalidation | Yes via durable event replay | Idempotent consumers, event ordering/versions |

**A write command timing out does not prove it never ran.** Retrying side-effecting commands needs idempotency, not just a retry annotation.

### 16.3. Jitter and Retry Storms

When a Redis node fails over, dozens of pods retrying at exactly 100 ms trigger a synchronized spike. Exponential backoff with jitter spreads timing out, yet **must not stretch synchronous requests past deadlines**. Confine longer retries to durable-queued background workflows rather than holding user HTTP connections for minutes.

## 17. Cancellation: Expiring Wait Time Does Not Mean Source Loads Stopped

A request timing out while its DB query keeps holding a connection is a hidden source of overload:

```text
t0       Request A starts origin load
t0+250ms Request A hits HTTP deadline, returns 503
t0+900ms DB query keeps running until done without real timeout/cancel
```

If 2,000 requests/s time out at 250 ms while DB work runs 900 ms, actual backend concurrency keeps climbing even though the app "failed fast."

### 17.1. Three Timeouts to Distinguish

1. **Caller wait timeout:** request stops waiting for results.
2. **Client I/O timeout:** HTTP/JDBC/Redis client stops waiting at socket/driver.
3. **Server-side execution/statement timeout:** database or downstream aborts over-budget work.

These may not align or be equally supported across drivers. Calling `Future.cancel(true)` merely tries interrupting the Java thread; **it does not guarantee remote network calls, SQL, or work stopped**.

### 17.2. Hold Permits Until Real Load Completion

If a semaphore permit represents **active DB usage**, never release it right on HTTP waiter timeout if the underlying loader still holds a connection. Bind permit acquisition/release to the **real source task lifecycle**, not frontend abandonment.

### 17.3. Joined Waiters Must Not Cancel Shared Flights

When multiple requests join single-flight:

```text
Request A deadline 200 ms -> times out
Request B deadline 800 ms -> still waiting
Shared loader completes at 400 ms
```

If A calls `orTimeout(200ms)` directly on the **shared `CompletableFuture`**, the shared future fails for everyone, robbing B despite remaining deadline. Wrap **per-waiter views/futures** with independent deadlines so one waiter timing out never aborts work other callers need.

## 18. Hedged Requests and Parallel Fallbacks: Only When Load Is Controlled

One tail-latency trick sends a backup call after a wait threshold (*hedging*) or queries Redis and source in parallel. This cuts p99 when sources are independent with spare capacity, yet when **both Redis and DB are slow from saturation**, hedging multiplies load straight onto overloaded systems.

### 18.1. Prerequisites for Considering Hedging

- Idempotent, side-effect-free requests.
- Measured independent tail latency, not correlated overload.
- Small **hedge request budget** and cluster hard cap.
- Used only when secondary sources retain headroom; disabled in dual-degraded mode.
- Handles response races, cancellations, and version checks.

### 18.2. Never Pick the Faster Response Regardless of Revision

```text
Redis replica returns revision 41 after 20 ms.
DB primary returns revision 42 after 50 ms.
Caller requires minRevision=42.
```

Never return revision 41 just because it "won the race." Hedged reads must still enforce **schema, tenant, revision, and freshness policies**.

### 18.3. In Dual-Degraded Mode, Cut Redundant Work First

When both dependencies are saturated, a safer path is:

```text
short cache budget
  -> bounded origin attempt if permit/deadline remain
  -> domain-policy stale fallback only
  -> fast reject instead of fan-out/cascading retries
```

That is why **load shedding** brings far more stability than "racing every path at all costs."

## 19. Request Prioritization: Never Sacrifice Critical Transactions for Badges/Images

Suppose the database connection pool has little capacity left. On a product page:

- **Critical:** quote checks/order placement, permission decisions.
- **Important reads:** display prices eligible for short staleness.
- **Optional:** recommendation lists, view counts, review badges.

During source saturation, sharing one FIFO queue lets 1,000 recommendation requests starve checkout of connections.

### 19.1. Graceful Degradation by Endpoint

| Request Group | When Both Cache & Source Are Slow | User-Facing Status |
| --- | --- | --- |
| Public catalog read | Valid stale or partial response | `200` with `data-as-of` indicator if policy permits |
| Recommendation widget | Skip/hide widget without blocking main page | Partial page or response clearly omitting optional block |
| Auth/security check | Reject if unverifiable | `401/403` only on confirmed denial, or `503` when auth source unavailable |
| Checkout/stock reserve | Fail-closed if authoritative source cannot confirm | `503`/domain degraded, idempotency for retries |
| Admin read-after-write | Require minimum revision | Explicit unsynced/timeout error per contract, never fake fresh |
| Background warming | Pause/throttle quota | No direct user errors |

**Never return `403` for auth-system connection errors** when you genuinely do not know whether the user is permitted: `403` means confirmed access denial, whereas outages warrant `503` while still **granting no access**.

### 19.2. "Prioritizing Checkout" Does Not Mean Unlimited Resources

Even critical endpoints need **deadlines, bounded concurrency, idempotency, and admission**. Controllably rejecting a portion of transactions beats accepting everything into timeouts, locking up the DB, and stalling recovery.

## 20. Coordinating Cache State and Source with Version/Generation Guards

When both Redis and DB are slow, an old loader can finish after a writer committed new data. A queued source read returning revision 40 can publish to cache after a revision 41 invalidation event.

```mermaid
sequenceDiagram
    participant L as Slow loader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    L->>DB: SELECT K
    DB-->>L: revision 40
    Note over L: Waits in queue/network
    W->>DB: COMMIT revision 41
    W->>C: Invalidate K / revision floor 41
    L->>C: Late PUT revision 40
    Note over C: Unconditional PUT resurrects old data
```

### 20.1. Distinguish Version Types

- `schemaVersion`: value/key serializer representation.
- `dataRevision`: source-issued change order for a record/query snapshot.
- `cacheGeneration/epoch`: cache generation across cutovers/deploys/wide purges.

At publication:

```text
incoming.schema is supported
AND incoming.generation == currentActiveGeneration
AND incoming.dataRevision >= knownRevisionFloor
AND incoming.dataRevision >= currentlyCachedRevision
```

Some systems need stricter checks (e.g., exact current epoch, value CAS). **Never confuse cache load timestamps with data revisions**; a snapshot freshly loaded from a lagging replica can still hold stale data.

### 20.2. Guards Must Be Atomic Under Contention

In Redis, a Lua/CAS flow verifies revisions and writes atomically per key/slot. Two separate roundtrips `GET revision` then `SET value` leave race windows. In Caffeine, use atomic map compute/compare operations. Across pods, local revision checks alone fail if offline pods miss events.

### 20.3. Stale Fallbacks Must Also Pass Version Validation

A public dashboard may serve data revision 40 while real source revision reached 41 unbeknownst to it; that is acceptable eventual staleness if business allows. Yet when a request carries `minRevision=41` from a recent user update, the reader **knows** snapshot 40 is invalid. An OPEN circuit **never** permits dropping `minRevision` just to return 200 fast.

## 21. Java: A Monotonic-Clock Request Deadline

This class illustrates a **shared budget** via `System.nanoTime`, suited for passing inside one JVM:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class RequestDeadline {
    private final long endNanos;

    public RequestDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        if (budget.compareTo(Duration.ofMinutes(10)) > 0) {
            // Optional example guard against huge addition overflow.
            throw new IllegalArgumentException("Budget too large");
        }
        endNanos = System.nanoTime() + budget.toNanos();
    }

    public long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    public boolean hasRoom(Duration reserve) {
        if (reserve.isNegative()) {
            throw new IllegalArgumentException("Negative reserve");
        }
        return remainingNanos() > reserve.toNanos();
    }

    public long timeoutMillisCapped(Duration hopCap) {
        if (hopCap.isNegative() || hopCap.isZero()) {
            return 0;
        }
        long allowed = Math.min(
            remainingNanos(), hopCap.toNanos());
        // Convert to ms, floor to 1ms if budget remains;
        // real deadline enforcement still required at client/driver.
        return allowed <= 0 ? 0 :
            Math.max(1, TimeUnit.NANOSECONDS.toMillis(allowed));
    }
}
```

**Technical note:** this shows structure; the 10-minute cap avoids huge durations rather than acting as a business default. `timeoutMillisCapped` rounds down to milliseconds (minimum 1ms), so HTTP/JDBC clients must still enforce **real** deadlines; never treat it as absolute nanosecond I/O cancellation proof. Across JVMs, **never send raw `System.nanoTime()` to other services**, as values are machine/process-local.

### 21.1. Sharing One Deadline Across Hops

```java
RequestDeadline deadline =
    new RequestDeadline(Duration.ofMillis(800));

long redisMs =
    deadline.timeoutMillisCapped(Duration.ofMillis(100));

// Perform cache attempt with proper timeout, not assuming GET
// stops cleanly at redisMs unless client is configured.

long dbMs =
    deadline.timeoutMillisCapped(Duration.ofMillis(450));

// If remaining is too small to serialize response, shift
// to safe fallback/degraded instead of waiting on DB.
```

In production, subtract **response reserve** before issuing `redisMs`/`dbMs`. If proxies/frontends spent time before the request reached the service, propagated deadline contracts must deduct that elapsed time.

## 22. Java: Deciding Which Stale Values Are Eligible

A pure Java policy easy to unit-test independently of Redis/Caffeine:

```java
import java.time.Instant;
import java.util.Objects;

record CachedSnapshot<T>(
    String tenantId,
    int schemaVersion,
    long dataRevision,
    Instant freshUntil,
    Instant staleUntil,
    T payload
) {
    CachedSnapshot {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(freshUntil);
        Objects.requireNonNull(staleUntil);
        Objects.requireNonNull(payload);
        if (staleUntil.isBefore(freshUntil)) {
            throw new IllegalArgumentException(
                "staleUntil before freshUntil");
        }
    }
}

enum SnapshotDecision {
    FRESH, STALE_ALLOWED, NOT_USABLE
}

final class SnapshotPolicy {
    static <T> SnapshotDecision evaluate(
            CachedSnapshot<T> v,
            String authorizedTenant,
            int requiredSchema,
            long minRevision,
            Instant now,
            boolean domainAllowsStale,
            boolean qualifyingDegradedCondition) {

        if (v == null ||
            !v.tenantId().equals(authorizedTenant) ||
            v.schemaVersion() != requiredSchema ||
            v.dataRevision() < minRevision) {
            return SnapshotDecision.NOT_USABLE;
        }

        if (now.isBefore(v.freshUntil())) {
            return SnapshotDecision.FRESH;
        }

        if (domainAllowsStale &&
            qualifyingDegradedCondition &&
            now.isBefore(v.staleUntil())) {
            return SnapshotDecision.STALE_ALLOWED;
        }
        return SnapshotDecision.NOT_USABLE;
    }
}
```

Here `authorizedTenant` must come from an authenticated principal/session, **never trusting client-supplied tenant strings**. `minRevision` must come from a trusted source or read-your-writes contract. The policy does not yet verify deletion/revocation epochs, object states, or business-specific hard validity (prices/coupons); add those before applying to sensitive data.

### 22.1. Why Separate `qualifyingDegradedCondition`?

If the source is healthy while a value is stale, fetch fresh data instead of immediately serving stale. When `qualifyingDegradedCondition=true`, the app detected a valid degraded condition (e.g., both Redis and source timed out), yet **even that condition cannot override `staleUntil` or `minRevision`**.

### 22.2. Stale Hits Must Be Measured as Stale

Never lump `STALE_ALLOWED` into **fresh cache hits** reporting "99% hit rate." Separate `fresh_hit`, `stale_fallback`, `stale_rejected`, and `source_loaded`. During prolonged degraded modes, stale age approaches hard limits and requests cleanly switch to errors per policy.

## 23. Spring Boot: Separating Orchestration from `@Cacheable`

`@Cacheable` works well for normal lookups/TTLs, yet does not natively orchestrate **100ms cache timeout followed by conditional stale fallback after source timeout**. Complex services should wrap Redis/Caffeine/sources behind **explicit adapters** returning classified outcomes:

```java
// Illustrative interfaces/domain types; not built-in Spring APIs.
interface CacheReadPort<K, V> {
    CacheReadResult<V> tryRead(K key, Duration budget);
}

interface SourceReadPort<K, V> {
    V load(K key, Duration budget);
}

sealed interface CacheReadResult<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(CachedSnapshot<T> value)
    implements CacheReadResult<T> {}

record CacheMiss<T>()
    implements CacheReadResult<T> {}

record CacheUnavailable<T>(String reason)
    implements CacheReadResult<T> {}
```

`CacheUnavailable` **differs from** `CacheMiss`: timeouts are never proof of absent data. `tryRead` and `load` must use real clients configured with **I/O timeouts and bounded concurrency**; accepting `Duration budget` while calling clients with infinite timeouts is a contract bug.

### 23.1. Orchestration Service Pseudocode

```text
readPublicCatalog(authorizedTenant, key, minRevision, requestDeadline):
    cachedCandidate = l1.peek(key)
    if validFresh(cachedCandidate, minRevision):
        return freshResponse(cachedCandidate)

    if redisCircuit.admits() and redisPermitAvailable()
       and deadline.remaining >= redisBudget + responseReserve:
        result = redis.readWithinBudget(key)
        if result is freshValid:
            l1.putVersionAware(result)
            return freshResponse(result)
        if result is staleCandidate:
            cachedCandidate = chooseNewerValidCandidate(
                cachedCandidate, result)
        // Timeout != miss, record separate telemetry.

    if originCircuit.admits() and originPermitAvailable()
       and deadline.remaining >= sourceAttempt + responseReserve:
        try:
            value = singleFlightLoad(key, deadline)
            publishIfNotOlder(key, value)
            return freshResponse(value)
        catch qualifyingTimeoutOrSourceError:
            recordSourceFailure()

    if eligibleStale(cachedCandidate, authorizedTenant, minRevision):
        return degradedStaleResponse(cachedCandidate)

    return 503 Service Unavailable
```

**Pseudocode does not promise every request tries the source when Redis is slow.** Admission/breakers can block immediately if source quotas are exhausted. Nor does it allow stale fallbacks when sources return valid `403/404`, wrong-tenant data, revocations, or under-`minRevision`.

### 23.2. Why Not Put All Logic Inside `CacheErrorHandler`?

Spring Cache `CacheErrorHandler` handles certain cache exceptions, yet knows nothing about:

- How much request deadline latency remains?
- Whether stale data remains domain-valid?
- How much source concurrency budget remains?
- Whether the source query is a pure read or a side-effecting command?
- Whether the user just modified the data requiring a new `minRevision`?

Swallowing cache errors to call repositories can be safe fail-open under light load, yet when **both cache and DB are slow**, it causes **DB load spikes**. Explicit service-layer policies keep control tight.

### 23.3. Spring Proxy Lifecycle

In standard Spring AOP proxy mode, `this.someCachedMethod()` inside the same bean skips `@Cacheable`. Test via Spring-managed beans/proxies and real adapters; never infer behavior from unit tests instantiating objects with `new`.

## 24. Resilience4j/Spring Config: Illustrative, Not Production Defaults

Applications can integrate Resilience4j circuit breakers/bulkheads/time limiters using versions matching Spring Boot. Illustrative **example config**:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      redisRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 150ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 5
      originRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 40
        slowCallRateThreshold: 40
        slowCallDurationThreshold: 500ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 5
  bulkhead:
    instances:
      originRead:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
```

**Never copy these numbers straight into production.** The 150ms Redis slow-call threshold merely illustrates the concept; if request Redis budget is 100ms, adjust accordingly. Schema/property names vary across Resilience4j/Spring Boot versions; verify your dependencies and integration.

### 24.1. Time Limiters and Bulkheads Do Not Handle I/O Timeouts Automatically

A `TimeLimiter`/future timeout may only end **caller waiting**; if drivers/databases keep running, source resources remain pinned. Configure Redis connect/command timeouts, HTTP client timeouts, JDBC query/statement timeouts, and bounded connection pools. Testing with hung simulated servers is mandatory.

### 24.2. Circuit Breaker Metrics Must Capture Slow Successes

If Redis returns valid results taking 600 ms, an exception-only breaker stays CLOSED. Include **slow-call durations** and percentiles in observability; never treat "200 from Redis" as healthy when it burns nearly the entire deadline.

### 24.3. Decorator Ordering Changes Behavior

A pipeline might be:

```text
admission/bulkhead -> circuit breaker -> timeout-bound client -> metrics
```

or another order depending on framework. Verify **when permits are acquired/released**, where breakers record successes/failures, and which waits count inside SLOs. Never stack annotations assuming order does not matter.

## 25. HTTP/API Responses When Proactively Rejecting

When sources cannot serve accurately within deadlines, a semantically clear response beats infinitely hanging requests:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2

{
  "type": "about:blank",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Current data cannot be confirmed within deadline"
}
```

`Retry-After` makes sense only when retrying after that interval is helpful; avoid issuing uniform delays that synchronize client retries. Add client-side jitter and idempotency policies. For **app-enforced rate limits** matching contracts, `429 Too Many Requests` fits; for upstream outages/saturation, `503` communicates service unavailability more clearly. Never reduce HTTP status selection to one rigid rule; honor API contracts and user experience.

### 25.1. Serving Public Stale Without Masking State

For stale-eligible endpoints, return `200` with `dataAsOf`/revision metadata and telemetry. Avoid debug headers leaking raw keys/tenants/coupons. Through CDNs, configure `Cache-Control` carefully so CDNs do not turn **degraded stale responses** into fresh entries outliving hard business ages.

### 25.2. Commands and Idempotency During Incidents

If a checkout request times out, the server may have already committed it. Client retries must send the same idempotency key; servers check authoritative outcomes rather than creating duplicate orders because the first call dropped its reply. Never use `@Cacheable` method caches as durable idempotency ledgers for money/inventory transactions.

## 26. Preventing Thundering Herds During Recovery

When Redis returns after a 5-minute outage, many entries have expired, new pods have cold L1, and the DB just survived a lock storm. Opening all breakers/traffic together hits the source with fresh misses and **crashes it a second time**.

```mermaid
flowchart TD
    A["Redis + DB show recovery signals"] --> B["Bounded half-open probes"]
    B --> C{"Latency/errors below stability thresholds?"}
    C -->|No| D["Hold degraded mode; backoff/cooldown"]
    C -->|Yes| E["Step traffic up / raise permits"]
    E --> F["Warm hot keys at low quota"]
    F --> G["Watch source QPS, queues, and stale age"]
    G --> H{"Stable long enough?"}
    H -->|No| D
    H -->|Yes| I["NORMAL mode; taper stale fallback"]
```

### 26.1. Recovery Is a Phase, Not a Boolean

Never treat `PING Redis = PONG` or fast `SELECT 1` as permission to reopen 100% load. Light health probes prove a simple path works; they do not prove:

- Large-payload Redis hot keys returned to normal p99;
- Database pools are no longer exhausted;
- Slow SQL/locks cleared;
- Replica data revisions caught up;
- Warm-ups will not generate 10,000 writes/s;
- Background tasks/flight registries are clear of stuck queues.

### 26.2. Use Traffic Ramps and Prioritized Warm-Up

Illustrative example:

```text
Half-open: 5 probes / breaker
Phase 1: 10% normal traffic, origin 100 loads/s
Phase 2: 25% after 2 stable minutes
Phase 3: 50% if latency/errors still meet goals
Phase 4: 100% once stable and cache sufficiently warm
```

Thresholds/timings are **not default production runbooks**. During flash sales, even jumping 10% traffic can be too steep; small internal tools need fewer phases. Tune to load tests and SLOs.

### 26.3. Warm-Up Must Not Out-Prioritize User Requests

If the source has only 200 safe QPS left, a 1,000 keys/s preload job starves real users. Warm-ups need quotas, auto-pausing on rising origin p99 or queues, and hot-set selection from existing telemetry **without scanning keyspaces with heavy commands**.

### 26.4. Never Wipe All Stale Data Right at Recovery Start

Approved stale cache acts as fallback safety if recovery stalls. Clearing everything before proving origin stability removes your last safety net if both cache and DB slow down again.

## 27. Capacity Planning: From Normal Load to Cacheless State

A capacity plan must answer: if Redis L2 loses 100% of hits, how much load hits the DB/source API?

Suppose:

```text
Peak API traffic                = 8,000 requests/s
Caffeine L1 hit                 = 40%
Redis L2 hit on L1 misses       = 80%

L1 misses                       = 8,000 × 0.6 = 4,800/s
Normal source loads (simplified)= 4,800 × 0.2 = 960/s
If Redis L2 bypassed            = 4,800/s
Source load amplification       = 5x
```

The simple model ignores single-flight, multiple source calls per request, negative caching, and revalidation; real numbers may be higher or lower. If the source handles only 1,200 loads/s, **shed/admit boundedly** instead of hoping the database survives 4,800/s.

### 27.1. Per-Instance Budgets

With 20 pods and a 1,000 loads/s cluster-wide source budget, assigning 50/s per pod works only when traffic/capacity are fairly uniform without shared critical writers. Maintain headroom and quota coordination where required; never treat "source QPS / pod count" as a hard guarantee under autoscaling/skewed traffic.

### 27.2. Little's Law on Origin Loaders

If database reads average 0.1 s at 500 loads/s:

```text
Expected in-flight DB loads ≈ 500 × 0.1 = 50
```

When latency climbs to 1 s, sustaining 500/s demands ~500 in-flight loads—likely exceeding safe connections. That is why **throttling admission when latency climbs** is necessary instead of raising concurrent connections to force throughput at any cost.

### 27.3. Load Shedding by Criticality

Systems can allocate quotas to:

```text
Order/auth critical source reads     : reserved capacity
Normal catalog reads                 : capped capacity
Recommendations / analytics reads    : low priority
Background refresh / warm-up         : residual capacity
```

Exact quotas must derive from business SLOs and authoritative owners. Crucially, **optional work must never consume the sole resources of critical paths**.

## 28. Adaptive Concurrency: Reacting to Saturation Instead of Fixed Numbers

A fixed 24 loaders/pod semaphore works when the DB is healthy, yet during incidents where DB p99 jumps 10×, 24 slow waiting requests still fuel overload.

*Adaptive concurrency limiting* adjusts admitted work from latency/queue signals—probing higher when healthy and shrinking as congestion starts. Whether adaptive or static, enforce:

1. **Hard ceiling** never exceeding connection/source budgets.
2. **Minimum safe floor** for control probes or eligible critical ops.
3. **Smoothing/hysteresis** to avoid oscillating on small samples.
4. Separate client-side wait from server-side execution latency.
5. Never use adaptive limits to handle correctness (revisions/tenants) instead of domain validation.

### 28.1. Do Not Reduce Every Error to "Lower Concurrency"

If queries fail fast on invalid parameters, lowering origin concurrency makes no sense; on upstream HTTP `429`, honor `Retry-After`/budgets; on network packet loss, cut attempts while fixing infrastructure. Classify signals before tuning.

## 29. When Both Dependencies Slow Down from One Root Cause

Redis and the database can slow together not from two independent faults, but due to:

- A congested AZ/network backbone;
- TLS/certificate rotations triggering CPU and reconnect storms;
- Deployments causing GC pauses;
- Kubernetes node CPU throttling;
- Synchronous tracing/logging slowing all requests;
- Redis and DB calls sharing one executor/connection pool;
- Upstream retry storms.

### 29.1. Source Fallbacks May Not Help

If both Redis and DB sit across the same failing remote AZ network, bypassing Redis to call the DB **crosses the exact same broken link**. Retrying/hedging toward the DB multiplies traffic over the congested path and prolongs the incident.

### 29.2. Dependency Graphs Beat "One Breaker Per Service"

```mermaid
flowchart TD
    G["Gateway"] --> A["Catalog API"]
    G --> B["Checkout API"]
    A --> R["Redis"]
    A --> D["Product DB"]
    B --> R
    B --> D
    R --> N["Shared network / AZ"]
    D --> N
```

When Redis and DB share a failure domain, separate breakers **still help bound work**, yet root-cause analysis must look at shared failure domains rather than claiming "Redis broke because DB broke" from correlation alone.

### 29.3. Health Endpoints Must Not Become a New Outage

A readiness check running Redis GET + DB SELECT can hang alongside slow dependencies; orchestrators keep restarting pods, wiping Caffeine L1 and multiplying misses. Design liveness/readiness properly:

- **Liveness:** is the process alive—avoid arbitrarily killing JVMs over downstream dependencies.
- **Readiness:** can the pod serve expected traffic or should it temporarily leave load balancing; factor in degraded modes.
- **Dependency health:** separate metrics/probes with strict timeouts and rate limits.

Never turn **"slow Redis" into "kill all pods"**, losing local stale snapshots and inflating recovery load.

## 30. Observability: Separating Symptoms, Saturation, and Correctness

A dashboard showing 95% cache hit rate alongside 1.2-second p99 happens because **Redis hits themselves are slow**. Measure across:

| Group | Signals to Measure | Question |
| --- | --- | --- |
| Client | End-to-end p50/p95/p99, timeouts, 503/429 | How long are users waiting? |
| Cache | L1/L2 fresh/stale hits, misses, timeouts, slow calls | Where is the delay? |
| Redis client | Pool waits, in-flight commands, RTT, timeouts, reconnects | Slow before, at, or after Redis? |
| Redis server | CPU, latency, slow ops, memory, evictions, hot slots | Is Redis truly saturated? |
| Origin | QPS, SQL p95/p99, connection pool waits, locks, 5xx | Are cache bypasses overloading the source? |
| Admission | Active load permits, queue depth, rejects | Is capacity protected? |
| Retries | Attempts/original request, retry budgets exhausted | Is amplification occurring? |
| Circuits | OPEN/HALF_OPEN/CLOSED, slow rates, probes | Are breakers flapping? |
| Background | In-flight refreshes, failures, warm-up QPS | Are background tasks stealing source? |
| Correctness | Stale age, revision mismatches, rejected stale, cross-tenant incidents | Are responses still right? |
| Recovery | Cache warm progress, error trends, replica lag | Is recovery stabilizing? |

### 30.1. Additional Metrics to Instrument

```text
cache_read_seconds{tier, region, outcome}
cache_miss_total{region}
cache_timeout_total{tier, region}
origin_load_seconds{operation_class, outcome}
origin_load_rejected_total{reason}
singleflight_waiters{region}
cache_stale_served_total{region, reason}
cache_stale_age_seconds{region}
request_budget_exhausted_total{stage}
retry_attempts_per_request
breaker_state{dependency_class}
cache_version_regression_rejected_total{region}
invalidation_event_lag_seconds{region}
```

These are **suggested metric names**, not emitted automatically by all Micrometer/Redis/Spring versions. Never put raw `sku`, tenant IDs, user IDs, or Redis keys in labels; cardinality explodes and leaks data.

### 30.2. Correlation IDs and Traces Do Not Permit Logging Every Key

A trace should show spans:

```text
HTTP request
  -> L1 lookup
  -> Redis GET / timeout
  -> source admission
  -> DB pool wait
  -> SQL execution
  -> response serialize
```

Record outcomes, durations, and bounded key classes (e.g., `catalog`, `price`) instead of full cache keys containing PII. During p99 incidents, enabling synchronous debug logs on every request worsens latency; use sampling.

### 30.3. Define Degraded-Mode SLIs

Beyond HTTP availability, measure:

```text
fresh_response_rate
stale_allowed_response_rate
stale_rejected_rate
source_attempt_admission_rate
deadline_exceeded_rate
origin_load_amplification
time_to_recover_to_normal
```

An API can return 100% HTTP 200 via stale fallbacks while the origin has been down 30 minutes and staleness scrapes hard limits. **User-visible 200 does not prove recovery**; dashboards must expose source health and copy age.

## 31. Operational Mode Transition Signals: Avoid Uncontrolled Auto-Failovers

Degraded-mode coordination needs just enough clear signals rather than fragile global state machines. Example:

```text
Redis unhealthy signal:
  slow-call-rate above tested threshold
  or cache timeout-rate rising continuously

Origin unhealthy signal:
  DB pool wait p95 rising
  and origin error/slow rate high

DUAL_DEGRADED:
  both cache and origin unhealthy,
  or source admission near exhaustion while cache slow.

Recovery:
  sufficient probe successes,
  queues/backlogs shrinking,
  source capacity steady over observation window,
  cache rebuilds causing no herd.
```

Never copy exact thresholds from lessons; baseline against your traffic/time-of-day. Looking only at Redis p99 when Redis hit rate is tiny can misfire; looking only at DB CPU while pool waits spike from locks misses saturation.

### 31.1. Avoid Relying Solely on Averages

A 30 ms mean latency can mask 1% of requests timing out at 3 seconds, especially at high traffic. Use p95/p99, histogram buckets, and deadline-exceeded counts alongside error rates and concurrency over the same window.

### 31.2. Manual Controls and Rollback Capability

During incidents, authorized roles must be able to:

- Lower origin admission/refresh/warm-up quotas;
- Toggle bounded Redis L2 bypasses;
- Adjust stale policies **strictly within business-approved bounds**;
- Pause optional endpoints/refresh jobs;
- Step recovery traffic up in stages;
- Disable new configs if a canary slows cache/source.

Never offer a "disable all consistency checks" switch to cut latency. Runbook/feature-flag changes need audits, scopes, TTLs/owners, and rollbacks.

## 32. Runbook: First 0–10 Minutes When Both Cache and Source Are Slow

No generic runbook replaces system knowledge, yet a baseline flow is:

### Phase A — Confirm Scope and Impact

1. Check API p95/p99, error rates, in-flight/queues, and affected endpoints.
2. Compare Redis GET latency/timeouts against DB/API source latency/pool waits.
3. Check for sudden traffic shifts, deploys, failovers, key schema changes, or cache evictions.
4. Separate **public read-only**, **personalized**, and **security/checkout commands** to avoid misapplying fallbacks.
5. Note incident start time, dependencies/AZs, canary/feature-flag state.

### Phase B — Stop Retry Loops and Protect the Source

1. Cut **unnecessary retries** at gateways/clients; never raise timeouts across the board.
2. Ensure Redis and origin circuit breakers classify timeouts/slow calls accurately.
3. Cap origin fallback loads with concurrency limits and QPS quotas.
4. Halt non-essential background warm-ups/refreshes; prioritize critical requests.
5. Where valid stale exists, let only business-approved endpoints serve stale.
6. For requests unserviceable properly, return 503/degraded early rather than unbounded queueing.

### Phase C — Locate the Bottleneck

1. Redis: pool waits, RTT, server latency, evictions, big keys, reconnects/failovers.
2. Database: pool waits, locks, slow SQL, CPU/IO, replica lag, connection limits.
3. App: thread/worker saturation, CPU throttling, GC, bounded queues, active retries.
4. Common failure domain: AZ/network, recent deploys, shared executors.
5. Check cancellation: after request timeouts, are SQL queries still running?

### Phase D — Protect Correctness

1. Verify stale fallbacks never exceed `staleUntil` or `minRevision`.
2. Never return private cross-tenant data, revoked permissions, or final checkout prices/stock from old caches.
3. Monitor writes/commits and invalidation lag; ensure zero stale fills resurrecting old revisions.
4. Never `FLUSHALL`/wipe whole caches during outages while safe stale snapshots are still needed.
5. If command paths cannot verify state, fail closed and preserve proper idempotency outcomes.

## 33. Recovery Runbook: From Dual-Degraded Back to Normal

### Phase E — Verify the Source Is Truly Healthy

```text
Sufficient signals:
  Source read p95/p99 and pool waits dropping
  Redis GET/SET p95/p99 and errors dropping
  Retries/queues no longer growing
  Invalidation backlog draining
  Pods not crash-looping on readiness/liveness
  Replica/revision lag within acceptable bounds
```

If a simple health endpoint goes green while DB transactions still time out 80%, recovery has not happened.

### Phase F — Step Load Back Up Gradually

1. Allow bounded-permit circuit-breaker half-open probes.
2. Reopen a slice of representative traffic; watch p95/p99 and source QPS.
3. Warm hot cache entries at a quota below foreground demand.
4. Step up admission carefully, rolling back a step if errors/queues climb.
5. Once new snapshots meet revision/freshness, let stale fallbacks taper naturally rather than wiping caches first.

### Phase G — Verify and Postmortem

```text
Recovery criteria:
  API SLOs hold over an observation window
  Redis, source latency, and queues back to baseline
  Stale-served rate falling
  Zero over-budget staleness or revision regressions
  Invalidation/reconciliation backlogs drained
  Zero new order/permission correctness incidents
```

Post-incident, examine why both tiers slowed together: shared AZ/CPU pools, retry fan-outs, cold-cache deploys, or oversized payloads? Update chaos tests, permits, and dashboards for the actual root cause—not just raising cache TTLs.

## 34. Fault Injection: Testing "Slow Yet Not Down" Failures

The hardest part is simulating **tail latency and queue saturation**, not merely killing Redis or the DB.

### 34.1. Minimum Test Matrix

| Redis L2 | Source | L1 | Expected Outcome |
| --- | --- | --- | --- |
| Fast | Fast | Miss | Fresh result, controlled cache fill |
| Slow 500 ms | Fast | Miss | Drop/timeout L2 per budget, source load stays under permits |
| Fast hit | Slow 2 s | Miss | Return fresh Redis if valid, skip source |
| Slow | Slow | Fresh hit | Return fresh L1, wait on neither L2 nor source |
| Slow | Slow | Valid public stale | Serve stale per policy, never extend infinitely |
| Slow | Slow | Stale past hard age | Reject/degrade, never fake fresh |
| Slow | Slow | No snapshot | Bounded rejection; p99 avoids stacking timeouts |
| Redis outage | Source healthy | Miss | Quota-capped bypass, DB overload avoided |
| Redis recovering | Source recovering | Cold | Traffic ramp, quota-capped warm-up |
| Redis slow | Source slow | Wrong tenant/revision | Never serve wrong-scope/version snapshots |

### 34.2. Test Tooling

Use test network proxies injecting latency/packet drops, Redis failovers in isolated environments, network faults on DB/source APIs, or fake adapters with controllable latency/cancellation. **Never run fault injection directly in production without strict change control, rollbacks, and aligned SLOs.**

### 34.3. Do Not Base Tests Solely on `Thread.sleep`

`Thread.sleep(500)` in unit tests is flaky and slow, simulating neither pool waits nor cancellations. For state policies, use fake clocks/tickers and controlled futures/latches; for integration tests, use real proxies and inspect I/O metrics. When testing deadlines, assert **total elapsed time within tolerances** and source attempt counts rather than exact milliseconds.

## 35. Unit Test: Stale Policies Must Never Cross Boundaries

JUnit 5 example testing `SnapshotPolicy` from Section 22:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class SnapshotPolicyTest {
    private final Instant t0 =
        Instant.parse("2026-12-05T03:00:00Z");

    private final CachedSnapshot<String> entry =
        new CachedSnapshot<>(
            "tenant-A", 3, 42L,
            t0.plusSeconds(30),
            t0.plusSeconds(120),
            "public-catalog");

    @Test
    void freshBeforeSoftDeadline() {
        assertEquals(SnapshotDecision.FRESH,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(20), true, false));
    }

    @Test
    void staleOnlyInApprovedDegradedWindow() {
        assertEquals(SnapshotDecision.STALE_ALLOWED,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(60), true, true));

        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(60), true, false));

        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 42L,
                t0.plusSeconds(121), true, true));
    }

    @Test
    void rejectsDifferentTenantOrInsufficientRevision() {
        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-B", 3, 42L,
                t0.plusSeconds(20), true, true));
        assertEquals(SnapshotDecision.NOT_USABLE,
            SnapshotPolicy.evaluate(entry, "tenant-A", 3, 43L,
                t0.plusSeconds(20), true, true));
    }
}
```

This test proves **pure snapshot classification logic**. It **does not prove real Redis I/O timeouts**, post-failover revision floors, or Spring controller authorization. Those require dedicated integration/fault tests.

### 35.1. Exact Time Boundaries

Per `now.isBefore(freshUntil)`, right at `freshUntil` the entry is no longer fresh. Right at `staleUntil` it is also no longer eligible for stale serving. Test before, at, and after boundaries if this matches domain contracts. Never use random wall-clock time to test boundaries.

### 35.2. Stale Validity Must Not Confuse Null/Negative Caches

If no valid entry exists or the source merely timed out, never construct `CachedSnapshot(payload=null)` pretending "not found." Negative caching requires a **source-confirmed absence marker**, its own TTL, and invalidation on entity creation.

## 36. Concurrency Tests: Single-Flight, Bulkheads, and Cancellation

To prove stampede protection, inspect not just response accuracy but **how many source tasks launched and remain running**.

### 36.1. Testing Many Requests for One Key

```text
Given:
  L1 cache miss and Redis GET timeout.
  Source load for key K held by CountDownLatch.
  Origin bulkhead capacity = 8.

When:
  1,000 requests ask for K concurrently in one pod.

Then:
  Per-key single-flight spawns at most 1 active loader K,
  not 1,000 source calls.
  Waiters honor individual request deadlines.
  Origin semaphore spends 1 permit for the flight, not 1,000.
  Flight registry cleans up whether loader succeeds or fails.
```

Also test `tenant B + same SKU`. When keys isolate by tenant, two flights must be distinct keys never sharing results.

### 36.2. Testing Many Distinct Keys

```text
Given:
  Origin capacity = 8 in-flight loads,
  queue capacity = 16.

When:
  10,000 requests for 10,000 distinct keys arrive together.

Then:
  Running origin loads never exceed 8;
  pending queue never exceeds 16;
  remaining requests receive valid stale or overload responses;
  never spawns 10,000 threads/futures in an unbounded queue.
```

Mocks counting only call-site entries miss real I/O still running past timeouts; integration tests must measure **active backend requests**, connections, and cancellation behavior.

### 36.3. Testing Waiter Timeout Does Not Kill Shared Loaders

```text
Shared flight load(K) completes at 400 ms.
Waiter A deadline 200 ms.
Waiter B deadline 800 ms.

Expected:
  A times out / takes stale fallback per policy.
  B still receives the result at 400 ms.
  Shared future is not completed exceptionally by A's timeout.
  Flight cleans up once; zero permit leaks.
```

### 36.4. Testing Source Task Continues After HTTP Timeout

```text
Given:
  Mock DB statement hangs 3 seconds.
  HTTP request deadline 200 ms.

When:
  Request times out; caller stops waiting.

Then:
  DB/driver query timeout/cancellation stops work within
  a chosen bound; otherwise metrics must expose still-active
  DB work and unreleased permits.
```

**If `Future.cancel(true)` runs while the backend keeps running 3 seconds**, tests must flag the system as insufficiently protected. Request-layer limits do not replace server-side limits.

## 37. Game Day: Simulating Multi-Tier Correlated Degradation

A drill can run in staging against real Redis, source DB, and Spring instances under isolated traffic.

### 37.1. Normal Baseline Phase

```text
t0:
  4,000 req/s (simulated)
  Caffeine L1 hit 40%
  Redis L2 hit 80% on L1 misses
  Origin load within limits
  API p99 meets SLO
```

Record baselines: p50/p95/p99, hits/misses, Redis timeouts, DB QPS, pool waits, in-flight, stale ages, circuit states, retry attempts, memory.

### 37.2. Redis Latency Injection Phase

```text
t1: Inject 300–500 ms Redis roundtrip delay
```

Expected:

1. Redis calls cap within budget instead of making every request wait 500 ms when budget is lower.
2. Redis circuit detects slow calls/timeouts after sufficient samples, opening controllably.
3. Origin fallback QPS rises yet **stays within budget**.
4. Cached L1 fresh hits stay fast.
5. Queues/threads/connections do not grow infinitely.

### 37.3. Source Latency Injection Phase

```text
t2: Inject DB pool wait or slow SELECT 500–900 ms
```

Expected:

- Source admits only loads allowed by admission/bulkheads.
- Public catalog with valid stale snapshots returns fast (with metadata).
- Reads lacking stale copies reject/degrade within deadlines.
- Checkout/permissions never bypass authoritative checks.
- No retry storms when both dependencies degrade.
- Zero unbounded pending queues or thread leaks.

### 37.4. Recovery Phase

```text
t3: Remove Redis latency.
t4: Remove DB latency.
t5: Restore traffic gradually.
```

Expected:

1. Redis/source half-open probes stay bounded.
2. Warm-up never steals permits from critical foreground requests.
3. Origin QPS never spikes past safe bounds due to cold caches.
4. Zero stale served past hard age or below `minRevision`.
5. Stale usage falls, fresh cache rates climb, and p99/queues return to baseline.

### 37.5. Drill Failure Criteria

```text
FAIL if:
  Checkout finalized from unverified cache data;
  Cross-tenant snapshot returned;
  Cache stale age exceeded hard budget;
  Active DB requests exceeded limits long due to poor cancellation;
  Retry amplification pushed source load past safe levels;
  Circuit stayed OPEN forever with no recovery probes;
  Queues or flight registries grew unboundedly;
  Recovery traffic triggered a second collapse.
```

Never report PASS merely because "the API kept returning 200" while the source failed; that may mask stale fallbacks hiding correctness and recovery flaws.

## 38. Practice Scenario: Cache and Database Slow Together Due to One Congested AZ

### 38.1. Hypothetical Context

A catalog read API runs 16 Spring pods across two AZs:

```text
Peak traffic:                 6,000 req/s
API deadline:                 700 ms
L1 Caffeine hit:              35%
Redis L2 hit:                 85% on L1 misses
Origin database:              1,000 safe loads/s (assumed)

Incident:
  One AZ suffers +300 ms network RTT.
  Both Redis and DB are accessed across the degraded AZ.
  Gateway retries are on, risking traffic multiplication.
```

Numbers are **problem illustrations**, not forecasts for real Redis or databases.

### 38.2. Why "Skip Redis, Call DB" Fails

```text
6,000 req/s
L1 misses = 6,000 × 0.65 = 3,900/s
Normal source load ≈ 3,900 × 0.15 = 585/s
Full Redis L2 bypass = 3,900 source loads/s
Amplification ≈ 6.7x over normal
```

If gateway retries double incoming traffic before reaching the service, source attempts climb **higher still**, against only 1,000/s safe DB capacity. The result is DB overload, pool exhaustion, timeouts, and retry loops.

### 38.3. Proposed Solution

```mermaid
flowchart LR
    U["Gateway: retry budget & deadlines"] --> API["Spring API"]
    API --> L1["Caffeine fresh/stale snapshots"]
    API --> RC["Redis budget + circuit/bulkhead"]
    RC --> R["Redis L2"]
    RC --> OC["Origin budget + circuit/bulkhead"]
    OC --> DB["DB Source"]
    API --> F["Domain-safe fallback / 503"]
    API --> T["Metrics + incident state"]
```

In this design:

1. Gateway **throttles retries** once servers signal overload; never blindly multiplies traffic.
2. Spring enforces the 700 ms request deadline, reserving response serialization time.
3. Redis enforces a shorter budget and circuit breaker classifying slow calls, never treating misses as failures.
4. Origin enforces a cluster-wide quota below safe capacity, shared/coordinated across pods.
5. Public catalog entries with valid older L1 snapshots may serve stale within hard age; `minRevision`/tenant/schema must still match.
6. Without snapshots and with source quota exhausted, return 503 early with jittered retry guidance.
7. Once the AZ recovers, step traffic up gradually and warm hot keys without wiping the entire cache.

### 38.4. What If the API Were Checkout Instead of Catalog?

Keep the same time/load protections, yet **never return stale prices/quotas/stock to finalize transactions**. When unable to confirm quotes or reserve stock accurately, return errors/deferrals with idempotency and fitting UX. **Latency SLOs never override money/inventory invariants.**

### 38.5. Success Criteria

| Criterion | Required Standard |
| --- | --- |
| API p99 | Within approved degraded SLO, no unbounded timeout hangs |
| Origin load | Never exceeds safe QPS/concurrency budgets |
| Retry amplification | Bounded and metered |
| Cache stale age | Never exceeds business hard age |
| Cross-tenant/revision violations | Zero |
| Command correctness | Never finalized without authoritative source |
| Recovery | Zero repeat DB/Redis overload from cold-cache herds |

Never turn hypothetical numbers into production pass thresholds; record true SLOs per endpoint and tier.

## 39. Common Misconceptions When Handling Dual-Slow-Path

| Misconception | Accurate Understanding |
| --- | --- |
| "Cache timeout means cache miss." | Timeouts mean unknown; the key may exist. |
| "Redis is slow, so call DB directly." | Bypassing L2 multiplies DB load; source admission is mandatory. |
| "Redis and DB haven't disconnected, so degraded mode isn't needed." | Latency/queue saturation still breaks deadlines. |
| "Raise timeouts so the system can recover." | Longer timeouts hold resources longer, inflate in-flight, and worsen overload. |
| "500ms timeouts per tier won't hurt an 800ms API deadline." | Stacked timeouts and retries blow past the deadline. |
| "Circuit breakers decide whether stale can be served." | Domain, tenant, revision, and hard validity decide. |
| "200 cache hit means system is healthy." | Redis hits may be super slow, stale, or wrong-version. |
| "Caffeine L1 syncs across all pods." | L1 is per-JVM state; needs invalidation/version guards. |
| "Shared Redis L2 is strongly consistent with DB." | Replication/invalidation/outboxes incur lag and failover risks. |
| "Cache TTL=30s guarantees 2-minute stale fallback." | Entries may evict at 30s; retention differs from freshness. |
| "`@Cacheable` comes with breakers, SWR, and source quotas." | No; requires adapters/policies/provider integration. |
| "Per-pod single-flight means one DB load cluster-wide." | Registries are pod-local; multiple keys/pods still spawn multiple loads. |
| "Joining one future costs one origin permit per waiter." | Permits belong to underlying loaders, not individual waiters. |
| "Retrying GET is harmless because it's idempotent." | Still multiplies load and worsens tail latency during overloads. |
| "`Future.cancel(true)` stops remote DB SQL immediately." | Does not guarantee remote I/O stops; driver/statement timeouts required. |
| "Waiter A expired, so B's shared future should time out too." | Each waiter keeps its own deadline without killing the shared flight. |
| "Hedging always improves p99." | When sources share saturation, hedging worsens overload. |
| "Once breakers trip, no stepped recovery is needed." | Half-open/recovery ramps must be controlled to prevent herds and flapping. |
| "Green Redis PING means cache is healthy." | PING tests neither full value reads, deserialization, hot shards, nor queues under load. |
| "Fail liveness when Redis slows to restart JVMs." | Wipes L1 and multiplies misses; readiness/liveness need proper semantics. |
| "Adding Redis replicas solves freshness." | Replicas lag; enforce `minRevision`/consistency explicitly. |
| "Clear caches during outages to get fresh data." | Clearing deletes stale fallbacks and triggers cold-cache storms. |
| "Stale 200 means users have current data." | Requires `data-as-of`, hard stale policies, and correctness guards. |
| "Returning 403 on auth timeouts makes sense." | Never fake verified access denial; fail-closed with 503 as appropriate. |
| "All requests deserve equal priority." | Optional work can starve critical paths of permits/connections. |
| "Reopening 100% traffic on Redis PONG is recovery." | Requires half-open probes, quota-capped warm-up, and source QPS/p99 checks. |
| "Detailed per-key metric labels are always better." | Raw keys/users/SKUs explode cardinality and leak data. |
| "Cache holds a lower revision yet is fast, so return it." | If callers require higher `minRevision`, reject it. |
| "One `@Transactional` makes Redis and DB one commit." | DB/cache transactions are rarely cross-system atomic; use outboxes/fencing. |

## 40. Self-Check Questions

**Q1.** Why do systems still need fault-tolerant modes when cache and database are both "alive"?

**Q2.** How does a cache miss differ from a cache timeout?

**Q3.** For an 800ms API deadline, do a 500ms Redis timeout and 700ms DB timeout guarantee meeting the deadline?

**Q4.** Why should intra-JVM deadlines use monotonic clocks?

**Q5.** What does Little's Law explain when p99/mean latency rises?

**Q6.** Redis L2 hit rate is high yet Redis GET p99 hits 500ms. Can we declare the cache healthy?

**Q7.** Why must Redis timeouts never be cached as `NOT_FOUND`?

**Q8.** How can Caffeine L1 help when Redis is slow, and what is its biggest limitation?

**Q9.** State three conditions that must pass before returning a stale snapshot.

**Q10.** If a stale snapshot has revision 42 while the caller requires `minRevision=43`, does an OPEN circuit allow returning 42?

**Q11.** A source DB safely handles 600 loads/s; cached baseline sends 200/s, while bypassing cache sends 2,000/s. What must be done?

**Q12.** Does single-flight guarantee only one source load across all pods for the same key?

**Q13.** When 10,000 requests ask for 10,000 unique keys, does per-key single-flight cut load to 1?

**Q14.** Why is combining a concurrency limit and a rate limit better than using just one?

**Q15.** Should a Redis circuit count fast cache misses as failures? What about slow hits?

**Q16.** Why can two-tier retries cause a retry storm in dual-degraded mode?

**Q17.** Does `Future.cancel(true)` reliably stop remote SQL?

**Q18.** Waiter A times out in a shared flight while B still waits. What must not happen?

**Q19.** When do hedged requests make the system worse?

**Q20.** Why should optional recommendations never exhaust checkout's DB permits?

**Q21.** A revision 41 loader reaches Redis after a writer committed revision 42. What mechanism is needed?

**Q22.** If physical Redis TTL is 30s while business permits stale fallbacks up to 2 minutes, will snapshots remain at 60s?

**Q23.** Does a successful Redis `PING` prove all cache regions are healthy?

**Q24.** Why can restarting all pods when Redis slows make an incident worse?

**Q25.** During recovery, why must cache warm-up keep its own quota?

**Q26.** If a dashboard shows only HTTP 200 rates, what crucial info is missing under stale-if-error?

**Q27.** When DB connection pool waits are high, does immediately retrying SQL help or hurt?

**Q28.** A checkout request times out without knowing whether the order committed; what does safe retrying require?

**Q29.** Why are 429 and 503 not completely interchangeable?

**Q30.** When Redis and DB share a congested remote AZ, will parallel fallbacks definitely lower latency?

### Suggested Answers

1. Latency and queue saturation make APIs miss deadlines and tie up threads/connections before dependencies go down.
2. Miss confirms absence in cache; timeout is unknown—never infer not-found.
3. No; stacked timeouts plus overhead exceed 800ms; a shared request deadline is required.
4. Monotonic clocks measure steady elapsed durations across wall-clock jumps; never pass raw `nanoTime` across hosts.
5. Under steady throughput, concurrent work ~ throughput × latency; higher latency drives higher in-flight work and saturation.
6. No; inspect timeouts/slow-call rates, pool waits, deserialization, and end-to-end p99.
7. Infrastructure errors do not prove absence; negative caches need confirmed absence.
8. Eligible fresh/stale L1 entries skip Redis; limits are cold pods, memory, invalidations, and cross-pod inconsistency.
9. Matching tenant/variant, valid schema, sufficient revision, before `staleUntil`, endpoint permits staleness, and no revocation.
10. No; load a sufficiently fresh source copy or return degraded/timeout per contract.
11. Cap source admissions below capacity, serve valid stale/partial responses, or reject early—never unbounded bypass.
12. No; registries are pod-local; cross-pod coalescing needs coordination or accepting bounded multi-pod loads.
13. No, distinct keys still spawn distinct loads; global concurrency/rate/queue bounds are required.
14. Concurrency caps simultaneous jobs while rate caps starts/second; changing loader speeds alters throughput otherwise.
15. Fast misses are not errors; slow hits may count as slow calls past latency thresholds.
16. Gateway/Redis/DB all retrying multiplies attempts and pins resources past deadlines.
17. No; configure client I/O and DB statement/server timeouts, verifying real backend behavior.
18. Never fail the shared future serving B just because A hit its deadline.
19. When sources share saturation or lack spare headroom, backup calls merely add load.
20. Optional work can starve critical paths of connections/permits; enforce priority classes.
21. Revision/generation fences and atomic publish-if-not-older—never unconditional PUTs.
22. Unlikely; Redis may have expired the key; physical retention must be sized separately from freshness.
23. No, PING checks only simple connectivity, revealing nothing about payloads, hot shards, or latency tails.
24. Wipes L1 snapshots, forces cold caches, and spikes source loads; readiness/liveness must fit actual roles.
25. Warm-ups can compete with live user requests; keep them bounded, pausable, and tied to source headroom.
26. Missing origin errors/timeouts, stale-served counts/ages, revision mismatches, and recovery progress.
27. Usually hurts when pools are saturated; use admission, inspect locks/SQL, and enforce retry budgets.
28. Idempotency keys and authoritative outcome/ledger lookups to avoid creating orders/charges twice.
29. `429` signals client rate limiting; `503` signals temporary service unavailability, per API contract.
30. No; sharing a failure domain means parallel/hedged calls add load onto network/DB congestion.

## 41. Production Checklist When Both Cache and Source Are Slow

### 41.1. Business Contracts and Freshness

- [ ] Every endpoint defines clear latency SLOs, hard deadlines, and response reserves.
- [ ] Endpoints are classified into **public reads**, **private reads**, **authorization/security**, **checkout/commands**, and optional workloads.
- [ ] Table defines which data allows staleness, max stale age, and where fail-closed is mandatory.
- [ ] Stale entries carry valid schema/tenant/revision/`freshUntil`/`staleUntil`; never treat Redis TTL as business validity.
- [ ] Never serve stale when callers require higher `minRevision`, known revocations exist, or outside permission scope.
- [ ] Never finalize transactions using cached prices/stock/coupon quotas when authoritative sources cannot verify.
- [ ] Never turn cache timeouts or source timeouts into `NOT_FOUND` negative caches.
- [ ] Mechanisms exist to communicate `dataAsOf` or degraded status appropriately on public responses.

### 41.2. Deadlines and I/O

- [ ] A **shared** request deadline spans Redis/source instead of summing timeouts past SLOs.
- [ ] Permit/queue/connection-pool waits are deducted from the total deadline.
- [ ] Redis connect/command timeouts, HTTP client timeouts, and DB statement/query timeouts are configured at drivers/servers where possible.
- [ ] On caller timeouts, verified underlying I/O/SQL actually stops; never cancel `Future` and release permits prematurely while work runs.
- [ ] Shared flights are never aborted by one waiter timing out; each waiter keeps an independent deadline.
- [ ] Retries have budgets, backoff/jitter, no multi-layer attempt multiplication, and no retrying non-idempotent commands.

### 41.3. Protecting Source Capacity

- [ ] Redis and origin maintain independent circuit breakers/slow-call policies where needed, never counting fast misses as failures.
- [ ] Origin loads enforce concurrency caps, QPS caps, bounded queues, and active saturation rejections.
- [ ] Limits are sized **cluster-wide**, not just per-pod, accounting for sibling services and warm-ups.
- [ ] Per-key single-flight handles hot keys while still bounding wide distinct keys.
- [ ] Optional workloads and background refreshes never starve critical operations of connections/permits.
- [ ] Hedged/parallel reads run only with spare capacity and correctness/version guards.
- [ ] Never arbitrarily inflate thread pools, connection pools, or timeouts once both Redis and DB are saturated.
- [ ] Caffeine L1 uses size bounds, immutable snapshots, valid invalidations/generations, and zero infinite staleness.

### 41.4. Consistency and Data Safety

- [ ] Cache keys include full tenant/locale/authorization-dependent scopes; never leak sensitive info in keys/logs.
- [ ] Cache envelopes carry `schemaVersion`, `dataRevision`/generations when required by business logic.
- [ ] Cache publishing blocks late loader results via conditional comparisons/fences.
- [ ] DB updates/invalidations use after-commit/outboxes/replays when events must not be lost.
- [ ] Redis replicas/failovers are tested for lag and floor-state recovery.
- [ ] Circuit-open/fallbacks **never** bypass authorization, quotas, checkout validation, or atomic inventory holds.
- [ ] Command idempotency ledgers persist across retry windows instead of relying on method caches.

### 41.5. Observability and Alerting

- [ ] Measure end-to-end p50/p95/p99, deadline exceeded, 503/429, and client retry rates.
- [ ] Measure Redis hits/misses/timeouts/slow calls, client pool waits, and server latency/memory/evictions.
- [ ] Measure origin QPS, SQL p95/p99, DB pool waits/locks, and source errors.
- [ ] Measure active in-flight permits, queue depths, admission rejects, and single-flight waiter counts.
- [ ] Measure breaker states/half-open probes, retry amplification, and background refresh loads.
- [ ] Measure stale-served counts/ages, stale rejects, revision mismatches, and invalidation event lag.
- [ ] Metrics omit raw keys/SKUs/user IDs from labels; tracing uses appropriate sampling.
- [ ] Dashboards separate genuine source recovery from HTTP 200 metrics masked by stale fallbacks.

### 41.6. Drills and Recovery

- [ ] Fault tests cover 300–500ms slow Redis, **not only Redis completely down**.
- [ ] Fault tests cover DB connection pool waits/slow SQL in the same window.
- [ ] Tests cover exhausted request deadlines, exhausted source permits, and absent stale copies.
- [ ] Tests cover valid/expired/wrong-tenant/wrong-revision stale data, including exact clock boundaries.
- [ ] Load tests cover 1 hot key and 10,000 distinct keys, verifying bounded concurrency/queues.
- [ ] Tests verify waiter timeouts never kill shared flights and real I/O stops per policy.
- [ ] Drills cover Redis/DB recovery, cold cache starts, half-open traffic, and quota-capped warm-ups.
- [ ] Liveness/readiness never trigger restart loops wiping Caffeine snapshots during outages.
- [ ] Runbooks name owners, mode-switch criteria, feature-flag rollbacks, and postmortems.
- [ ] Recovery verifies **freshness + source latency + capacity + correctness**, not merely green health probes.

## 42. Summary: System Stability Is Managing Unfinished Work

When **both cache and source are slow**, fault tolerance never comes from one timeout, one circuit breaker, or one `@Cacheable` annotation. It comes from coordinating three invariants:

1. **Time:** every request shares one deadline, each hop spends only from remaining budget, and real I/O enforces matching timeouts/cancellations.
2. **Load:** every source enforces bounded concurrency, rate quotas, and bounded queues; single-flight stops duplicate hot-key loaders while load shedding refuses unfinishable work.
3. **Correctness:** stale fallbacks apply strictly within permitted domains, matching tenant/schema/revision and within hard stale age; mutating commands never finalize on unverified snapshots.

```mermaid
flowchart TD
    A["Request + request deadline"] --> B{"Fresh L1 hit exists?"}
    B -->|Yes| OK["Return fresh"]
    B -->|No| C{"Redis L2 has circuit/permit/budget?"}
    C -->|Yes| D["Bounded Redis attempt"]
    D -->|Fresh hit| OK
    D -->|Miss/slow| E{"Origin has admission & deadline?"}
    C -->|No| E
    E -->|Yes| F["Single-flight + bounded origin load"]
    F -->|Fresh| G["Version-safe publish + return"]
    F -->|Error/slow| S{"Domain-valid stale exists?"}
    E -->|No| S
    S -->|Yes| T["Return stale within hard budget + telemetry"]
    S -->|No| R["Fast reject/degrade; protect system"]
    G --> M["Observability + recovery control"]
    T --> M
    R --> M
```

**Core takeaway:** In the **DATA_CACHING** module, caches must cut latency and source load when healthy, yet when both Redis and the database/source API slow down, the objective shifts to **protecting recovery capacity and preserving contract-accurate data**. Never open unbounded retries, never drop source limits when bypassing caches, never reset stale ages to fake HTTP 200, and never restart pods en masse over slow dependencies. A reliable operating system knows how to **reply fast on valid data, probe the source within budget, serve bounded stale, reject on time, and ramp traffic back gradually**. Only once these decisions are verified via fault/load tests, measuring latency alongside saturation and maintaining data correctness, is a fault-tolerance plan truly complete.
