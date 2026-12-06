# Choosing to Fail Open to Source or Reject When Cache Fails

> **Module:** DATA_CACHING · **Chapter:** Fault Tolerance

A course lookup API runs on 12 Spring Boot instances. Each JVM has Caffeine L1, Redis serves as the shared L2 cache, and PostgreSQL is the data source. Normally Redis keeps API p95 under 30 ms. One evening, the Redis Cluster begins timing out. The development team wants a simple fix: **"If Redis fails, read straight from the database."** Minutes later, the PostgreSQL connection pool exhausts as all instances bypass the cache simultaneously. Another team proposes the opposite: **"If Redis fails, return HTTP 503 for everything."** This prevents database overload, yet causes even public catalog reads to fail while the database is still healthy.

Both reactions can be right in **some** situations and dangerous in others. Fault-tolerance decisions must start from **business contracts and source capacity**, not merely from Redis connection status.

In the **DATA_CACHING** module, the goal is to design caches to reduce latency and data-source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, cache stampede prevention, and distributed caching with Caffeine, Redis, and Spring Cache, then measuring operational effectiveness. This lesson focuses on deciding whether to **proceed to the source (cache bypass/fail-open at the optimization layer)** or **reject/degrade requests (fail-closed at the guarantee layer)** when the cache fails, combining circuit breakers, bulkheads, deadlines, risk-based fallbacks, and multi-instance cache-loss testing.

## 1. Learning Outcomes

After this lesson, you can:

1. Accurately explain **cache fail-open** and **fail-closed** per operation and distinguish them from security fail-open.
2. Classify **GET**, **PUT**, **EVICT**, **CLEAR** errors, timeouts, serializer errors, and normal cache misses.
3. Choose fallbacks using **sensitivity level**, **consistency requirements**, **freshness**, **source capacity**, and **latency budgets**.
4. Prove why bypassing Redis cannot turn all traffic into database queries by default.
5. Design **timeouts, circuit breakers, bulkheads, single-flight, bounded queues, and load shedding** on the fallback path.
6. Use stale-if-error/last-known-good only when business permits and without extending the hard freshness deadline.
7. Avoid serving revoked access permissions, overly stale replica reads, or stale caches after invalidation errors.
8. Implement per-operation policies for GET/PUT/EVICT via Spring `CacheErrorHandler` or an explicit cache-aside service.
9. Distinguish Redis acting as an optional cache from Redis holding **sessions, rate limits, coordination**, or state that cannot be reconstructed immediately.
10. Build a multi-JVM fault-test matrix, monitor DB QPS/p99, canary/rollback procedures, and runbooks for Redis incidents.

## 2. Two Terms That Must Be Defined by Layer

### 2.1. Cache Fail-Open: Bypassing the Acceleration Layer

~~~text
Request -> cache GET -> timeout / unavailable
                        |
                        v
                   Bypass cache
                        |
                        v
              Check permissions as usual
                        |
                        v
            Load authoritative data source
                        |
                        v
             Return result if source valid
~~~

**Cache fail-open** here means **not letting an optional cache layer block every request**, instead letting requests reach the source. It does **not** mean bypassing authentication, authorization, version validation, rate limits, or payment rules.

### 2.2. Fail-Closed: Rejecting or Not Serving Unverified Data

~~~text
Request -> cache error
              |
              v
      Cannot prove data/permissions are fresh enough
       or source has no remaining load budget
              |
              v
      Return controlled error / reject operation
~~~

**Fail-closed** is appropriate when continuing would corrupt data, bypass permissions, violate consistency contracts, or break the source system. Concrete behavior may be HTTP 503/429/409 depending on the cause and API contract; **do not default everything to 503**.

### 2.3. Cache Fail-Open Differs from Authorization Fail-Open

Correct example:

~~~text
Redis storing public metadata times out.
-> Bypass Redis.
-> Read PostgreSQL and still check all required application conditions.
-> Return public metadata if the source is available.
~~~

Severely wrong example:

~~~text
Redis storing permission decisions times out.
-> Default to assuming user has permission, return private information.
~~~

In the second example, the system **failed open on security**, not merely skipped the cache. If permissions cannot be verified from another authority, access must not be granted just because the cache failed.

### 2.4. "Fallback" Is Business Behavior, Not a Catch Block

A valid fallback must answer:

- Fallback from **which error** and at **which operation**?
- Is the next source **fresh enough / properly scoped**?
- Are there **timeouts, concurrency budgets, retry budgets**?
- If the source also fails, is a **stale value** allowed?
- If no safe option exists, what error is returned and which metric tracks it?

Do not use a `catch (Exception ex) { return null; }` and treat every incident as a cache miss.

## 3. The Big Picture: Cache Is a Conditional Optimization Layer

~~~mermaid
flowchart TD
    A["API request"] --> Auth["Authenticate / authorize"]
    Auth --> Mode{"Required consistency / privacy?"}
    Mode -->|"Strong read / sensitive rule"| SourceGate["Authoritative source gate"]
    Mode -->|"Eligible for cache"| L1["Caffeine L1 GET"]
    L1 --> L1Hit{"Valid hit?"}
    L1Hit -->|"Yes"| Ret["Return authorized result"]
    L1Hit -->|"No"| L2["Redis L2 GET"]
    L2 --> RedisResult{"L2 outcome"}
    RedisResult -->|"HIT and valid"| Ret
    RedisResult -->|"MISS"| SourceGate
    RedisResult -->|"ERROR"| Policy{"Fallback permitted and budget left?"}
    Policy -->|"Yes"| SourceGate
    Policy -->|"No"| Reject["Controlled rejection/degrade"]
    SourceGate --> Budget{"Source available, deadline left?"}
    Budget -->|"Yes"| Load["Read source with required freshness"]
    Budget -->|"No"| Reject
    Load --> Verify{"Result fresh enough / right permissions?"}
    Verify -->|"Yes"| Ret
    Verify -->|"No"| Reject
~~~

The diagram is a **read** model; it does not include all PUT/EVICT paths. An important detail: **returning a value from the source does not mean you should write it back to a failing Redis**, and **a cache GET error is not a successful cache MISS**. You may still return a response, but you must record cache unavailability and enforce source protection.

### 3.1. What Is the Source?

The source can be a PostgreSQL primary, a read replica that has reached a watermark, another service, a search index, or a configuration authority. Just because something is "not Redis" does not make it the source of truth; a lagging search index may also be an eventual replica.

### 3.2. Do Not Create an Accidental "Cache Authority"

If an application's data exists only in Redis with no authoritative store or rebuild protocol, Redis is **not merely an optional cache that can be skipped**. Failing open to the source makes no sense because no equivalent source exists.

## 4. Cache MISS and Cache ERROR Are Two Different Outcomes

~~~text
HIT_VALID: cache has value and all acceptance conditions hold.
MISS: cache is working but has no matching entry.
EXPIRED: cache has/had entry but past freshness deadline.
ERROR_TIMEOUT: no reliable answer within allowed time.
ERROR_CONNECTION: cannot connect to cache/provider.
ERROR_DECODE: bytes exist but cannot decode into valid DTO.
ERROR_UNCERTAIN_WRITE: PUT/DEL command timed out, unknown if applied.
~~~

If a Redis GET times out, you do not know whether the key is absent or the network failed; recording a "miss" metric skews the hit ratio and hides outages. With PUT/DEL timeouts, there is also an **uncertain outcome**: the server may have executed the command while the client never received the reply.

### 4.1. Classifying Outcomes in the Cache Adapter API

~~~java
sealed interface CacheRead<T>
    permits CacheHit, CacheMiss, CacheUnavailable {}

record CacheHit<T>(T value) implements CacheRead<T> {}
record CacheMiss<T>() implements CacheRead<T> {}
record CacheUnavailable<T>(
    String reason, boolean retryable) implements CacheRead<T> {}
~~~

This is an illustrative Java 17+ model. Do not return a single `Optional.empty()` for **both MISS and Redis timeout** if the use case needs to distinguish them, such as for metrics and triggering bulkheads.

### 4.2. Decode Errors Can Be Corruption or Schema Mismatch

A Redis JSON v3 entry encountered by new code expecting schema v4 can throw an exception. It can be treated as an **unusable cache value** and go to the source, but decode failures must be recorded, compatibility fixed, and the bad entry evicted only with clear scope/permission. Do not wipe caches en masse for one faulty key, and do not swallow source-encoding bugs as if the cache were broken.

## 5. Cache READ, WRITE, EVICT, and CLEAR Errors Are Not Equivalent

| Operation | What Does a Cache Error Affect? | Can Proceed via Source? | Key Condition |
| --- | --- | --- | --- |
| **GET** | Cannot fetch copy; increases latency/misses | Usually **yes** for reconstructible data | Source is fresh enough and has capacity |
| **PUT/SET** | New value not cached; subsequent requests continue missing | Usually **yes** for read-only loads | Cache publish is not a mandatory business step |
| **EVICT/DEL** | Old cached value may still be served | **Not by default** | Is invalidation a correctness condition or best-effort? |
| **CLEAR/group invalidation** | Many old entries may remain | Policy-dependent; usually high risk | Versioned namespace/fencing/reconciliation |
| **generation bump** | Readers keep using old namespace | Possibly not allowed | Freshness level and generation authority |
| **distributed lock** | Mutual exclusion not guaranteed | **Do not** simply skip lock | Does the lock protect correctness or only performance? |
| **rate limit state** | Unknown if request exceeded quota | Depends on abuse/security policy | Do not accidentally default-allow all traffic |
| **session/credential state** | Cannot prove session is valid | Usually must reject/switch auth path | Do not create an "authorized anonymous" session |

### 5.1. GET Errors Are Usually Easier to Fall Back On Than EVICT Errors

A `GET` timeout on a public catalog does not make the source value wrong; bypassing the cache and reading the DB may suffice. However, after `UPDATE permissions`, a `DEL permission:old` timeout can leave **the next cache hit serving an old ALLOWED**. Handling DEL errors with the same "log and proceed" as GET errors can report "permission revoked" while other readers still use the stale value.

### 5.2. PUT Errors Usually Only Degrade Performance, But Not Always

If a metadata-reading method loads the source and Redis `SET` fails, returning the fresh DTO without caching is usually reasonable. But if PUT is the step publishing a **configuration snapshot that readers must see** before the system is confirmed as having switched policy, PUT's success is part of the protocol. Here **the error cannot be ignored as a pure cache optimization**.

### 5.3. DEL Timeout Does Not Prove Key Remains or Is Gone

~~~text
Client -> Redis DEL K
Redis executes DEL successfully
Network response lost -> client timeout
~~~

Or:

~~~text
Client sends DEL K but connection breaks before Redis processes it.
-> Key K still exists.
~~~

The two situations cannot be distinguished from the timeout alone. Retrying `DEL K` can be idempotent on the key, yet you still must account for an **old loader potentially calling SET K again** after DEL. Combine with versioning/fencing rather than merely retrying until OK.

## 6. Policy Selection Matrix by Business Domain

| Operation Type | When Cache READ Fails | When Source Cannot Be Read | If Cache Invalidation Fails |
| --- | --- | --- | --- |
| Public catalog, short stale accepted | Bypass to source within budget | Can use LKG within hard deadline or return 503 | TTL/eventual contract may permit retry |
| Public lesson details | Bypass + appropriate version check | Return 503 if no valid copy; stale only if policy allows | Keep freshness limit, retry/reconcile |
| Personal dashboard | Source only after auth and sufficient capacity | Never return another user's data or stale permissions | Do not confirm new permissions before guaranteed |
| Read-your-writes after UPDATE | Bypass cache, read source meeting minVersion | Consistency error/503 appropriate | Never serve older version to client requiring new version |
| Access permission decision | Verify from authority or trusted auth path | **Reject**, never default ALLOW | Do not guarantee revoke while stale ALLOW remains |
| Payment/enrollment quota | Read authoritative source/transaction | Reject mutating action if unverified | Do not let cache replace transactional invariants |
| Eventual public search | Bypass within budget, may degrade features | May return stale results within SLO | Bounded TTL + invalidation retry |
| Anti-abuse rate limit | Trusted fallback limiter, if available | Per abuse policy: usually limit/reject when unmeasurable | Do not reset quota to allow all traffic |
| Redis-backed session | Switch to equivalent session authority if any | Do not accept unverified session | Do not let login/logout/revoke be skipped |

This matrix is a **design guide**. There is no rule like "public always fails open, private always fails closed": a private endpoint can still read directly from the DB **after** permissions are properly verified, while a public endpoint may need to reject when the DB is already overloaded.

### 6.1. Three Mandatory Dimensions

Decide across at least:

1. **Correctness/security:** Does it satisfy scope, permissions, minVersion, and age?
2. **Capacity/reliability:** Can the source handle the extra traffic without taking down the system?
3. **Latency/user contract:** Is there enough time left to complete the request?

A choice that looks good in only one dimension can still be wrong: "bypass Redis and return accurate DB data" that crashes the DB in 20 seconds is uncontrolled fail-open.

## 7. Decision Order When Cache GET Fails

~~~text
onCacheReadError(request, cacheError):
    record cache_error (do not count as miss)
    if security/consistency cannot be verified by alternative:
        reject with controlled response

    if request requires source freshness:
        choose authoritative source route

    if source circuit is OPEN:
        maybeEligibleStaleOrReject(request)

    if no bulkhead permit / overload admission:
        maybeEligibleStaleOrReject(request)

    if timeRemaining < minimumUsefulSourceBudget:
        reject/degrade

    load source with explicit timeout and minVersion

    if source FOUND and authorization/freshness valid:
        return source value
    if source CONFIRMED_NOT_FOUND:
        return normal domain not-found response
    if source error or cannot meet version:
        maybeEligibleStaleOrReject(request)
~~~

The pseudocode illustrates the flow; it does not imply every permission check needs Redis. `maybeEligibleStaleOrReject` uses stale data only with **business approval, hard deadline, and scope checks**; never default to serving stale for payments/permissions/strong reads.

### 7.1. Bypassing Differs from Repeating Redis GET Multiple Times

Once Redis is known to time out, retrying GET 3–5 times per HTTP request can multiply Redis outage traffic and inflate p99 with no result. Circuit breakers and bounded retries must prevent this; during the Open phase, requests avoid repeatedly hitting Redis.

### 7.2. Do Not Automatically Fall Back Into the Same Point of Failure

If Redis and the database sit on the same failing network segment, reading the DB will not necessarily succeed. If the source is a search index depending on Redis or a permission service also using Redis, "falling back to source" can create a failure chain. Model **failure domains** based on actual architecture.

## 8. Errors Are Not Candidates for Negative Caching

~~~text
FOUND(value)            -> Source has valid data.
CONFIRMED_NOT_FOUND     -> Authoritative source confirms absence.
SOURCE_TIMEOUT          -> No answer, not NOT_FOUND.
CACHE_UNAVAILABLE       -> Cache tier unresponsive, says nothing about source.
UNAUTHORIZED            -> Auth denial, not a cache miss.
CONSISTENCY_NOT_MET     -> Source has not reached requiredMinVersion.
~~~

Do not write:

~~~java
try {
    return redisCache.get(key);
} catch (Exception ex) {
    return null; // null gets interpreted as "course does not exist" by caller
}
~~~

Returning null at a cache adapter may be a convention for **cache miss** if the contract is explicitly documented; however, it must never leak up to the API layer as `404 Not Found` for an infrastructure error. If using a Spring Cache interceptor that automatically bypasses on GET exceptions, record a separate cache unavailable metric/log so source fallbacks remain controlled.

## 9. Do Not Use Fail-Open to Bypass Authentication or Write Constraints

A course enrollment flow:

~~~text
POST /enrollments
  -> authenticate user
  -> check course visibility/eligibility
  -> enforce active-enrollment quota
  -> commit DB transaction
  -> publish invalidation event
~~~

If Redis holds cached quota=10 while the DB updated quota=3, a Redis outage does not allow the business to assume "quota=10 is fine." Writes must read the proper policy revision at the transaction boundary or from a guaranteed configuration service.

### 9.1. A Dangerous Permission Cache Example

~~~java
@Cacheable(cacheNames="allowedCourse", key="#courseId")
public boolean canView(long userId, long courseId) {
    return authorizationService.check(userId, courseId);
}
~~~

The key lacks user/tenant; a cache hit can return someone else's decision. If the cache fails and falls back to `return true`, it is even more dangerous. Properly scoped keys and authoritative verification, permission epoch/revocation contracts, or avoiding caching sensitive decisions are needed.

### 9.2. "Fail-Closed" Also Needs UX/Contracts

If permissions cannot be verified, returning 403 can mislead the user into thinking they **were denied by policy**, when the system simply could not reach the authority temporarily. Depending on the API contract, returning **503** (unable to verify due to service unavailable) without granting access may be appropriate; return **403** only when the user is actually verified as lacking permission. Do not turn every error into 401/403.

### 9.3. Cache Errors Must Not Leak Data via Fallback

A cached value belonging to tenant 17 must not be served to tenant 18 just because Redis L2 failed and code fetched LKG using an overly generic key. Scope authorization must be validated on **every path**: L1 hit, L2 hit, source, stale fallback, and backup snapshots.

## 10. Distinguishing GET, PUT, and Invalidation Errors via a Decision Table

| Condition | GET | PUT | EVICT |
| --- | --- | --- | --- |
| Public metadata, DB healthy, within load budget | Bypass → DB, return value | Write failed: return source result | Retry/reconcile, keep TTL stale budget |
| Public metadata, DB at bulkhead limit | Add no load; degrade/503 or valid stale | Do not retry PUT infinitely | Event queue + alert, do not assert hard freshness if unmet |
| Personal data, cache independent of auth | Bypass → auth+DB | May skip PUT if optimization-only | Do not consider revoke complete while readers use stale |
| Permission decision in Redis | Verify via alternate authority if any | If publish is mandatory, follow protocol | Fail-safe and invalidation/revision fence |
| Business write needing atomic invariant | Source transaction is strong enough | Cache write optional if only invalidating | Must have after-commit/eventual policy or block confirmation per contract |
| Redis is session/rate limiter authority | Do not auto-bypass to business DB | Do not skip mandatory state | Do not confirm revoke/quota without guarantee |

**Note:** If `@CacheEvict` runs after the method has updated the DB, a cache exception occurs **after the business side effect**. You cannot simply return an error and assume the DB transaction rolled back. You must design transactions/outboxes/idempotency and clearly communicate the outcome to the caller.

## 11. Total Request Deadline: Do Not Arbitrarily Sum Timeouts

An HTTP request only has a finite useful window to complete. If the end-to-end deadline is **300 ms**, do not configure Redis timeout 250 ms, source timeout 250 ms, and three retries per leg. Even if the source is healthy, the request will exceed the client timeout.

### 11.1. Budget Allocation Example

~~~text
Request deadline (illustrative): 300 ms
  Authentication/authorization:  30 ms budget
  Cache L1:                       ~1 ms budget
  Cache Redis GET:                15 ms budget
  DB fallback:                   180 ms budget
  Serialization + network:       30 ms budget
  Safety margin:                 44 ms
~~~

These numbers are illustrative, not default configurations or guaranteed timings. In practice, stages may overlap or vary. The rule is **each leg must be bounded by the remaining deadline**, never consuming more time than the caller is still willing to wait.

### 11.2. Timeouts Are Necessary, Not Sufficient

A Redis client timeout controls how long the request waits, but does not automatically stop a server/database task already started. On fallback, bound both **in-flight operations** and server query duration so client disconnects do not leave DB queries running until the pool exhausts.

### 11.3. Priority Order When Little Deadline Remains

~~~text
if remainingBudget < minimumReasonableSourceLatency:
    do not start another expensive source query
    -> eligible stale / predefined degrade / reject
~~~

Do not start another DB transaction guaranteed to time out just to "try having a fallback." If the SLO requires a response within 300 ms, a controlled 503 is better than waiting 5 seconds and timing out the entire chain.

### 11.4. Retry Budget

An idempotent Redis GET can be retried once on a **confirmed transient error** with deadline remaining, but do not blindly retry during a cluster outage. PUT/DEL timeouts have uncertain outcomes; idempotent operations may retry with an appropriate protocol. For business writes, do not retry the whole transaction after a timeout if the request may have committed, unless an idempotency key and outcome check are in place.

## 12. The Capacity Problem: Unbounded Fallback Can Kill the Source

Suppose the system receives **18,000 GET/s**:

- Caffeine L1 hit **80%**.
- Of the **20%** L1 misses, Redis L2 hits **90%**.
- Each L2 miss leads to one source read.

When healthy:

\[
\text{Source reads/s}=18{,}000\times(1-0.80)\times(1-0.90)=360.
\]

During a **Redis outage while L1 still hits 80%**:

\[
\text{Source reads/s}=18{,}000\times(1-0.80)=3{,}600.
\]

Source QPS increases **10×**. If Caffeine also expires or is completely bypassed:

\[
\text{Source reads/s}=18{,}000.
\]

Then source read load rises **50×** compared to healthy state under this simple model. These numbers **exclude** coalescing, retries, write traffic, concurrency-limited sources, or shifting traffic.

| State | Estimated Source reads/s | Relative to Normal |
| --- | ---: | ---: |
| L1 80% hit, L2 90% hit | 360 | 1× |
| L1 80% hit, Redis unavailable | 3,600 | 10× |
| Both L1/L2 unavailable | 18,000 | 50× |

If PostgreSQL only has an **additional budget of 1,200 reads/s** after subtracting other workloads, "all misses go straight to DB" is **unviable**. Admission control, load limiting, and/or degradation are required.

### 12.1. Source Budget Is Not `max_connections`

A DB may accept 200 connections yet handle only 1,200 queries/s for the running workload. A few-ms SELECT differs vastly from a 300 ms join/search query. Source capacity must be measured using **representative workloads**, CPU/IO, pool wait, lock contention, and p95/p99, not just connection counts.

### 12.2. Little's Law as a Sanity Check

For a relatively steady-state workload:

\[
L=\lambda W
\]

where \(L\) is average in-flight tasks, \(\lambda\) is throughput, and \(W\) is duration per task. If the source processes 1,200/s and each query takes 100 ms on average, roughly **120 in-flight queries** is the implied average. Do **not** infer that setting 120 connections is always safe: variance, queueing, and contention can push p99 over budget much earlier.

### 12.3. "Use the DB Until the Pool Exhausts" Is Not Backpressure

If 12 JVMs each have a max connection pool of 50, total pools can open **600 client connections** without a global cap. During a Redis outage, each instance can independently dump traffic into the DB and exhaust connections/CPU. You need **global source capacity planning** and per-instance quotas whose sum fits.

## 13. Bulkhead: Bounding the Number of Requests Allowed to Fall Back

A bulkhead is a concurrency limit for a dependency/path. Concept:

~~~mermaid
flowchart LR
    Miss["Redis failure / cache bypass"] --> Gate{"Bulkhead permit?"}
    Gate -->|"Yes"| DB["Bounded DB fallback"]
    Gate -->|"No"| Degrade["Valid stale / shed / reject"]
    DB --> Result["Return verified result"]
~~~

A small Java example:

~~~java
public final class SourceFallbackGate {
    private final Semaphore permits;

    public SourceFallbackGate(int maxConcurrent) {
        this.permits = new Semaphore(maxConcurrent);
    }

    public <T> T call(Callable<T> sourceAction)
            throws Exception {
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException();
        }
        try {
            return sourceAction.call();
        } finally {
            permits.release();
        }
    }
}
~~~

`SourceOverloadedException` is a project-defined class. `Callable.call()` is **not time-bounded** in this snippet; source timeouts/deadlines must be configured separately. A Semaphore reduces concurrent tasks but **does not automatically bound cluster-wide queries/s**. Add a rate limiter/admission budget if needed.

### 13.1. Capacity Must Still Be Reserved for Write Paths

If API read-cache outages occupy the entire DB pool, order placement/update/permission writes may fail to commit. Partition pools, concurrency quotas, or workload priorities so **fallback reads do not starve writes**. A public catalog read can be shed before cutting off authenticated checkout writes.

### 13.2. Queues Must Not Be Unbounded

A bulkhead allowing 100 concurrent calls with an unbounded queue still creates memory pressure and cascading timeouts. Queues should have **time and size bounds**, with clear responses when full. When a request exhausts its deadline, remove it from the queue instead of wasting source work.

### 13.3. Distributed Admission

If each instance has 20 permits and there are 12 instances, there can be **240** concurrent fallback loads. Set per-instance budgets according to real replica counts and scaling policies. When HPA adds replicas, total permits can grow if unadjusted; do not rely solely on a per-JVM semaphore to protect the global backend.

## 14. Circuit Breaker: Stop Calling a Failing Dependency

A circuit breaker avoids repeatedly calling Redis when its error/latency rate is too high.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors/timeouts exceed threshold
    OPEN --> HALF_OPEN: Wait duration expires
    HALF_OPEN --> CLOSED: Probes succeed sufficiently
    HALF_OPEN --> OPEN: Probe fails
~~~

### 14.1. CLOSED

Passes requests through to Redis normally, measuring sliding-window failure rate, slow-call rate, and timeouts. Do not open the circuit on **normal cache misses**: MISS is not an error.

### 14.2. OPEN

Stops calling Redis for every request, fast-returning a `CACHE_UNAVAILABLE` outcome. Fallbacks to the source must still pass through the **bulkhead**; otherwise, the circuit breaker simply shifts the assault from Redis to the DB.

### 14.3. HALF_OPEN

Lets a controlled number of probes check whether Redis has recovered. Do not let all 12 JVMs unleash full traffic simultaneously right after a few successful probes; consider gradual ramps, jitter, and metrics.

### 14.4. Thresholds Based on Proper Signals

Redis cache misses, expired keys, and empty `MGET`s are **business-as-usual** and should not count as errors. Connection refused, read timeouts, MOVED redirect loops, and command failures can be errors. Cluster resharding emits valid redirects that clients retry per protocol; measure redirects rather than labeling every MOVED an outage.

### 14.5. A Circuit Breaker Does Not Replace Request Deadlines

Breakers evaluate trends across calls; individual requests still need timeouts. An OPEN breaker does not prevent source overload if fallback has no budget. A bulkhead does not prevent overly slow requests without deadlines. **Mechanisms cooperate; they do not replace one another.**

## 15. Single-Flight and Cache Stampedes When Redis Fails

Suppose cache key `course:735` receives 3,000 GET/s. A Redis outage turns every request into a functional cache miss. If each request reads the DB independently, the source can overload even with a generous bulkhead.

### 15.1. Same-Key Coalescing Within One JVM

~~~java
CourseView result = caffeineCache.get(
    courseKey,
    key -> repository.loadCourse(key));
~~~

Caffeine `Cache.get(key, mappingFunction)` computes the value atomically for the same key within **one local cache instance**. However, check null/exception contracts, loadedAt/hard deadlines, and cases where caching the result is not yet allowed. A failed GET must not be turned into a negative result and cached for long.

### 15.2. Multiple JVMs Still Multiply Source Load

With 12 JVMs, each coalescing into one loader, there can still be 12 DB loads on a simultaneous L2 miss. This may be acceptable if the source has sufficient capacity; otherwise, bounded distributed coordination, prewarming, routing, or a materialized read model is needed.

### 15.3. Distributed Locks Need Owner Tokens and Fencing

Do not use:

~~~text
SET lock:K "1" NX PX 3000
... query source 10 seconds ...
DEL lock:K
~~~

An owner can hold the lock past 3 seconds, the lock expires, and another owner acquires it. The old owner's later `DEL` can delete the new lock; and the old owner can still publish a stale result. If using a distributed lease, use a **random owner token + compare-and-delete**, control lease expiry, and apply **fencing/sourceVersion** on writes. Locks only reduce duplicate computation; they do not guarantee read consistency by themselves.

### 15.4. Hot Keys, Negative Caching, and TTL Jitter

Negative caching confirmed not-founds with short TTLs helps reduce source load from repeated queries for non-existent IDs. However, a source timeout is not not-found, and replica lag can cause false negatives. Jitter prevents many keys from expiring simultaneously, though it does not cure a single hot-key outage when Redis is completely lost.

## 16. Stale-If-Error / Last-Known-Good: A Conditional Privilege

A Caffeine L1 can hold a **previously source-read copy**, even when Redis times out. Serving the old copy briefly for a public catalog is possible if policy allows. However, **cache errors cannot be used as an excuse to extend freshness forever**.

An envelope:

~~~json
{
  "cacheFamily": "public-course-catalog",
  "tenantId": 17,
  "sourceVersion": 42,
  "loadedAt": "2026-12-05T08:00:00Z",
  "softExpiresAt": "2026-12-05T08:00:30Z",
  "hardExpiresAt": "2026-12-05T08:02:00Z",
  "value": {"courses": ["735", "736"]}
}
~~~

Meaning:

- Before `softExpiresAt`: value is fresh enough per cache policy.
- After soft expiry, before hard expiry: may serve stale **only when business permits and under specific error conditions**; run bounded refresh.
- At or after `hardExpiresAt`: **do not serve** even if Redis/source fail, unless another **explicitly defined business policy** exists—never auto-reset TTL.

### 16.1. Serve Stale Only Without Violating Permissions or Versions

~~~text
eligibleStale(entry, request, now):
    entry belongs to exact tenant/audience/projection
    AND authorization is still valid
    AND request does not require stronger sourceVersion
    AND now < entry.hardExpiresAt
    AND stale-if-error is explicitly allowed for cache family
    AND error is one of the approved failure classes
~~~

If a cached entry has `permissionAllowed=true` yet access was revoked, do not serve the stale decision in an arbitrary fallback. A 2-minute hard deadline for public metadata is not equivalent to 2-minute permission freshness.

### 16.2. Retain Enough Information to Fall Back

A cache provider configured to remove entries strictly at `expireAfterWrite(30s)` will have no value left for soft-stale after 30 seconds. If business wants a 30–120s stale window, design **logical soft TTL in the envelope and physical retention until the hard deadline** or an appropriate last-known-good store. Do not call `getIfPresent` after eviction expecting the value to remain.

### 16.3. Do Not Extend Hard Age When Moving L2 → L1

~~~text
T0 L2 loads v42 from DB, hardExpiresAt=T0+120s.
T0+110s L1 copies value from Redis.
L1 expireAfterWrite=30s without checking envelope.
T0+125s L1 may still hold v42 past hard deadline.
~~~

On an L1 hit, you must still check `now < hardExpiresAt`, or cap physical TTL by remaining lifetime. Calculate from when the **source was verified**, not when it entered L1.

### 16.4. HTTP stale-if-error Differs from Backend Stale Policy

The HTTP `stale-if-error` directive for HTTP caches operates under HTTP caching conditions; it **does not configure** Caffeine/Redis stale fallbacks. Conversely, a service using L1 stale does not automatically emit safe HTTP headers. For personal/permission-sensitive data, avoid shared HTTP stale caching and ensure `Cache-Control: private, no-store` where appropriate.

### 16.5. LKG Needs Corruption Protection

A last-known-good must have been **validated for schema, tenant scope, source revision**, and have provenance. Do not turn "any old value found in Redis" into LKG. If the codec fails or a payload was written by an older schema, it is better to reject/fetch source than serve unverified content.

## 17. Read-Your-Writes and Replica Lag When Falling Back to Source

A client just updated course v43 and requests reading at least v43. Redis GET times out, and the service fails open to a read replica still at v42:

~~~text
T0 Writer COMMIT primary v43.
T1 Client GET requiredMinVersion=43.
T2 Redis timeout -> fallback.
T3 Read replica only at v42.
T4 Service returns v42 with HTTP 200.  <-- Contract violation.
~~~

"Read from source" **does not prove** "read fresh enough." Choose among:

- Route to primary when the request carries `requiredMinVersion`.
- Or wait for the replica to replay up to the commit watermark within the deadline.
- Or use a source API `readAtLeast(version)` returning consistency-not-satisfied if unmet.
- If unable to guarantee within allowed time, reject/degrade per contract; do not return v42 pretending it is fresh.

### 17.1. Row SourceVersion vs Dataset Revision

A list query may omit a newly published row, so `MAX(version)` of rows present in the response **does not prove membership is fresh enough**. For lists/searches/counts, you need a query-scope revision or a sufficiently fresh source snapshot, not just a row version.

### 17.2. Do Not Write Stale Replica Reads Back to Cache After Redis Recovers

During fallback, a replica loader might read v42 and PUT it to Redis when connectivity returns, even though the DB already committed v43. If the put lacks version/generation fencing, v42 receives a fresh TTL and prolongs staleness. Cache only results meeting the watermark and use conditional publication.

### 17.3. Do Not Assume Both Source Reads and Cache Are Eventual

Each API should declare its consistency: public catalog allows 60s stale, enrollment writes need current quota, permission checks need security freshness. When the cache fails, **consistency must never weaken** below what the API promised.

## 18. Cache Invalidation Failure After DB Commit: A Risk Totally Different from GET

Sequence:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant Redis
    participant R as Reader
    W->>DB: UPDATE course v43
    DB-->>W: COMMIT
    W->>Redis: DEL course cache
    Redis--xW: Timeout / unavailable
    R->>Redis: GET existing v42 after Redis recovers
    Redis-->>R: v42 with TTL remaining
    Note over R: GET hits stale copy, skips source
~~~

If the writer ignores the `DEL` failure yet returns "policy completely revoked," cached readers can violate the contract. Choices depend on requirements:

1. **Eventual read, clear stale budget:** persist invalidation intent (outbox), retry, fallback TTL, measure lag. Writer may succeed if the contract states eventual propagation.
2. **Read-your-writes:** writer returns sourceVersion/minVersion; client reads with minVersion and bypasses/validates cache; v42 is rejected.
3. **Immediate revoke:** do not rely solely on DEL. Must have permission epochs, authoritative gates, or kill-switch propagation meeting mandatory levels; if unverified, block risky read paths.

### 18.1. Outbox Guarantees Intent, Not Observation Timing

~~~text
BEGIN DB
  UPDATE course -> version=43
  INSERT outbox CourseChanged(eventId, version=43, dependencies=...)
COMMIT

Publisher/consumer:
  retry invalidation on Redis/queue errors
  dedup events, measure event lag
  fan-out to Caffeine L1
  repair if cache snapshot mismatches version
~~~

An outbox helps recover if the writer crashes after commit, yet **does not make Redis delete the key immediately**; an additional freshness/authorization protocol is required if propagation delays are unacceptable.

### 18.2. Preventing Stale Fill After Invalidation

~~~text
Loader A read DB v42, not yet put.
Writer COMMITs v43.
Consumer DELs Redis key.
Loader A PUTs v42 with 120s TTL.
~~~

Even when DEL succeeds, an old loader can repopulate the empty key. A `SET NX` on an empty key does not help. Atomic sourceVersion/generation fencing in the cache backend is required; when readers ask for v43, verify/bypass cache.

### 18.3. Verify Transaction Interceptors

`@CacheEvict(beforeInvocation=false)` typically runs after method return, **not guaranteed** after DB commit if Spring caching/transaction interceptor ordering changes. Test in practice or use explicit after-commit/outbox; never assume one annotation makes Redis and PostgreSQL atomic.

## 19. Multi-Tier Cache: L1 Lives While L2 Dies, Do Not Be Lulled

~~~mermaid
flowchart LR
    API["Request"] --> L1["Caffeine L1"]
    L1 -->|"valid hit"| Good["Return"]
    L1 -->|"miss/expired"| L2["Redis L2"]
    L2 -->|"Redis unavailable"| Gate["Source fallback gate"]
    Gate --> DB["DB / authority"]
    Gate --> Reject["shed / error / safe stale"]
~~~

Caffeine L1 can help serve 80–95% of reads during a Redis outage. However:

- L1 entries continue expiring, so **fallback load grows over time**.
- 12 JVMs hold **different copies** and miss invalidations if the event system also fails.
- An entry may have physical TTL remaining while **hard deadline or permission epoch has expired**.
- Stale feature flags/security kill switches can cause policy failures.
- Cold L1 on new/restarted pods causes single instances to dump load onto the DB.

### 19.1. Do Not Stitch Two CacheManagers Into Read-Through Automatically

Spring `CompositeCacheManager` typically selects one cache by name across managers rather than building a **Caffeine → Redis → DB** pipeline. For explicit L1→L2 fallbacks, use a dedicated cache decorator/service tested for GET/PUT/EVICT semantics and error paths.

### 19.2. L1 Stale and Redis Unavailable

If business allows stale-if-error, reading valid stale L1 can spare the DB. Local objects must carry `loadedAt`, `hardExpiresAt`, tenant/projection/version, and be checked in the use case. Do not use `expireAfterAccess` as the sole hard freshness mechanism: frequent hits can prolong entry age.

### 19.3. When Redis Recovers

Do not simultaneously have:

~~~text
all instances:
  clear entire L1
  reload entire catalog
  rebuild all Redis keys
~~~

This can create a **thundering herd**. Use gradual ramps, jitter, limited prewarming, version checks, and never overwrite fresh results with old LKG.

## 20. When Redis Serves as Both Cache and Mandatory Infrastructure

One Redis Cluster may serve multiple roles:

~~~text
Redis DB/cache keys:
  cache:course:...       -> reconstructible data
  session:...            -> session state
  limit:...              -> rate-limit counters
  lock:...               -> coordination
  config:current...      -> config revision pointer
~~~

Failures on all these keys must not be treated uniformly as **cache unavailable → bypass to PostgreSQL**. If Redis holds session or limiter authority, the alternative data source must **have equal capability to prove state**; if none exists, the affected API must fail-safe.

### 20.1. Redis Session Loss

The application cannot verify a session solely from a cookie ID if server-side state is unreadable. Do not turn a Redis error into "session trusted" or "auto-login guest keeping old role." Return an appropriate 503/challenge depending on session protocol; distinguish **no session** from **unable to read session**.

### 20.2. Rate Limiting

If a Redis rate limiter fails, allowing unlimited requests can turn a small outage into an anti-abuse vulnerability. Fallbacks can be tighter per-instance emergency limits, trusted gateway limiters, or rejecting requests per policy. Per-instance limiters **are not equivalent to cluster-wide quotas**; define allowed conditions and risks explicitly.

### 20.3. Distributed Locks

A Redis lock protecting only **performance** when duplicate loads are allowed differs from a lock protecting the **correctness** of an operation. If a lock only prevents stampedes, coalescing can temporarily drop while a bulkhead protects the source. If a lock ensures "only one writer publishes a snapshot," do not skip the lock and proceed without equivalent idempotency/fencing.

### 20.4. Isolate Failure Domains and Resources

When possible, isolate cache workloads from critical session/limiter control planes or configure appropriate resource isolation. A cache hot key should not saturate Redis CPU/memory/network for the session service. If forced to share Redis, understand eviction policies, namespaces, ACLs, maxmemory, persistence, and blast radius.

## 21. Define a Policy Engine Instead of Catching Every Exception

The application layer can decide based on request type and source capacity, while the Redis adapter merely detects infrastructure errors.

~~~java
enum FailureChoice {
    READ_SOURCE,
    SERVE_APPROVED_STALE,
    REJECT
}

record FailureFacts(
    boolean authorizationVerified,
    boolean sourceHealthy,
    boolean sourceAdmissionAvailable,
    boolean enoughDeadline,
    boolean staleSnapshotValid,
    boolean strongRead,
    boolean staleAllowedByBusiness
) {}

final class CacheFailurePolicy {
    FailureChoice choose(FailureFacts facts) {
        if (!facts.authorizationVerified()) {
            return FailureChoice.REJECT;
        }

        if (facts.sourceHealthy()
                && facts.sourceAdmissionAvailable()
                && facts.enoughDeadline()) {
            return FailureChoice.READ_SOURCE;
        }

        if (!facts.strongRead()
                && facts.staleAllowedByBusiness()
                && facts.staleSnapshotValid()) {
            return FailureChoice.SERVE_APPROVED_STALE;
        }

        return FailureChoice.REJECT;
    }
}
~~~

The code above is **a pure policy function**, performing no Redis GET or DB query. `authorizationVerified` must come from a **trusted security path**, not a client-supplied boolean. `staleSnapshotValid` must check tenant, audience, sourceVersion, hard deadline, and a verified copy—not simply "Caffeine still has an object."

### 21.1. Why Separate the Policy?

- Unit tests can cover every true/false combination without Redis.
- Security/business teams can review the decision table.
- Cache adapters can switch from Redis to another provider without altering policy.
- Observability can clearly record `REJECT` or `SERVE_APPROVED_STALE` reasons.
- Avoids a `catch (Exception)` duplicated across 12 controllers with different policies.

### 21.2. This Is Not Yet a Fallback Implementation

In practice, `sourceHealthy` is only an instantaneous signal; the source can fail right after being chosen. `sourceAdmissionAvailable` must be **acquired atomically** when calling the source, not checked as a boolean beforehand while letting every request pile in. With HALF_OPEN circuit breakers and concurrent traffic, retries/rejections must handle updated state.

### 21.3. Fail-Closed Does Not Mean Hardcoding 403

`REJECT` is only a decision. The API layer must map by root cause:

| Reason | Potentially Suitable HTTP Response | Interpretation |
| --- | --- | --- |
| Not validly authenticated | 401 | Authentication truly failed/missing |
| Verified insufficient permissions | 403 (or masked 404 per policy) | Authorization denial |
| Cannot verify authority due to outage | 503 | Service unavailable; **do not grant access** |
| Dependency overloaded, temporary limit | 429 or 503 per API contract | May include Retry-After |
| Required version cannot be met | 503/409 depending on contract, semantics | Do not fake 200 with stale |
| Config/cache error but source succeeded | 200 | Return valid source result, fallback metric |

Do not return `Retry-After` arbitrarily without a reliable retry interval or rate-limit contract; `Retry-After` does not guarantee the next attempt will succeed.

## 22. Explicit Cache-Aside: Controlled Fallbacks

When risk/freshness complexity is high, an explicit use case is easier to inspect than relying solely on annotations:

~~~java
public record CourseReadRequest(
    long tenantId,
    long courseId,
    Long requiredMinVersion
) {}

public record CourseEnvelope(
    CourseView value,
    long tenantId,
    long sourceVersion,
    Instant hardExpiresAt
) {}

public interface CourseCache {
    CacheRead<CourseEnvelope> get(CourseReadRequest request);
    void put(CourseReadRequest request, CourseEnvelope value);
}

public interface CourseSource {
    CourseEnvelope loadAtLeast(CourseReadRequest request);
}

public interface CourseAuthorization {
    void checkCanRead(AuthenticatedPrincipal principal,
                      CourseReadRequest request);
}
~~~

`CourseView` and `AuthenticatedPrincipal` are illustrative domain types. The caller must obtain the principal from a verified authentication context. The `loadAtLeast` contract must distinguish source timeouts, confirmed not found, and cannot-meet-minimum-version.

### 22.1. Illustrative Read Path

~~~java
public final class CourseReadUseCase {
    private final CourseCache cache;
    private final CourseSource source;
    private final CourseAuthorization auth;
    private final SourceFallbackGate sourceGate;
    private final Clock clock;

    public CourseView read(CourseReadRequest request,
                           AuthenticatedPrincipal principal)
            throws Exception {
        auth.checkCanRead(principal, request);

        boolean strongRead = request.requiredMinVersion() != null;
        boolean redisFailed = false;

        if (!strongRead) {
            CacheRead<CourseEnvelope> outcome = cache.get(request);
            if (outcome instanceof CacheHit<?> hit
                    && hit.value() instanceof CourseEnvelope envelope
                    && envelope.tenantId() == request.tenantId()
                    && clock.instant().isBefore(envelope.hardExpiresAt())) {
                return envelope.value();
            }
            redisFailed = outcome instanceof CacheUnavailable<?>;
        }

        CourseEnvelope fresh = sourceGate.call(
            () -> source.loadAtLeast(request));

        if (fresh.tenantId() != request.tenantId()
                || !clock.instant().isBefore(fresh.hardExpiresAt())
                || (request.requiredMinVersion() != null
                    && fresh.sourceVersion() < request.requiredMinVersion())) {
            throw new ConsistencyNotSatisfiedException();
        }

        if (!strongRead && !redisFailed) {
            try {
                cache.put(request, fresh);
            } catch (RuntimeException cachePutFailure) {
                recordCachePutFailure(cachePutFailure);
            }
        }

        return fresh.value();
    }
}
~~~

This is **responsibility-illustrating code**, not a copy-paste class: it requires imports, constructors/wiring, `ConsistencyNotSatisfiedException`, `recordCachePutFailure`, and an error mapper. `sourceGate.call` only bounds concurrent source loads in one JVM; the source path needs timeouts, circuit breakers, and cluster-wide capacity controls.

**Points to examine closely:**

1. **Auth before cache hit** — never skip when Caffeine/Redis has data.
2. Strong reads bypass the cache and call the versioned source contract.
3. Cache errors are distinguished from misses; when Redis already failed, skip `put` here to avoid extra timeouts.
4. The source must still return matching tenant/version/hard deadline.
5. Swallow `put` errors only in **reconstructible metadata read** scenarios, never for mandatory publishes/permission states.

### 22.2. Production Upgrade Points

The service above does not yet handle source overload, valid stale fallbacks, multi-tier Redis/Caffeine, or per-key single-flight. For a cache `get` throwing an exception instead of returning `CacheUnavailable`, the adapter must **catch provider errors at the exact boundary** and translate them into typed outcomes; never let `try/catch` erase the distinction between data corruption and source timeouts.

### 22.3. Do Not Return Stale When Source Just Returned a Newer Sensitive Result

If the source confirms a course is unpublished or permissions are revoked, do not revert to LKG just because the new result is "inconvenient." Stale-if-error is strictly for **real errors** under approved stale policies, never to override business updates.

## 23. Spring CacheErrorHandler: Do Not Blindly Swallow Every Operation

Spring Cache supports `CacheErrorHandler` for errors arising when executing cache operations through the abstraction. An implementation can handle `get` differently from `put`, `evict`, and `clear`:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class SelectiveCacheErrorHandler
        implements CacheErrorHandler {

    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        recordCacheFailure("GET", cache.getName(), exception);
        // Only swallow read errors for optional metadata caches;
        // @Cacheable method may proceed like a cache miss.
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        recordCacheFailure("PUT", cache.getName(), exception);
        // Ignore error only if this is a best-effort cache put.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        recordCacheFailure("EVICT", cache.getName(), exception);
        throw exception;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        recordCacheFailure("CLEAR", cache.getName(), exception);
        throw exception;
    }

    private void recordCacheFailure(
            String operation, String cacheName, RuntimeException error) {
        // Instrument by operation/cache name, DO NOT log full key/token.
    }
}
~~~

The example intentionally distinguishes **best-effort GET/PUT** from **invalidation errors that must remain visible**. However, merely `throw`ing on an EVICT error **does not prove DB rollback**, especially if the method already committed. In systems with outboxes/eventual invalidation contracts, a different handler recording durable retry intents per protocol may be used. Never share one global handler across permissions/sessions and public catalogs if policies differ.

### 23.1. Wiring via CachingConfigurer

~~~java
@Configuration
@EnableCaching
class CacheErrorHandlingConfiguration implements CachingConfigurer {

    @Override
    public CacheErrorHandler errorHandler() {
        return new SelectiveCacheErrorHandler();
    }
}
~~~

This snippet illustrates Spring `CachingConfigurer` in compatible versions; check imports, dependency injection, `CacheManager`/`CacheResolver` beans, and how your Spring version registers the configuration. A globally registered handler can affect multiple cache names; policies must differentiate by operation, cache family, and sensitivity.

### 23.2. Why Swallowing Get Exceptions Can Cause Unexpected DB Load

~~~text
GET Redis error -> CacheErrorHandler swallows error
  -> @Cacheable invokes source method
  -> 12 JVMs × thousands of requests all query DB
~~~

The handler only changes the **exception path**; it does not automatically provide a bulkhead or single-flight for the method. If the annotation sits directly on a repository method, ensure the source method has **bounded execution** or move the logic into a use case with admission control.

### 23.3. Why Swallowing Evict Exceptions Is Risky

~~~java
@CacheEvict(cacheNames = "coursePublicV3", key = "#courseId")
public void updateCourse(long courseId, CourseUpdate change) {
    repository.update(courseId, change);
}
~~~

If cache eviction throws after the DB committed, swallowing it may lead the caller to believe the entire update is reflected in the cache. Returning an error can also make clients retry an already-committed update. Design **command idempotency, outboxes, and freshness fences** instead of merely changing what the handler returns.

### 23.4. If Redis Is a Critical Dependency, Separate CacheManager/Adapters

A "fail open" `CacheErrorHandler` for `publicCourseCache` should not cause `sessionCache` or `permissionCache` to swallow errors. Separate cache managers, namespaces, adapters, and security gates as appropriate; for critical state, **do not pretend the provider is merely an optional cache**.

### 23.5. Abstraction Limitations

`CacheErrorHandler` mainly handles errors when the interceptor executes the corresponding cache operations. It does not automatically catch all network errors from manual `RedisTemplate` calls, does not know whether business results are valid, does not sync event buses, and does not replace a DB/source circuit breaker. With `@Cacheable(sync=true)`, loading semantics depend on the `Cache` provider; do not assume the exception path matches a hand-written multi-tier cache-aside. Test against the exact deployed Spring Framework/Boot/Caffeine/Redis versions.

## 24. Spring Cache and @Cacheable: Freshness Considerations on Hits

~~~java
@Cacheable(
    cacheNames = "publicCourseV3",
    key = "#tenantId + ':' + #courseId",
    unless = "#result == null"
)
public CourseView getCourse(long tenantId, long courseId) {
    return repository.loadPublicCourse(tenantId, courseId);
}
~~~

This is an example for public data. If cache GET fails and the handler allows bypass, the method may run. On a cache HIT, however, **the method does not run**, so authorization/consistency checks placed inside the method can be skipped.

### 24.1. Condition/Unless Is Not a Fallback Engine

- `condition` is evaluated before cache lookup and can bypass the cache for strong reads.
- `unless` is evaluated after the result, vetoing cache puts; it does not validate cached hits.
- `@Cacheable`'s `sync=true` does not support `unless` due to Spring Cache limitations.
- TTL/expiry in Caffeine/Redis does not automatically enforce permission revocation or source versions.

If you need per-request stale/fail-open/fail-closed decisions **based on result, source health, and deadline**, an explicit service/Cache port is generally easier to audit than a lengthy annotation.

### 24.2. Source Loaders Should Not Turn Errors Into Null

~~~java
// Anti-pattern:
try {
    return repository.loadPublicCourse(tenantId, courseId);
} catch (DataAccessException ex) {
    return null;
}
~~~

A null can be interpreted by the HTTP layer as `404`, and `unless="#result == null"` only prevents caching null—**it does not fix falsely reporting that the resource does not exist**. Keep source errors explicit so 503/timeouts map properly.

### 24.3. Self-Invocation and @EnableCaching

Calling `this.getCourse(...)` from the same bean normally bypasses the Spring proxy, so cache annotations and error handlers do not operate as intended. Ensure caching is enabled, methods are invoked through Spring-managed beans, and tests go through the Spring context. Do not conclude policy works from tests instantiating the service with `new` and calling directly.

## 25. Application Decisions When Redis Recovers

Redis recovering does not mean **all cached values are immediately valid**. Consider:

- Were there PUT/DEL operations that timed out with **uncertain outcomes**?
- Are invalidation events backlogged?
- Do Caffeine L1s on any JVMs still hold old revisions?
- Are there new unpublished config/permission policies?
- Did a Redis failover/restore roll back generations/current versions?
- Did slow replica fallback loaders start before the outage?

### 25.1. Step-by-Step Recovery

~~~text
1. Verify Redis availability + latency with limited probes.
2. HALF_OPEN allows a small number of requests.
3. Reconcile pending invalidations and current generation/revision.
4. Begin allowing cache GETs in verified scopes.
5. Enable cache PUT/load with bounded concurrency and version fencing.
6. Gradually increase traffic, watching Redis/DB p99.
7. Prewarm necessary hot keys; do not scan/reload everything unboundedly.
8. Mark fully recovered only when freshness and backlogs meet SLO.
~~~

A circuit breaker becoming CLOSED after a few successful probes does not replace data reconciliation. The system can be **available yet stale**.

### 25.2. Preventing Retry Storms During Half-Open

Each JVM should have probe limits, jitter, and retry budgets. If 12 instances simultaneously enter HALF_OPEN and fire thousands of requests together, the newly recovered Redis can overload again.

### 25.3. If the Cache Failed Partially

With Redis Cluster, a few hash slots may be affected while others stay healthy; clients may hit timeouts, MOVED/ASK during resharding, node failover, or replica lag. Do not infer from pinging one node that **all keys/operations** are healthy. Test end-to-end GET/SET/DEL across representative cache families/slots per operational authority.

## 26. Runtime Flags and Emergency Degradation

Configuration can be used to control modes:

~~~text
cache_mode:
  NORMAL:
    use L1 + Redis L2 + source
  REDIS_BYPASS:
    use valid L1 + bounded source fallback
  DEGRADED_PUBLIC_ONLY:
    reject costly searches, allow small public catalog reads
  SOURCE_PROTECTED:
    do not start new expensive source loads
  RECOVERY:
    slowly reopen Redis and reconcile invalidation
~~~

This is a logical state-machine model, **not a standard config file**. Mode transitions must have ownership, operational permissions, metrics, and rollbacks. If the mode's control plane depends on the same failing Redis, you need **a control path outside that failure domain**.

### 26.1. Do Not Use a Kill Switch That Makes Everything Fail-Open

`cache.enabled=false` can trigger unbounded bypass and overload the DB. A safe fallback mode must **simultaneously** enforce source admission limits and reject/degrade rules, not merely skip Redis operations.

### 26.2. Do Not Weaken Security Policy via Quick Configs

An emergency flag like "skipAllAuthorization" is not a valid cache failover. During an outage, you may disable a feature temporarily or return 503, but never automatically bypass account permission checks.

### 26.3. Health/Readiness Gates

For public APIs with a healthy independent source, Redis failure may not fail liveness because the app can still serve under control. For services where Redis holds session/quota authority, readiness may need to reflect inability to process. Distinguish **liveness (process alive)**, **readiness (qualified to take traffic)**, and **dependency health**; do not mass-restart pods when only Redis has an issue.

## 27. Common Design Mistakes

### 27.1. Unbounded "If Redis Fails, Go to DB"

Causes fallback stampedes, connection pool exhaustion, and cascades outages to the source. Add deadlines, bulkheads, single-flight, circuit breakers, rate/load shedding, and capacity measurement.

### 27.2. "If Redis Fails, Return Null"

Confuses cache errors with NOT_FOUND, potentially returning false 404s or false negative caches. Use typed outcomes and explicit error mapping.

### 27.3. "If Cache GET Fails, Return Any Stale"

May return data past hard age, wrong tenant, or revoked permissions. Only serve stale with provenance, deadline, authorization, version, and policy.

### 27.4. Applying "PUT Failures Are Fine" to Policy Publishing

Best-effort metadata puts differ from publishing a mandatory configuration revision. Identify which operations are **optional optimizations** and which belong to correctness protocols.

### 27.5. "Failed Evict Still Counts as Success"

Cached permissions/query results may remain stale. Use outboxes, invalidation retries, version/generation fences, and enforce per contract.

### 27.6. "Returning 503 Rolls Back the DB Write"

False if the method already committed. Client retries can also create duplicate business operations. Need idempotency keys, commit-aware results, and reconciliation.

### 27.7. "Reading a Replica Is Reading the Source, So It Must Be Fresh"

Replicas lag; putting stale replica reads into Redis amplifies that lag. Check watermarks/sourceVersion.

### 27.8. "Circuit Breaker OPEN Means the DB Is Protected"

The Redis breaker only stops Redis calls; fallback requests still hit the DB. Source bulkheads are a separate layer.

### 27.9. "L1 Hit Means Safe During Outage"

L1 can hold old/wrongly scoped values or miss invalidations; check hard age/permissions/versions on the serving path.

### 27.10. "One Redis PING OK Means Recovered"

PING does not verify key schemas, slot routing, writability, revisions, event backlogs, or L1 coherence. Recovery must measure real operations and reconcile.

## 28. Observability: Seeing Cache Failures and Cascading Impacts

If `CacheErrorHandler` swallows GET exceptions without recording metrics, the system can suffer a multi-hour Redis outage while dashboards still report API `200`. You must **detect fallbacks** even before users see errors, and know how much extra load the database bears.

| Illustrative Metric | Measurement Source | Why It Matters |
| --- | --- | --- |
| `cache_operation_total{op,outcome,tier}` | Adapter | GET HIT/MISS/ERROR, PUT/EVICT errors |
| `cache_operation_duration_seconds` | Adapter | Redis/Caffeine p95/p99 |
| `redis_cache_timeout_total` | Client/adapter | Detect timeouts per cache family |
| `redis_circuit_state` | Circuit breaker | CLOSED/OPEN/HALF_OPEN |
| `redis_circuit_rejected_total` | Breaker | Fast-bypasses while OPEN |
| `cache_fallback_attempt_total` | Application | How many requests entered fallback |
| `cache_fallback_success_total` | Application | Source fallbacks actually completed |
| `cache_fallback_reject_total{reason}` | Application | Deadline/capacity/security/correctness |
| `cache_stale_served_total` | Application | How much stale-if-error is served |
| `cache_stale_age_seconds` | Application | Age of data served |
| `source_fallback_inflight` | Bulkhead | Concurrent source calls |
| `source_bulkhead_reject_total` | Bulkhead | Load shedding level |
| `source_fallback_wait_seconds` | Queue/gate | Is queueing exceeding budget? |
| `source_load_total` | Source adapter | Actual DB/service read volume |
| `db_pool_wait_seconds` | Pool | Connection pool pressure |
| `db_active_connections` | Pool | Is the write path being starved? |
| `api_request_duration_seconds` | HTTP | End-to-end p50/p95/p99 |
| `api_response_total{status,route}` | HTTP | Ratio of 200/429/503/403 |
| `cache_invalidation_retry_total` | Event consumer | Failed DEL/clear waiting |
| `cache_invalidation_lag_seconds` | Commit → active readers | Freshness SLO |
| `cache_stale_fill_rejected_total` | Publish adapter | Old loaders fenced out |
| `permission_freshness_violation_total` | Security monitoring | Security signal requiring action |
| `outbox_backlog_events` | Publisher | Pending invalidation |
| `cache_recovery_probe_failures_total` | Breaker probe | Redis recovery still unstable |

The names above are **suggestions**, not guarantees that Spring Cache, Caffeine, Redis, or Micrometer emit them automatically. Decision/freshness metrics usually require application and event-protocol instrumentation.

### 28.1. Do Not Use Full Keys or Credentials as Metric Labels

Do not put courseId, userId, access tokens, cookies, or full URLs with sensitive queries into high-cardinality labels. Group by route template, cache name, tier, outcome, error class, and size bucket. When debugging hot keys, use sampling/masking with proper access control.

### 28.2. Three Separate Ratios

~~~text
Cache hit ratio = valid cache hits / actual cache lookups

Fallback rate = requests entered fallback / eligible requests

Fallback success rate = source fallback successes / fallback attempts
~~~

When the Redis circuit is OPEN, bypassed requests **do not actually look up Redis**. Do not turn them into Redis cache misses and conclude hit ratio dropped to 0; report **availability, eligibility/bypass, and source avoidance** separately.

### 28.3. Alert by Impact, Not Just Redis CPU

Example alert conditions:

~~~text
Redis GET error > normal over a sufficiently sampled window
AND fallback attempts increasing

Source bulkhead rejects > 0 sustained
OR DB pool wait exceeds SLO
OR 503/429 rate rising
OR invalidation lag exceeds freshness budget
OR stale served near hard deadline
~~~

Do not use one fixed threshold for every service; derive baselines from workload, active instances, and business requirements. For security stale violations, immediate action may be needed even at very low traffic.

### 28.4. Tracing a Fallback Request

A trace should show:

~~~text
http.request
  auth.verify (PASS)
  cache.l1.get (MISS)
  cache.redis.get (TIMEOUT, bounded)
  fallback.policy (READ_SOURCE)
  source.bulkhead.acquire (GRANTED)
  source.db.read (SUCCESS, revision 43)
  response (200)
~~~

Do not log personal payload bytes or credentials in trace attributes. Attach sourceVersion/epoch safely when genuinely aiding freshness verification.

## 29. Comprehensive Fault-Tolerance Test Matrix

Tests should cover **isolated cache errors, cluster-wide load, and correctness**. Do not just write a unit test mocking a Redis exception and asserting the method returns 200.

| Test Case | Setup | What Must Be Proven |
| --- | --- | --- |
| Normal GET MISS | Key absent, Redis healthy | Source load, miss metric, put per policy |
| GET timeout | Redis GET stalls past timeout | Fallback matches policy, error recorded not miss |
| Connection refused | Redis unavailable | Circuit OPEN, source remains protected |
| Cluster partial failure | One slot group fails | Do not assume PING to another slot suffices |
| Redis redirect | MOVED/ASK during reshard | Client handles validly, bounded retry |
| Payload decode error | Cache value bad schema | Bad value unused; metrics, source fallback when safe |
| PUT timeout | Source already returned public DTO | Request may succeed if put is best-effort |
| PUT timeout critical publish | Config publish needs confirmation | Do not report "cluster publish done" if unmet |
| EVICT timeout | DB commits v43, key has v42 | Retry/outbox/fencing; no stale violating contract |
| CLEAR failed | Query cache keeps old generation | Do not silently confirm invalidated |
| Outcome uncertain | Redis executes DEL but reply lost | Idempotent retry, do not infer from timeout |
| Redis DOWN + DB healthy | Public catalog | Bounded fallback succeeds within budget |
| Redis DOWN + DB slow | Query 2 s, request deadline 300 ms | Request does not stall indefinitely |
| Redis DOWN + DB saturated | Bulkhead out of permits | Reject/degrade, do not pile on queries |
| Source breaker OPEN | Source also failing | Do not retry source in a cascade |
| Valid L1 HIT | Redis DOWN, L1 within hard age | Correct scope returned, source avoided |
| L1 stale permitted | Public catalog just soft-expired | Serve stale within hard deadline |
| L1 stale forbidden | Payment/permission snapshot | Reject or authoritative source |
| Hard age exceeded | L1 value still in memory | Do not serve stale past deadline |
| Auth on HIT | User lost permissions | Do not return cached private value |
| Auth authority unavailable | Cannot verify permissions | Do not default ALLOW |
| Session Redis DOWN | Session unreadable | Do not treat session ID as automatically valid |
| Limiter Redis DOWN | Anti-abuse lost counters | Emergency limiter/reject per policy |
| Read-your-writes | Need v43, replica at v42 | Do not return v42 HTTP 200 |
| Replica fallback stale | Redis recovers, v42 loader tries PUT | Version fence blocks |
| Stale fill after DEL | v42 loader finishes after invalidation | Does not pollute new-generation cache |
| Concurrent hot key | 100 requests same key | Source load coalescing/budget |
| Multiple JVMs | 12 instances Redis DOWN | Total DB concurrency not exceeded |
| Pod autoscale | Instances scale 12 → 24 | Global source budget still holds |
| Retry storm | Redis 100% failing | Retries and probes stay within budget |
| HALF_OPEN recovery | Redis partially recovers | Probe traffic only, no overload |
| Recovery with outbox backlog | Pending DELETE events | Reconcile before trusting critical cached reads |
| Redis generation reset | Old state restored | Do not reuse old-revision keys |
| DB rollback | Cache invalidated before commit | No stale refill violating policy |
| Write commit then evict fail | Client retries operation | Idempotency prevents duplicate writes |
| CacheErrorHandler GET | Exception swallowed on public cache | Source method bounded by bulkhead |
| CacheErrorHandler EVICT | Exception surfaced | Do not assume DB rollback; handle separately |
| Spring self-invocation | `this.cachedMethod()` | Detect AOP bypass |
| Caffeine L1 multi-instance | One node holds old value | Does not exceed stale/security SLO |
| Config kill-switch | Redis DOWN when feature needs turning off | Does not rely on stale ALLOW |
| Negative cache | Source returns confirmed NOT_FOUND | Proper TTL/invalidation, never cache timeout |
| Personal HTTP response | Backend uses cache but response private | No shared CDN stale results |

### 29.1. Pure Unit Tests for Policy

~~~java
@Test
void rejectsWhenAuthorizationCannotBeVerified() {
    var facts = new FailureFacts(
        false, true, true, true, false, false, false);
    assertEquals(
        FailureChoice.REJECT,
        new CacheFailurePolicy().choose(facts));
}

@Test
void usesSourceOnlyWhenDeadlineAndCapacityAllow() {
    var facts = new FailureFacts(
        true, true, true, true, false, false, false);
    assertEquals(
        FailureChoice.READ_SOURCE,
        new CacheFailurePolicy().choose(facts));
}

@Test
void staleNeverOverridesStrongRead() {
    var facts = new FailureFacts(
        true, false, false, false, true, true, true);
    assertEquals(
        FailureChoice.REJECT,
        new CacheFailurePolicy().choose(facts));
}
~~~

The JUnit 5 example assumes full imports and the classes from Section 21 exist in the project. These are **policy unit tests**; they do not prove Redis/DB timeouts, breakers, or bulkheads work.

### 29.2. Integration Tests with Proxies and Real Redis

With Spring, create an isolated test Redis/cache namespace. Inject Redis timeouts or disconnections in an authorized test environment, call methods through Spring-managed beans, and verify:

1. GET errors are recorded in metrics, and fallback calls the source at most the bounded count.
2. PUT errors do not fail public requests if best-effort.
3. EVICT errors are not "swallowed" when policy mandates invalidation.
4. Local L1 entries do not get extended past hard age when Redis is unavailable.
5. Request paths with `requiredMinVersion` never return stale replicas.
6. HTTP 200/503/403/429 match their respective causes.

Do not use a fake `CacheManager` that always returns misses to conclude Redis Cluster failover works. Test contracts with fakes in unit tests; test fault behavior against a real Redis client/provider.

### 29.3. Cluster-Wide Source Load Tests

~~~text
Baseline: 12 JVMs, 18,000 GET/s, DB reads ~360/s.
Inject Redis L2 failure in test environment.
Observe:
  fallback attempts/s
  Caffeine hit ratio over time
  DB reads/s and pool wait
  source bulkhead rejects
  API p95/p99 and 429/503
  circuit breaker state
  rejected stale/invalid permission reads
~~~

Simulate in a controlled environment; never take down production Redis just to test. Conclude with Redis recovery, backlog reconciliation, and verifying the source returns to normal levels.

### 29.4. Barrier-Based Race Tests

~~~text
1. Loader A starts reading source v42, pauses before Redis PUT.
2. Writer B COMMITs v43, outbox records invalidation.
3. Redis DEL fails or event retry is slow.
4. Consumer advances generation to g43.
5. Loader A completes.
ASSERT: v42 is not cached under generation g43.
ASSERT: Client requiring minVersion=43 does not receive v42.
ASSERT: DEL timeout cannot be treated as proof cache is clean.
~~~

Use latches/barriers and transaction tests with two independent connections; do not rely on `Thread.sleep` hoping a race appears.

## 30. Incident Runbook: Redis Timing Out and DB Starting to Saturate

A runbook needs concrete actions, limits, and accountable owners.

### 30.1. Detection Phase

1. Check Redis GET/PUT/EVICT error rates, timeout distribution, circuit breaker state.
2. Compare baseline L1 hit, L2 hit, API p95/p99, and DB reads/s.
3. Determine whether Redis failed cluster-wide, partial slots, one region, or one client pool.
4. Check for anomalies in permissions, sessions, rate limiters, and invalidation backlogs **before enabling broad cache bypass**.

### 30.2. Source Protection Phase

1. Limit fallback concurrency for public queries; reserve capacity for write-critical workloads.
2. Disable pointless retries or move the Redis breaker to OPEN with controlled probes.
3. Enable L1/local LKG **only** for families eligible for staleness within hard deadlines.
4. Temporarily shed expensive search endpoints or reduce page sizes/features per contract.
5. When source budget runs out, return controlled errors rather than overrunning the pool.

### 30.3. Correctness Assurance Phase

1. Flag key families with pending EVICT/generation changes.
2. Verify read-your-writes and auth still hit authoritative sources.
3. Do not serve stale permissions after revocation.
4. Preserve outbox, retry intents, and commit/source versions for reconciliation.
5. If sessions/rate limiters cannot be verified, apply each subsystem's fail-safe.

### 30.4. Recovery Phase

1. Redis latency/commands are stable under probes, not just PING.
2. Reconcile revisions/invalidation events/namespace migrations.
3. HALF_OPEN Redis, ramp traffic gradually, prewarm top keys within budget.
4. Monitor Redis CPU/memory, DB pool recovery, and p99.
5. Disable degraded modes in an order that ensures DB headroom remains sufficient.
6. Postmortem: root cause, propagation, any leaks/staleness, missing tests, budget improvements.

### 30.5. No Reckless Destructive Operations

Avoid `FLUSHALL` or `KEYS *` on production Redis just to "reset the cache clean," especially when Redis holds sessions, limiters, or locks. If wide invalidation is needed, use per-family namespaces/generations, budgeted SCAN, a runbook, operational authorization, and blast-radius assessment.

## 31. Case Study Exercise: Should We Fail Open or Reject?

An online learning platform has:

- 12 Spring Boot instances with Caffeine L1 TTL 30 seconds, Redis L2 TTL 120 seconds.
- PostgreSQL primary/read replica; replicas can lag by several seconds.
- 18,000 GET/s, L1 hit 80%, L2 hit 90% on L1 misses.
- Source currently handles 360 reads/s from cache misses; additional safe capacity is about **1,200 reads/s** when Redis is lost.
- `/api/public/categories`: public catalog, accepts stale up to 120 seconds from source verification.
- `/api/me/enrollments`: personal data, must check permissions.
- `POST /api/enrollments`: enforces quota and version policy in a DB transaction.
- `/api/auth/session`: Redis is currently the session store, with no equivalent session authority.
- An admin just revoked user A's course permission, but the invalidation event is still sitting in the outbox backlog.
- Redis starts timing out; the team enabled a global `CacheErrorHandler` swallowing all GET/PUT/EVICT errors.

Three minutes into the Redis outage, DB pool wait spikes sharply. Some Caffeine L1s still hold old permission data. Operations proposes:

~~~java
try {
    return redis.get(key);
} catch (Exception anyError) {
    return repository.load(key); // No load or freshness limits.
}
~~~

Another group proposes returning `HTTP 503` for **every endpoint**, including the public catalog, until Redis is healthy.

### Questions

1. Where are both proposals wrong? What parts are right for specific request types?
2. Calculate source reads/s when caches are healthy, when Redis L2 is down with L1 hitting 80%, and when both L1/L2 are unusable.
3. With the source having only 1,200 safe additional reads/s, is unrestricted fallback allowed?
4. While the DB still has capacity, under what conditions should the public catalog bypass Redis?
5. When DB budget runs out, can the public catalog use stale L1? Which conditions must be checked?
6. For `/api/me/enrollments`, why does `Cache-Control: no-store` on the HTTP response not solve stale permissions in Caffeine?
7. With session Redis down, can cookie session IDs default to ALLOW? If not, by what principle should the API handle it?
8. After an admin revoke, Redis EVICT fails; can we announce "permissions revoked across all readers"?
9. Client requires sourceVersion=43, replica is only at v42. Should the system return v42 to get HTTP 200?
10. Why is an OPEN Redis circuit not enough to protect PostgreSQL? What additional limits are needed?
11. If the writer committed before invalidation failed, why does returning 503 not guarantee the UPDATE rolled back?
12. Propose recovery actions to avoid triggering a second outage the moment Redis recovers.
13. Select at least ten metrics and eight test cases to implement before production.

### 31.1. Solution Hints

**1.** "Fall back all requests" does not bound source QPS, ignores permissions/versions, and blurs cache errors with misses. "503 every endpoint" causes an unnecessary outage for public metadata when the DB is healthy and has budget. You must classify by API/operation and source capacity.

**2.** Healthy: \(18{,}000\times0.2\times0.1=360\) reads/s. Redis down, L1 hit 80%: \(18{,}000\times0.2=3{,}600\) reads/s. Both L1/L2 unavailable: 18,000 reads/s. Roughly **1×, 10×, 50×**.

**3.** No. Going from baseline 360/s to 3,600/s is **3,240 extra source reads/s**, **2.7×** the extra budget of 1,200/s. You need cluster-wide concurrency/rate admission, single-flight, valid LKG for the public catalog, and load shedding.

**4.** Appropriate authentication/authorization, healthy source, enough deadline, granted source admission, and source path satisfying freshness. Cache GET errors must be metered; when Redis is OPEN, avoid excessive PUTs.

**5.** Yes, if business permits staleness, the entry matches tenant/locale/projection, is validated, has not passed `hardExpiresAt`, permissions are not skipped, and strong versions are not required. If no valid stale copy exists, reject.

**6.** HTTP `no-store` only tells compliant HTTP caches not to store; server-side Caffeine is unaffected. If the service fetches an old cached ALLOWED or auth inside a `@Cacheable` method is skipped on hits, the API can still return wrong data. Authoritative revocation checks/permission epochs and L1/L2 invalidation are required.

**7.** No. A session ID by itself does not prove the session is still valid. Switch to another trusted authority if one exists; otherwise, fail-safe per protocol without granting access.

**8.** Not without a guaranteed mechanism. The outbox only records intent; invalidation backlogs and stale L1s may persist. Version/epoch fences, sufficiently fresh gates, and propagation measurement per security SLO are required.

**9.** No, if the request requires read-your-writes. Route to primary/wait for replica to reach watermark; if unable to meet the deadline, return an appropriate consistency/availability error.

**10.** An OPEN breaker stops Redis calls, yet fallbacks still hit the DB. You need bulkheads, rate limiting, bounded queues, deadlines, source health/circuits, coalescing, and priority isolation.

**11.** The DB commit already completed before the cache eviction error. Returning 503 does not undo the commit and can prompt clients to retry, causing duplicate writes. Idempotent commands, outbox/reconciliation, and result API contracts are required.

**12.** Low probes, reconcile invalidations/revisions, bounded HALF_OPEN, gradual ramp, limited prewarm, version fencing, and monitor p99/DB headroom.

**13.** Metrics: Redis GET errors, circuit state, fallback attempts/success/rejects, source inflight, bulkhead rejects, DB QPS/pool wait, p95/p99, stale served/age, invalidation lag, stale-fill rejects, outbox backlog, auth violations. Tests: GET timeout, PUT error, uncertain DEL, auth on L1 hit, replica lag, strong read, multi-JVM fallback overload, source breaker, LKG hard deadline, Redis recovery, event backlog, session fail-safe.

## 32. Checklist for Choosing Fail-Open vs Reject When Cache Fails

~~~text
Identified whether Redis here is an optional cache or critical session/limiter/lock authority?
Distinguished cache GET, PUT, EVICT, CLEAR, and generation bump errors?
Are Cache MISS, EXPIRED, and ERROR recorded as separate outcomes?
Are decode/schema errors prevented from being confused with NOT_FOUND or source errors?
Is cache-layer fail-open clearly separated from skipping authorization?
For personal responses, does authorization run on both cache HITs and fallbacks?
Do cache keys/stale fallbacks isolate tenant, user, locale, and projection?
Do requests with requiredMinVersion/read-your-writes bypass/validate the cache?
Is the source fallback DB primary or replica; is the watermark checked?
Is the chosen source truly outside the Redis failure domain?
Are Redis and source timeouts defined within the total request deadline?
Do retries have bounded attempts, jitter, and timeouts without causing retry storms?
Does the circuit breaker exclude cache MISS from its error rate?
Is an OPEN Redis breaker paired with a source bulkhead/load shedding?
Do per-instance source permits sum within cluster-wide capacity?
Does autoscaling keep total fallback concurrency within DB budget?
Does the source pool reserve capacity for critical business writes?
Are queues bounded in size and duration, cancelling when requests time out?
Do hot-key misses have local single-flight and source budgets?
Do distributed leases (if used) have owner tokens, TTL, and fencing?
Is stale-if-error business-approved per cache family?
Does LKG have verified provenance, schema, tenant scope, and hardExpiresAt?
Is stale L1 prevented from extending via expireAfterAccess or refilling fresh TTL?
Do permission revokes/kill switches require a fresh gate when cache fails?
Are source timeouts prevented from turning into null/404 or negative cache?
Are Redis GET errors prevented from being swallowed by CacheErrorHandler into unbounded DB reads?
Is best-effort PUT separated from mandatory config publishing?
Are post-DB-commit EVICT errors recorded as durable invalidation intent?
Avoided inferring DB transaction rollback from HTTP 503?
Does the outbox have retries, dedup, version ordering, and post-outage reconciliation?
Can a stale replica loader write v42 after a v43 commit or DEL?
Does cache publishing have backend sourceVersion/generation fencing?
Do JVM Caffeine L1s receive invalidations or check epochs within SLO?
Does Redis recovery reconcile revisions before reopening protected reads?
Are recovery probes limited, ramping traffic step by step without herding?
Do liveness/readiness reflect the optional/critical role of the cache?
Does the runbook name owners, mode-switch authority, rollback, and abort thresholds?
Do metrics track GET/PUT/EVICT errors, fallbacks, breakers, source inflight, DB QPS?
Do metrics track API p99, stale age, invalidation lag, and security violations?
Do logs/traces avoid full cache keys, tokens, cookies, and PII?
Do tests cover Redis timeouts, DB saturation, concurrent hot keys, multi-JVM outages?
Do tests cover auth revokes, sourceVersion, replica lag, and stale fills?
Do tests cover uncertain DEL outcomes, event backlogs, cache recovery, and schema mismatches?
Executed game-days in controlled environments and measured database headroom?
~~~

**Remember:** When a cache fails, **there is no single answer of "always read source" or "always reject" that fits every case**. For reconstructible data with a healthy source, **cache fail-open** skips the acceleration tier to read the source **within deadline and capacity budgets**, never skipping permissions. When correctness cannot be verified, the source is overloaded, or Redis holds mandatory state, you must **fail-safe/fail-closed** per contract. **GET** errors differ from **PUT** errors, and especially differ from **EVICT** errors that can leave stale state after a DB commit. Use **stale-if-error** only with scope, sourceVersion, hard freshness deadlines, and business approval; combine **bulkheads, circuit breakers, single-flight, outboxes, version fencing, metrics, and fault-injection tests** to keep a Redis incident from cascading to the database or turning into a security flaw.
