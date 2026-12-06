# Short-Circuiting with Circuit Breakers on Repeated Cache Failures

> **Chapter:** Fault Tolerance  
> **Module:** DATA_CACHING  
> **Focus:** Designing circuit breaker mechanisms for Redis/Caffeine caches and Spring Boot cache tiers to prevent requests from repeatedly overloading a failing cache dependency, while protecting the database, correctness, freshness, recoverability, and cost.

## Learning Objectives

After this lesson, you can:

1. Explain why repeated Redis failures can slow down the entire API or cause a cache avalanche even though cache is only an optimization system.
2. Accurately describe the **CLOSED → OPEN → HALF_OPEN** lifecycle and a circuit breaker's impact on every cache lookup.
3. Classify cache **HIT/MISS/STALE/NEGATIVE_HIT** separately from **TIMEOUT/CONNECTION_ERROR/DESERIALIZE_ERROR**; never treat valid misses as evidence that Redis is dead.
4. Configure sliding windows, minimum calls, failure rates, slow-call rates, timeouts, open waits, half-open probes, and recovery based on real traffic.
5. Distinguish circuit breakers, timeouts, retries, bulkheads, rate limiters, single-flight, and cache-aside fallbacks; understand ordering to avoid load amplification.
6. Build a fail-safe read path for Caffeine L1 → Redis L2 → DB with controlled fallbacks and without treating every Redis error as a cache miss.
7. Integrate with Spring Cache/Spring Boot/Resilience4j, understanding the limits of `CacheErrorHandler`, `@Cacheable`, and Spring AOP advice ordering.
8. Choose stale/no-stale policies by business data, handle authorization, negative caching, and write-through/invalidation while the cache is OPEN.
9. Measure effectiveness via state transitions, blocked calls, Redis p95/p99, fallback QPS, DB pool saturation, revision mismatches, and API SLOs.
10. Test Redis outages, failovers, half-open probe storms, replica lag, partial failures, concurrent cache misses, and recovery without overloading the DB a second time.

## 1. The Problem: Cache Fails, and the Data Source Can Collapse Too

An API processes 20,000 reads/second. When Redis is healthy, most of these are cache hits; the DB bears only a few hundred queries/second.

If Redis starts timing out continuously:

- Each request may wait for the Redis timeout, say 250 ms, before trying the DB.
- Some clients auto-retry Redis 2–3 times, multiplying delay.
- Connection pools/thread pools accumulate waiting requests.
- 20,000 requests lose their cache tier simultaneously and pour into the DB.
- The DB pool fills quickly, API p99 spikes, and upstreams begin timing out.
- Those timeouts trigger client retries, widening the incident.

This is **failure amplification**: a failing optimization dependency takes down the authoritative source and the entire system API.

A circuit breaker helps **stop attempting calls to a dependency with a high probability of failure**, giving it time to recover and reducing the overhead of futile calls. However, **circuit breakers do not automatically reduce the number of fallbacks to the DB**. Protecting the source requires adding bulkheads, rate limiters, bounded queues, and a valid error/stale policy.

## 2. Cache Model and Circuit Breaker Placement

A common cache-aside read path:

```mermaid
flowchart LR
    A["API read"] --> L1["Caffeine L1"]
    L1 -->|MISS| B["Circuit breaker Redis READ"]
    B -->|CLOSED / permitted probe| R["Redis L2 GET"]
    B -->|OPEN / reject| F["Fallback policy"]
    R -->|HIT| X["Response"]
    R -->|MISS| S["Source load budget"]
    R -->|ERROR| F
    F --> S
    S --> DB["DB / authoritative source"]
    DB --> X
    L1 -->|valid HIT| X
```

**The breaker's scope must be clear:** it monitors the Redis GET client or a cache port called by the application; it should not wrap the entire business method (including DB, authorization, HTTP serialization) as a measure of Redis errors.

If the breaker wraps the entire request handler, a 400 validation error or DB timeout could be counted as a Redis failure. The mechanism would then OPEN erroneously and fail to isolate the real fault.

### Separating Three Concepts

- **Is the dependency healthy?** The circuit breaker manages Redis connectivity/latency.
- **Is the cached value usable?** TTL, source revision, key scope, serializer, and authorization decide.
- **Can the alternate path handle the load?** Source budget and load shedding decide.

Answering only one of the three is insufficient to serve users safely.

## 3. What Is a Circuit Breaker?

A circuit breaker is a **stateful guard** standing in front of calls to a dependency. It records outcomes of permitted calls and decides whether to keep calling or reject fast.

Three main states:

| State | Allowed to Call Redis? | Behavior |
| --- | --- | --- |
| **CLOSED** | Yes | Tracks successes/failures/slow calls in a window |
| **OPEN** | No, except special mechanisms | Fast reject; shifts to fallback policy or returns error |
| **HALF_OPEN** | Limited number of probes | Probes recovery, then CLOSEs or OPENs again |

Some libraries also offer administrative states like DISABLED, FORCED_OPEN, or METRICS_ONLY; those are not the three normal operating states and must be used with control.

**A circuit breaker is not a Redis lock, Redis TTL, distributed mutex, or retry system.** It is a decision maker on whether to invoke a dependency right now.

## 4. The CLOSED → OPEN → HALF_OPEN Lifecycle

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow rate exceeds threshold with enough samples
    OPEN --> HALF_OPEN: Wait duration expires, retries permitted
    HALF_OPEN --> CLOSED: Probes meet recovery criteria
    HALF_OPEN --> OPEN: Probes fail/slow beyond criteria
    CLOSED --> CLOSED: Record normal calls
    OPEN --> OPEN: Most calls rejected fast
```

### CLOSED

- All requests are permitted into the dependency subject to other guards.
- Records successes, designated errors, and slow calls.
- Once the window reaches `minimumNumberOfCalls` and failure/slow rates cross thresholds, transitions to OPEN.

### OPEN

- Requests skip Redis GET in most cases, avoiding paying the cost of every timeout.
- Callers receive a signal like Resilience4j's `CallNotPermittedException` or a `CIRCUIT_OPEN` outcome at the cache port.
- Policy decides whether to use valid L1, call DB with bounds, or fail fast.
- OPEN does not guarantee Redis is offline; Redis may already have recovered during the wait window.

### HALF_OPEN

- Permits only a set number of probes to try Redis, rather than reopening 100% of traffic immediately.
- Probe outcomes determine whether to CLOSE or reopen OPEN.
- Consider whether Redis just restarted with an empty cache and whether the DB can survive a refill miss storm.

**State transition does not imply data freshness.** Redis starting to answer PONG/GET successfully does not prove cached values are up to date relative to the DB.

## 5. Example Timeline of a Timeout Episode

```text
t=00s Redis GET p95 normal ~3ms. Breaker CLOSED.
t=10s Redis hits network partition, GET timeout 200ms.
t=11s Errors in window hit threshold -> breaker OPEN.
t=11..21s New Redis calls fast-rejected.
t=21s Breaker allows up to 5 HALF_OPEN probes.
t=21.1s 5 probes complete per measurement rules.
t=21.2s If good enough -> CLOSED, else -> OPEN.
t=22s System must still control cold misses and DB budget.
```

This is an **illustrative timeline**, not standard Spring Boot/Resilience4j timeouts. Actual state transitions depend on traffic, sample counts, configured thresholds, scheduler/caller behavior, and exception types.

If no incoming requests arrive while OPEN, some implementations transition to HALF_OPEN only when a request arrives after the wait duration rather than flipping automatically right at t=21. Never assume background probing exists unless explicitly configured.

## 6. Cache MISS Is Not a Redis Error

A Redis GET returning nil because the key is absent is a **correct result**, not a sign Redis is broken.

| Redis GET Result | Cache Port Outcome | Counts as Breaker Failure? |
| --- | --- | --- |
| Value exists, valid | HIT | No |
| Key absent | MISS | No |
| Valid value representing NOT_FOUND | NEGATIVE_HIT | No, if domain permits |
| Key TTL expired | MISS/EXPIRED | No |
| Old source revision value | STALE | Usually not a Redis infrastructure failure |
| Redis connection refused | INFRA_ERROR | Yes |
| Redis command timeout | TIMEOUT | Yes |
| Redis auth failure | INFRA_ERROR/config incident | Usually yes, plus separate alert |
| Payload fails to deserialize | DESERIALIZE_ERROR | Depends on breaker scope; track separately |
| Caller lacks permission | DENY | Must not be counted as Redis failure |
| DB query fails after cache miss | SOURCE_ERROR | Do not count as Redis failure |

**Classify before measuring.** If every cache miss is recorded as a failure, the breaker will OPEN right when the system needs to warm up, even while Redis is completely healthy.

### Why Stale Is Not Necessarily a Redis Failure

Redis may return the exact bytes written to it, yet the value is below `minimumRevision` because invalidation has not arrived yet. That is a data freshness/policy issue—prevent serving bad data, yet do not conclude Redis TCP has failed.

You can build a separate breaker/policy for severe payload/consistency issues, but do not mix stale events with network failures and misdiagnose the infrastructure.

## 7. Timeouts Are a Prerequisite, Not an Automatic Breaker Feature

A circuit breaker **does not always cancel or bound a hanging call**. If a Redis GET takes 5 seconds while the request deadline is 300 ms, the breaker sees the outcome too late.

Set timeouts at the right layers:

- TCP connect and TLS negotiation.
- Redis command timeout.
- Pool acquisition if the client uses borrowed connections.
- Total API request deadline.
- `TimeLimiter` for asynchronous operations where appropriate.
- DB fallback query timeout and global source budget.

Example budget for a 350 ms API:

| Item | Illustrative Budget |
| --- | ---: |
| Auth/validation/key build | 25 ms |
| Redis acquire if any | 20 ms |
| Redis GET + decode | 80 ms |
| DB fallback within permit | 160 ms |
| Response/margin | 65 ms |
| **Total path** | **350 ms** |

Do not set Redis command timeout = 3 seconds thinking the breaker will protect API p99 = 350 ms. Every step must consume from **remaining request deadline**, not spend its entire declared budget when the caller is nearly out of time.

## 8. Retries and Circuit Breakers: Wrong Combination Can Multiply Load

Suppose Redis begins timing out. Each logical GET is retried three times by the client:

```text
Logical API request
  -> Redis GET 200ms timeout
  -> retry 1 GET 200ms timeout
  -> retry 2 GET 200ms timeout
  -> DB fallback
```

Total time spent on Redis attempts alone nears 600 ms, blowing the API SLO and multiplying Redis request volume.

### Principles

1. Never blindly retry a GET timeout when the request deadline is nearly gone.
2. Separate retryable network events from permanent auth/config errors.
3. Enforce total retry budgets per request and globally per dependency.
4. Use backoff + jitter to prevent synchronized retries; keep retry count low or zero when cache is optional.
5. The breaker should only record failures at the **logical Redis attempt** granularity matching instrumentation placement.
6. If retry sits inside the breaker, one CB call encompasses multiple Redis tries; if retry wraps outside the breaker, CB sees individual attempts or fast-rejects depending on decorator order.
7. Test actual decorator ordering rather than guessing from source annotation order.
8. Redis SET timeouts can have **uncertain outcomes**: the server may have applied the command despite client timeout; write retries require idempotency/versioning.

Circuit breakers do not design retry policies. Retrying cache GETs often has little value if DB fallback is safe enough and Redis is truly unhealthy.

## 9. Bulkhead and Rate Limiter: Protecting Paths the Breaker Does Not

An OPEN breaker **cuts calls to Redis**, yet the API may still receive 50,000 requests/s.

If every request blocked by OPEN hits the DB, the DB collapses. You need:

- **Bulkhead:** limits concurrent access to the DB/source.
- **Rate limiter:** limits source requests/s.
- **Queue bound:** finite number of requests waiting for permits.
- **Load shedding:** returns 429/503 or controlled fallback when capacity is insufficient.
- **Dedicated circuit breaker for DB/upstream** if genuinely needed, independent of Redis.
- **Single-flight:** coalesces same-key misses before hitting source loads.
- **Cache admission:** avoids warming millions of rarely used viewer-specific keys.

```mermaid
flowchart TD
    R["Redis GET error or CIRCUIT_OPEN"] --> P{"Fallback permitted for data?"}
    P -- "No: sensitive" --> E["Fail closed or dependency error"]
    P -- "Yes" --> B{"DB bulkhead + rate token?"}
    B -- "No" --> F["Bounded rejection / safe stale if valid"]
    B -- "Yes" --> S["Source read with deadline"]
    S --> V["Validate revision/authorization"]
    V --> O["Response"]
```

**Breakers protect Redis; bulkheads/rate limits protect the DB.** These are two distinct goals; both are needed whenever cache misses/failures can surge.

## 10. Valid Caffeine L1 Remains a Useful Lifeline

In an L1 Caffeine → L2 Redis architecture:

- If L1 HIT is still valid for TTL, source revision, and permissions: return immediately without touching Redis.
- If L1 MISS: ask Redis through the circuit breaker.
- If Redis OPEN: use bounded DB fallback or permitted stale policy.
- If L1 value is stale in permissions/source revision, **do not** return it merely to hide Redis errors.
- Since Caffeine L1 holds per-pod data, a Redis outage does not leave every pod with the exact same hotset.

A warm local cache can sharply reduce DB avalanches, but distinguish:

\[
\text{L1 hit} \neq \text{permitted stale fallback}
\]

A key existing in Caffeine does not prove the current caller is authorized to view the value. For account permissions, checkout prices, revoked rights, or data needing strong freshness, verify current authorization/source semantics separately.

### Is an L1 Circuit Breaker Needed?

Plain Caffeine is an in-process map/cache; it usually has no network dependency for a breaker to track. Caffeine loaders can call DB/Redis and become slow, yet the breaker should wrap **dependency calls/loaders**, not mark the Caffeine map broken just because the source errored.

## 11. Read Path When Redis Repeatedly Fails: State and Response Policy

Design lookups to return explicitly typed outcomes:

```text
CacheLookup<T>:
  HIT(value, sourceRevision)
  NEGATIVE_HIT(existenceRevision)
  MISS
  STALE(value, reason)
  INFRA_ERROR(cause)
  CIRCUIT_OPEN
  INVALID_PAYLOAD(cause)
```

The goal is **never using `null` for all cases**. If `null` means both "key absent" and "Redis timeout," callers think every cache error is a miss and can load the DB unboundedly.

A suggested processing path:

```text
read(subject, minRevision)
  authorize request if needed
  L1 valid hit? -> return
  Redis circuit state OPEN?
      -> skip Redis
      -> fallbackPolicy(subject, minRevision)
  Redis GET permitted:
      HIT valid -> populate L1 with valid deadline -> return
      HIT stale -> reject -> bounded source load
      MISS -> bounded source load
      TIMEOUT / INFRA_ERROR -> record breaker failure,
                               fallback policy
  fallbackPolicy:
      check classification and allowed staleness
      acquire source permit & respect remaining deadline
      DB read / authoritative source
      version-aware L1/L2 populate if still valid
      return or bounded failure
```

**CIRCUIT_OPEN is an operational dependency outcome**, not a record's value or a business `404`.

## 12. CLOSED: Choosing Thresholds Based on Failure Rates, Not Raw Counts

Suppose a configuration:

- Sliding window of 50 calls.
- At least 20 calls before evaluating transition to OPEN.
- Failure-rate threshold 50%.
- Redis GET timeouts counted as failures.
- Valid HIT/MISS counted as successes.

With 50 calls (sufficient samples), if 30 time out and 20 succeed:

\[
\text{failureRate}=\frac{30}{50}\times100\%=60\%
\]

At 60% exceeding 50%, the breaker can transition to OPEN depending on configuration and how the library evaluates outcomes. If only 3 calls arrived and all 3 timed out, min-calls 20 prevents opening despite an observed 100% rate.

### Why Is `minimumNumberOfCalls` Needed?

A staging dependency receiving 1 request/minute will hit a 100% failure rate from a single random glitch without a minimum sample count, causing false-positive circuit trips.

### Too High Min-Calls Is Also Harmful

In a cold-started production environment, 1,000 requests timing out before reaching 1,000 samples can exhaust HTTP workers. Choose min-calls based on throughput, deadlines, and maximum tolerable bad load.

**Failure-rate thresholds cannot replace timeouts.** A hanging Redis GET is not counted as a failure until it finishes or is properly timed out/cancelled.

## 13. Count-Based vs Time-Based Sliding Windows

**Count-based:** observes the last N calls.

- At high traffic, a 100-call window may represent only a few milliseconds.
- At low traffic, 100 calls can stretch over hours.
- Reacts fast by call count, though sensitive to brief bursts when the window is small.

**Time-based:** observes calls in the last N seconds.

- Easy to compare against time-based SLOs and failover windows.
- Very low traffic needs min-calls so one sample does not trip it.
- Very high traffic can pack huge call volumes into one time window.

| Workload | Considerations |
| --- | --- |
| 30,000 GET/s to Redis | Time-based of a few seconds or count-based large enough to avoid noise |
| 5 GET/s internal service | Time-based with appropriate min-calls |
| Massive timeout spike | Must trip fast enough before worker saturation |
| Periodic batch every 10 minutes | Sliding window must fit, with dedicated timeouts/bulkheads |
| Many Redis shards | Do not let one shard's error OPEN the whole cluster if healthy routes remain |

No single `50/20/50%` tuple suits every workload. Only benchmarks and fault injection can calibrate the false-trip vs slow-trip trade-off.

## 14. Slow-Call Rate: Redis Not Timing Out Yet Still Causing Bottlenecks

A Redis command normally takes 2–5 ms, jumping to 180 ms after a network issue—still below a 250 ms timeout.

Every call "succeeds," so the failure rate is 0. Yet API p99 breaches SLO and request concurrency climbs.

You can use:

- `slowCallDurationThreshold`: threshold beyond which a permitted call is considered slow.
- `slowCallRateThreshold`: percentage of slow calls triggering a trip after min-calls.
- Redis command timeout is a separate bound; slow-call thresholds do not cancel commands.

Example:

```text
100 calls in sliding window
80 calls finish in 160ms
20 calls finish in 4ms
slowCallDurationThreshold = 100ms
slowCallRate = 80%
slowCallRateThreshold = 60%
=> can OPEN even with 0% Redis exceptions.
```

**Measure duration inside the Redis port**, without wrapping DB fallbacks inside Redis slow-call latency. Otherwise, the breaker will trip because the DB is slow while Redis is healthy.

## 15. OPEN: Handle CallNotPermitted as a Distinct Path

With Resilience4j, an OPEN breaker typically rejects calls with a signal like `CallNotPermittedException`. This is not an exception indicating Redis just failed on the current call: **Redis was not called**.

Prioritize:

1. Emit `cache_circuit_rejected_total` per logical dependency.
2. Transition to a budgeted fallback policy.
3. Do not loop-retry Redis on "circuit open"; this produces fast exception/log noise.
4. Do not record each rejection as a new Redis network failure.
5. Do not leak internal stack traces to API clients.
6. Do not generate a `404 Not Found`.
7. Do not attempt to open new Redis connections to bypass the breaker.

### What Happens If All Instances OPEN?

Each app pod has its own breaker and may detect errors and transition to OPEN together. Redis sees reduced traffic; however, **the source DB can be hit simultaneously**. You need a fleet-level source budget, or conservative per-pod budgets sized to headroom with load shedding.

## 16. HALF_OPEN: Probe Recovery Without Opening the Floodgates

When the OPEN wait expires, the breaker allows a few calls to test Redis.

If configured:

```text
permittedNumberOfCallsInHalfOpenState = 5
```

then each breaker instance allows up to 5 permitted calls before having enough data to decide, depending on library semantics. Other requests during HALF_OPEN may be rejected until the decision completes.

### Dangerous Scenario

- 40 pods exist.
- Each pod allows 5 HALF_OPEN probes.
- All pods probe a booting Redis simultaneously.
- Total potential probes: 200 concurrent commands.
- Upon CLOSE, 40 pods unleash thousands of Redis GETs together.
- Redis may return MISSes because the dataset was lost on restart, driving high DB load despite GET successes.

**Successful GET probes do not mean the cache is warm.** Beyond Redis availability, plan traffic ramps, warm-up, and source fallback budgets.

### Reducing Synchronization

- Add jitter to OPEN wait durations where supported/custom configured.
- Reduce probes per instance.
- Enforce a global load budget on the recovery path.
- Prevent a broken/missing test key from counting as a Redis failure when MISS is valid.
- Pick probes representative of the GET/path/serializer/topology rather than just TCP PING.

## 17. Probe Success Is a Technical Condition, Not Data Consistency

There are multiple levels of verification:

| Probe | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| TCP connect | Network socket open | AUTH, GET, cache values |
| Redis PING | Server receives/replies basic command | Memory pressure, GET p99, correct data |
| GET synthetic key | Read path runs | Schemas across all cache regions |
| GET + deserialize test envelope | Basic client/serializer works | Tenant/ACL, latest source revision |
| Representative real GET | Some routes work | All Redis Cluster shards |
| Source revision comparison | One snapshot meets version | All values system-wide are current |

HALF_OPEN should pick calls representative enough of the dependency without leaking sensitive content for probing. Avoid running continuous PINGs straight through the breaker if application GETs follow paths with different timeout/command semantics.

**Never use circuit state CLOSED as a "data is consistent" flag.** It only reflects dependency health under chosen criteria.

## 18. Spring Cache Does Not Provide a Circuit Breaker Automatically

A method:

```java
@Cacheable(cacheNames = "productSummary", key = "#tenantId + ':' + #id")
public ProductSummary get(String tenantId, String id) {
    return repository.load(tenantId, id);
}
```

does not automatically gain a Redis circuit breaker just by having Resilience4j on the classpath.

In the Spring Cache abstraction, cache lookups occur **before the method body executes**. If you want the breaker around Redis GET:

- Equip the breaker inside the adapter/port performing Redis GET.
- Or use a custom `Cache`/`CacheManager` decorating Cache operations with the right scope.
- Or use an explicit L1/L2/DB read coordinator rather than relying solely on annotations.
- If putting `@CircuitBreaker` and `@Cacheable` on the same method, verify actual AOP advice ordering; one advice may not wrap Redis operations as expected.

### The CacheErrorHandler Trap

Spring Cache provides `CacheErrorHandler` for get/put/evict/clear errors. If the handler **swallows GET exceptions**, the framework may proceed to invoke the method like a cache miss. When that happens:

- Redis timeouts can get treated as MISSes.
- A Redis breaker at the service layer may never see the swallowed error.
- DB load grows unboundedly.
- When the framework tries to put the result, Redis may fail again.
- You lose the distinction between "cache key absent" and "Redis unavailable."

**Do not deploy "any cache error -> ignore -> DB" without a global source budget and cache error metrics.**

## 19. Resilience4j: Configuring a Redis READ Circuit Breaker

Illustrative Spring Boot example with Resilience4j properties:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      redisRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 120ms
        waitDurationInOpenState: 15s
        permittedNumberOfCallsInHalfOpenState: 5
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

Meaning:

- Evaluates the last 50 completed permitted calls.
- Will not rate-trip until at least 20 calls occur.
- Failure rate ≥ 50% or slow-call rate ≥ 60% (per library semantics) can OPEN.
- Calls taking longer than 120 ms count as slow under this metric.
- Stays OPEN ~15 seconds before allowing HALF_OPEN trials.
- HALF_OPEN allows up to 5 permitted calls to assess recovery.
- With `automaticTransitionFromOpenToHalfOpenEnabled=false`, HALF_OPEN transitions are triggered when an eligible call arrives after the wait, rather than via a background timer.

**These numbers are illustrative only**, not recommended production settings. Property names and auto-configuration depend on Resilience4j + Spring Boot versions. Check dependency metadata **in the real project**, and verify the breaker instance was created with expected values at startup.

### Critical Configuration Mistake

Properties alone **do nothing** if no code actually routes calls through the breaker named `redisRead`. Declaring a breaker in YAML does not automatically wrap all Spring Data Redis commands or all `@Cacheable` methods.

## 20. Resilience4j: Illustrative Code Scoping Just the Redis Dependency

An explicit adapter for Redis GET:

```java
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.util.Optional;
import java.util.function.Supplier;

public final class GuardedRedisReader<V> {
    private final CircuitBreaker redisReadBreaker;
    private final RedisReadPort<V> redis;

    public GuardedRedisReader(
            CircuitBreaker redisReadBreaker, RedisReadPort<V> redis) {
        this.redisReadBreaker = redisReadBreaker;
        this.redis = redis;
    }

    public CacheLookup<V> get(String key) {
        try {
            Supplier<Optional<V>> call =
                CircuitBreaker.decorateSupplier(
                    redisReadBreaker,
                    () -> redis.get(key)); // MISS outcome = Optional.empty()

            Optional<V> value = call.get();
            return value.map(CacheLookup::hit)
                        .orElseGet(CacheLookup::miss);
        } catch (CallNotPermittedException open) {
            return CacheLookup.circuitOpen();
        } catch (RedisTransportException transport) {
            return CacheLookup.infrastructureError(transport);
        }
    }
}
```

This is **skeleton code**: `RedisReadPort`, `CacheLookup`, and `RedisTransportException` are application-defined; the lower adapter must accurately translate network/timeout exceptions into `RedisTransportException`. Configure `recordExceptions`/exception predicates on the breaker so Redis failures count while domain errors do not falsely trip the breaker.

### Invariants of This Code

- `Optional.empty()` is a GET MISS, counted as a successful invocation of the Redis dependency.
- Redis transport exceptions are thrown **inside the decorator** so the breaker sees them.
- `CallNotPermittedException` is caught **outside** the decorator and classified as CIRCUIT_OPEN.
- Any payload validation/business authorization happens at another layer, once appropriate bytes/values are obtained.
- DB fallbacks sit outside the decorator, so DB timeouts do not count as Redis failures.
- If the Redis client already swallowed/normalized transport exceptions into `Optional.empty()`, the breaker **cannot see the errors**.

A production adapter also needs deadlines/cancellation, circuit configuration registries, retries, metrics, defensive parsing, tenant scoping, and tests against real Spring/Redis.

## 21. @CircuitBreaker on a Service Method: Easy to Wrap the Wrong Scope

A seemingly reasonable setup:

```java
@CircuitBreaker(name = "redisRead", fallbackMethod = "fallback")
@Cacheable(cacheNames = "productSummary", key = "#id")
public ProductSummary getProduct(String id) {
    return repository.load(id);
}
```

**Should not be used as a production recipe** without verifying advisor ordering and boundaries:

- `@Cacheable` can return a cache HIT directly so the method body never runs.
- If Redis GET fails inside the caching advice, it may occur **outside** what `@CircuitBreaker` measures, depending on proxy/aspect ordering.
- On a legitimate cache miss leading to the DB method, DB errors can OPEN the `redisRead` breaker even though Redis GET is healthy.
- `fallbackMethod` can accidentally read the DB unboundedly every time the circuit is OPEN.
- Spring Cache's error handler may swallow GET exceptions before Resilience4j ever sees them.

### An Easier-to-Verify Design

Create a separate adapter:

```text
AuthorizedBusinessService
  -> CacheReadCoordinator
      -> Caffeine L1
      -> GuardedRedisReadPort      [CircuitBreaker redisRead]
      -> BudgetedSourceReadPort    [Bulkhead + rate limit + deadline]
```

At this layer, Redis calls have exact types and exceptions. Business methods receive `CacheLookup` and decide whether fallback is allowed or fail-closed is required.

**Multiple annotations on one method do not prove resilience policies execute in the order you intended.** Test with a simulated Redis timeout and assert the cache port stops being invoked after the breaker opens.

## 22. Cache Reads and Cache Writes Need Not Share One Breaker

Separate concepts:

- `Redis GET` answers cache HIT/MISS.
- `Redis SET` populates cache.
- `Redis DEL/UNLINK` invalidates.
- `Redis PUBLISH` or stream/event operations sync L1, if chosen.
- Redis Lua/scripts or transactions may have distinct correctness semantics.

**A single breaker for all of Redis** is simpler but can sever invalidation paths when the read path fails. That is especially dangerous when DB commits succeed while Redis invalidations are blocked indefinitely.

### Scenario Example

```text
Redis GET times out repeatedly -> redisReadBreaker OPEN.
A DB update rev60 happens.
Application needs to invalidate Redis key and send L1 event.
If same OPEN breaker blocks DEL too:
  rev59 key may stay present.
When GET breaker CLOSEs, old rev59 key can hit again.
```

Separate paths are needed:

| Operation | Breaker/Policy | Correctness |
| --- | --- | --- |
| GET | redisRead breaker | Cache miss/error fallback within budget |
| Cache-aside SET | redisWrite breaker or monitored best-effort policy | Never regress source revision |
| DEL/invalidation | Reliable invalidation pipeline, retry/outbox/reconcile | Never silently skip and mark complete |
| WRITE-THROUGH | Do not auto-skip cache writes like cache-aside | Check commit contract, dual-write, compensation |
| Publish L1 invalidation | Durable event/reconnect/replay per policy | Never lose permission/revision updates |

If all commands go to the same shared failing Redis primary, separate breakers do not make the server healthier. Still, they prevent **conflating read optimization with mutation correctness**.

## 23. Cache-Aside vs Write-Through When Redis Is OPEN

### Cache-Aside

The DB source is authoritative. When a cache SET fails, a request that already read the DB can still return correct data; the cache is simply colder.

However, if a DB update succeeds and Redis DEL fails, the old key can persist and be reused once the circuit CLOSEs. Needed:

- After-commit invalidation with retries/durable events.
- Revision floors or versioned keys.
- Never return stale if version is below contract.
- Reconcile when the cache recovers.

### Write-Through / Write-Behind

When the cache sits in the write path or holds a write buffer, an OPEN circuit severely affects semantics:

- DB write succeeds while cache write fails.
- Cache write succeeds while DB commit rolls back.
- Write-behind queue fails to flush due to Redis failure.
- Caller receives ACK even though data has not reached the authoritative source.

**Do not simply "ignore cache exceptions" on the write path** without classifying whether the cache is optional or part of the consistency contract. If Redis holds unpersisted write-behind data, an OPEN circuit is a data-loss issue, not merely latency.

A breaker serving the read path is not a transaction coordinator.

## 24. Negative Caching When Redis Fails: Do Not Cache Timeouts as NOT_FOUND

Suppose:

```text
GET customer:17 -> Redis timeout
Code catch(Exception) -> return null
Controller treats null -> 404
Global @Cacheable caching null -> negative caches for 5 minutes
```

When Redis recovers, requests may still receive 404 even though the customer exists in the source DB.

Distinguish:

| Reason | Can Negative-Cache? |
| --- | --- |
| DB/source confirms non-existence | Possibly, with appropriate TTL and key scope |
| Redis GET returns nil | **Insufficient** to conclude DB lacks data |
| Redis timeout | No |
| Breaker OPEN | No |
| Redis deserialize error | No |
| DB timeout | No |
| Authorization denied | Must not mix with global existence cache |
| Source returns 404 from valid authoritative lookup | Consider CREATE/RESTORE/tenant semantics |

**Circuit breakers must preserve ERROR details** so cache-aside coordinators do not accidentally enter negative caching branches.

## 25. Stale Fallback: Only When the Data Contract Permits

When Redis is OPEN, some systems want to serve expired Caffeine L1 entries to spare DB QPS. This is an application-level **stale-on-error** strategy, distinct from Redis GET being down.

Suitable for:

- Public catalogs with declared allowable staleness.
- Article metadata that does not govern permissions.
- Non-sensitive public avatars/images when slow to change.
- Static feature rollouts not needing instant consistency.

Should not use stale fallbacks for:

- Access permissions that may have been revoked.
- Checkout prices, transactions, balances/quotas at decision time.
- Session validity, account suspension, credential revocation.
- Regulatory data that must reflect updates immediately.
- Responses with personal fields a subject can publicly revoke.

### Stale Envelope

A value can carry:

```json
{
  "sourceRevision": 2401,
  "schemaVersion": 3,
  "cachedAt": "2026-12-05T02:00:00Z",
  "validUntil": "2026-12-05T02:00:30Z",
  "maximumStaleUntil": "2026-12-05T02:01:00Z",
  "visibilityScope": "PUBLIC",
  "payload": {
    "displayName": "Sample item"
  }
}
```

This is an **illustrative data envelope**, not a built-in feature of Caffeine/Redis/Spring Cache. Deadlines across different clocks must account for clock skew; `cachedAt` does not prove current source revision.

**Absolute stale bounds and proper data classification are required.** If a Redis outage lasts 20 minutes, do not reset `maximumStaleUntil` on every L1 read into infinite staleness.

## 26. Stale-While-Revalidate and Stale-If-Error Do Not Replace Breakers

HTTP has directives such as:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

or:

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

They act on HTTP caches (browsers/CDNs/proxies) where providers and policies allow; **they do not configure a Redis circuit breaker inside Spring Boot**.

Conversely, an OPEN Redis breaker does not determine whether a CDN copy is still fresh or serving stale. A CDN cache hit response may bypass the application altogether.

### Coordination

1. Classify public/private data.
2. If public data accepts staleness, define end-to-end freshness SLOs.
3. Redis/Caffeine fallback has bounded staleness at origin if policy allows.
4. Separate CDN stale windows must not push total staleness past accepted limits.
5. Invalidation/source revision paths must be designed to avoid refilling CDNs with stale copies.
6. Never enable stale-if-error for HTTP responses carrying permissions/checkout/private data against contract.

**Circuit breakers govern dependency calls; HTTP stale directives govern cached HTTP representations.** Both policies must coordinate without replacing one another.

## 27. Breaker Scope: By Operation, Dependency, Shard, or Tenant?

A single `redisRead` instance shared system-wide can be too broad or appropriate depending on topology.

### Standalone Redis

One read breaker for the Redis dependency is usually reasonable, as all GETs hit the same endpoint instance.

### Multi-Primary Redis Cluster

If only one shard/node fails, a global breaker may block GETs for all slots, hurting hit rate and raising DB QPS unnecessarily.

You can organize per logical cluster endpoint/shard routing **if partitions can be accurately identified and breaker counts managed**. However:

- Redis MOVED/ASK changes slot ownership; breakers pinned to old nodes can become obsolete.
- Cluster clients automatically retry/redirect with their own semantics.
- A Redis timeout on a routed request can be hard to attribute to an exact node mid-topology-change.
- Per-key breakers are an anti-pattern (huge cardinality).
- Per-tenant breakers can help isolate noisy tenants, though they do not necessarily reflect Redis infrastructure health.

### Granularity Guidelines

| Granularity | Pros | Cost |
| --- | --- | --- |
| One breaker for shared Redis | Simple, cheap | Loses availability of healthy shards |
| One breaker for Redis READ + one WRITE | Separates semantics | Does not split shards |
| Breaker per backend/shard group | Isolates partial failures | Complex routing/config/recovery |
| Breaker per cache region | Policy per data class | Multiple regions sharing Redis may trip unsynchronized |
| Breaker per individual key | Almost never justified | Massive memory/cardinality |

**Breaker scope should match proven failure domains**, not just class/code layout. Add latency/error metrics to decide reasonable partitioning.

## 28. Local Breakers Per Pod vs Shared Circuit State?

Resilience4j `CircuitBreaker` normally stores state in the JVM process. With 20 Spring Boot pods:

- Pod A may be OPEN while Pod B remains CLOSED due to different sample windows.
- An idle pod may not detect a Redis outage until traffic arrives.
- 20 pods may transition to HALF_OPEN together after the wait period.
- When Redis recovers, each pod closes its breaker based on its own probes.
- Some pods may experience failures due to a network segment rather than the global Redis server.

This is **not inherently wrong**; local circuits are simpler and avoid depending on shared state while Redis itself is failing. For very large fleets, however, avoid coordinated recovery storms and understand routing.

### Should Circuit State Be Stored in Redis?

Not by default. If Redis itself is the failing dependency, using Redis to read/write breaker state can make the breaker **fail right when needed most**.

For fleet-wide feedback you can use:

- Global source budgets via an independent mechanism (or conservative per-pod quotas).
- Gateway load shedding.
- Metrics/alerting and manual operational guards.
- An independent shared health control plane, if truly necessary.

**A local breaker is an instance's health estimate**, not the single source of truth for the whole Redis Cluster.

## 29. Circuit Breakers Differ from Distributed Locks and Stampede Protection

A hot key expires:

```text
1000 concurrent requests GET product:p17
Redis healthy -> 1000 GET MISSES
DB hit with 1000 loads without coalescing
Redis breaker stays CLOSED because GET returned valid MISS
```

Because MISS is not a Redis failure, the circuit breaker will **not prevent** this situation.

Needed:

- Per-key single-flight in Caffeine/loader.
- Distributed single-flight/lease if needed across pods, with fencing on lease expiry.
- Global DB QPS/concurrency budget.
- TTL jitter/prewarm for keys expiring together.
- Conditional admission/negative-caching.

Conversely, during a Redis outage:

```text
1000 requests Redis timeout
Breaker OPENs after enough samples
Remaining 1000 requests skip Redis
Yet can still all hit DB if fallback is blind
```

**Circuit breakers stop futile calls to failing dependencies; single-flight stops duplicate source loads; bulkheads stop source overload.** Do not use one mechanism's name for all three.

## 30. Response Policy When Circuit Is OPEN

When Redis cannot be used, response choices cannot be uniform across every cache region.

| Data Type | Reasonable Policy to Evaluate |
| --- | --- |
| Public catalog | L1 valid hit; bounded DB; stale possible with hard limits and SLO approval |
| Static content | CDN/browser cache per HTTP policy; origin can use immutable assets |
| Display feature config | Last-known-good snapshot possible if policy accepts |
| Access permissions / disabled account | Authoritative check, fail closed if unverifiable |
| User order status | Authz never skipped; bounded DB/read replica meeting revision |
| Checkout price | Never use stale as final price; authoritative source or fail fast |
| Display inventory | Labeled stale possible; verify source when placing order |
| Session/token/credential | Never cache stale to authorize actions |
| Public negative NOT_FOUND | Use only source-confirmed negative hits still valid |
| Consistency-critical data | Never allow stale fallback just because Redis is OPEN |

### Signals to Callers

- 200 when valid data exists per contract.
- 429 when request is throttled under rate-limit policy.
- 503 when dependency/source is unavailable and no safe fallback exists.
- 403/404 only when authz/business genuinely decides so, never from Redis timeouts.
- HTTP `Retry-After` can help during server overload per policy, but do not promise an uncertain recovery time.

**Never turn every `CallNotPermittedException` into 404 or stale response data.** It is a system-protection detour, not a business outcome.

## 31. Redis Recovers Yet Cache Is Cold: A CLOSED Breaker Is Still Dangerous

Suppose Redis just restarted with an empty cache dataset:

```text
OPEN (Redis unreachable)
    |
    | Redis restart completes
    v
HALF_OPEN -> 5 GETs
    |
    | 5 GETs return nil quickly, no exceptions
    v
CLOSED
    |
    | 20,000 GET/s, 90% MISS because Redis cold
    v
DB load spike if unbounded
```

Here the breaker worked **correctly**: it measures transport health, and Redis GET nil succeeded. Yet Redis health does not guarantee hit rates or DB capacity.

### Post-Recovery Warm-Up Policy

- Keep global source rate/concurrency budgets independent of the breaker.
- Prewarm hot keys from source at calculated batch/rates.
- Valid remaining Caffeine L1 reduces cold misses.
- Use request coalescing/hot-key single-flight.
- Enforce admission policy: do not populate one-off cold keys.
- Ramp traffic/canary capacity gradually if the gateway permits.
- Monitor Redis MISS rate, DB pool wait, fallback rejects, p95/p99.
- When Redis memory/persistence was lost, decide whether to restore snapshots; never treat restored stale data as valid by default.

**"CLOSED means the system recovered" is an incomplete criterion**; the system only truly recovers when API SLOs, DB headroom, and correctness are all met.

## 32. Sentinel, Redis Cluster, and Failover: Distinguishing Failure Types

Redis topology shapes how clients perceive failures:

| Event | What Client May See | How to Reason |
| --- | --- | --- |
| Standalone Redis process stops | Connection refused/timeout | Infrastructure failure |
| Sentinel leader election | Connection reset, re-discovery delay | Transient availability event |
| Redis Cluster reshard | MOVED/ASK redirect | Driver handling properly is operational routing, not automatically an outage |
| Primary failover | READONLY error, reconnect, replica lag | Must refresh routing; do not treat stale replica as strong read |
| Single-AZ network partition | Only some pods fail | Per-pod breakers may diverge |
| Redis CPU saturation | Slow commands, occasional timeouts | Slow-call and failure rate |
| Memory maxmemory eviction | High GET misses | Not a transport failure |
| Client pool exhausted | Long connection waits | Local resource/capacity failure |
| Serializer schema mismatch | Decode exceptions | Payload/version incident, not necessarily Redis server failure |

### Redis Cluster Redirects

If a cluster-aware client handles MOVED/ASK internally and GET succeeds, the breaker should generally record a success for the **logical Redis operation**. If redirects loop indefinitely due to misconfiguration or stale slot maps leading to timeout/exception, that is a failure worth measuring.

**Do not record valid redirects as Redis errors** and trip the entire cluster breaker. Multi-key cross-slot commands must also be properly designed; a programming `CROSSSLOT` error should not be mistaken for a network outage and retried repeatedly.

### Replica Reads

Redis replication is usually asynchronous. Diverting reads to a replica to "relieve a failing primary" can return older source revisions. Acceptable for public catalogs; permissions, revocations, or read-your-writes require primary/source/appropriate version floors.

## 33. Pool Saturation and Redis Server Errors Are Two Failure Domains

Some systems use connection pooling, while some Redis clients (e.g., Lettuce regular async operations) can multiplex over a connection by design.

Distinguish:

- Redis server genuinely slow.
- Connection pool exhausted because callers leaked connections.
- Application thread pool full.
- Client retries holding too many connections.
- Timeouts spent in DNS/TLS setup.
- Redis command timeout due to network, not Redis CPU.
- System slow in JSON deserialization after GET.

If a breaker wraps the entire `get(key)` adapter including pool waits and decoding, it can open due to client resource/serializer failures rather than Redis availability. That **can still be useful protective behavior**, but alerts/metrics must classify the root cause accurately to fix the right component.

### Diagnostic Example

```text
redisReadBreaker = OPEN
redis_command_p99 = 5ms (for calls reaching server)
client_pool_wait_p99 = 450ms
pool_active = max, pool_idle = 0
server_cpu = 20%
```

The root cause is likely a leak/pool sizing/queue overload in the app, not the Redis server. Adding Redis CPU capacity will not fix this.

**Do not look solely at breaker state and declare "Redis is down."** A breaker detects configured outcomes, not root-cause diagnosis.

## 34. Circuit Breakers and TimeLimiters in Synchronous vs Async Code

A Spring MVC service may call Redis via synchronous `RedisTemplate`; a reactive WebFlux service may use reactive Redis operations.

Different considerations:

**Blocking**

- Threads stay blocked during GET until command timeout/exception.
- Redis driver timeouts are critical.
- Circuit breakers inspect outcomes after the method returns/throws.
- Bulkheads bound concurrent calls, especially when DB fallbacks also block.

**Async/Reactive**

- Can apply `TimeLimiter`/timeout operators and circuit breaker operators per library.
- Cancellation/completion signals must be verified to actually stop operations.
- A subscriber-side timeout does not automatically cancel a Redis command already sent to the server.
- Retry operators must bound attempts and respect request deadlines.
- Never call blocking JDBC directly on reactive event loops when using WebFlux.

### Do Not Uncontrolled Double-Wrap

With Redis driver timeout 300ms, Reactive timeout 100ms, HTTP deadline 150ms, and Resilience4j TimeLimiter 120ms: which timer is the source of truth? If the reactive subscriber times out while the TCP command continues running, throughput/connection pressure persists.

Pick one **overall deadline** and clear per-stage timeouts; monitor cancelled-yet-still-running work where the framework/driver permits.

## 35. Writing Cache After Breaker Opens: Avoid Loading Old Revisions

A request while the breaker is OPEN can fall back to the DB and get product revision 90. When Redis reopens, an older in-flight request started earlier may SET revision 89.

```text
t0 Request A GET Redis slow, later source loads rev89.
t1 DB COMMIT rev90, invalidation event processed.
t2 Breaker OPENs due to Redis timeouts.
t3 Request B source loads rev90 via fallback.
t4 Redis recovers.
t5 Late Request A PUTs rev89 into Redis.
t6 Request C Redis HITs rev89, thinking cache recovered.
```

### Publish Conditions Required

- Cache values carry source revision/generation.
- Redis writes use atomic conditional version checks or versioned immutable keys.
- If keys are deleted on invalidation, revision floors/tombstones protect against old loaders.
- Read paths reject source revisions below minimum required.
- Events are idempotent and do not downgrade cache when arriving out of order.
- READ/WRITE breakers do not replace versioning protocols.

**Breakers only control whether to call Redis; they do not prevent regressing data** after recovery.

## 36. Invalidation During Outages: Must Not Be Silently Lost

When the DB commits rev91, the application needs to invalidate cached rev90. If Redis is unreachable and `redisWriteBreaker` is OPEN:

- A cache-aside write can still commit in the DB.
- Invalidation cannot execute immediately.
- Redis may retain rev90 if failover only caused temporary connection loss.
- When the Redis read breaker transitions OPEN → CLOSED, requests can hit rev90.
- Caffeine L1 on other pods may also retain rev90.

### Durable Workflow

1. DB update and outbox event in the same DB transaction.
2. Worker picks up events with retries and idempotency.
3. If Redis cannot invalidate, the event stays pending/retryable.
4. Generation/source floors ensure the read path never trusts rev90.
5. When Redis recovers, workers drain backlogs in order/version.
6. Verify after-commit visibility and reconcile if events were lost.
7. Never mark an event complete just because an OPEN breaker skipped the call.
8. Do not send a full retry storm at a recovering Redis; process backlogs under a quota.

**Invalidation failures affect correctness, not just hit rate.** Therefore an OPEN breaker must never turn a failed invalidation into a silent success.

## 37. Pseudocode: Coordinator with Bounded Source Fallback

An explicit read path:

```java
public Result<ProductView> getProduct(
        RequestContext ctx, ProductId id) {

    // Authorization must always execute when required by business.
    authorization.requireRead(ctx, id);

    ProductView local = caffeine.getIfPresent(id);
    if (validForCaller(local, ctx)) {
        return Result.ok(local);
    }

    CacheLookup<ProductView> remote = guardedRedis.get(id.asKey());

    if (remote.isHit() && validForCaller(remote.value(), ctx)) {
        populateLocalWithinDeadline(id, remote.value());
        return Result.ok(remote.value());
    }

    // Redis MISS, STALE, ERROR, or OPEN must be classified separately.
    if (remote.isInfrastructureError() || remote.isCircuitOpen()) {
        cacheMetrics.recordDegradedRead(remote.kind());
    }

    // Stale fallback must pass policy and separate absolute deadline.
    ProductView stale = eligibleStalePublicValue(id, ctx);
    if (stale != null && policy.permitsStale(ctx, stale)) {
        return Result.okWithStaleSignal(stale);
    }

    // Acquire source permit, respecting remaining request deadline.
    try (SourcePermit permit = sourceBudget.acquireOrReject(ctx)) {
        ProductView authoritative = db.loadCurrent(id, ctx);
        publishCacheIfCurrent(id, authoritative);
        return Result.ok(authoritative);
    } catch (SourceBudgetExceededException overloaded) {
        return Result.unavailable("SOURCE_BUDGET_EXCEEDED");
    }
}
```

This is **architectural pseudocode**, not runnable Spring Boot code. The interfaces (`Result`, `RequestContext`, `SourceBudget`, `ValidityPolicy`) are application-implemented. A real project must separate DB errors into timeout/overload/not-found rather than catching generically and returning default data.

### Race Concerns

- Authorizing at request start may be insufficient if revocation occurs between source load and response; define the security consistency contract.
- `eligibleStalePublicValue` must not serve private profiles or stale ALLOW permissions.
- `publishCacheIfCurrent` must prevent regression.
- Source budgets may be needed fleet-wide; 100 permits/s per pod across 40 pods is 4,000/s.
- When the cache breaker is OPEN, do not let every request attempt to fix Redis before falling back.

## 38. Protecting Source Budgets at Fleet Scale

Suppose the DB has headroom for 1,000 reads/s when Redis fails across 20 pods.

Allocating 50 fallback reads/s per pod sounds sensible:

\[
20 \times 50 = 1.000/s
\]

In reality:

- Pod counts change via autoscaling.
- Traffic is uneven.
- DB query costs vary by key.
- Some pods run background jobs.
- The DB already carries baseline load before the outage.
- Multi-AZ latency/connection pools have their own headroom.

You can use **global rate allocation** independent of Redis or conservative per-pod budgets plus monitoring/adaptive controls. If the global budget store also lives on the failing Redis, fallback quotas fail too; design dependency isolation or conservative local fail-safes.

### Tokens and Concurrency Coexist

- Rate limiters cap **QPS**.
- Semaphores/bulkheads cap **in-flight requests**.
- Deadlines stop permits from being held too long.
- Queue bounds stop memory from growing unboundedly.

**A DB fallback succeeding on individual requests does not prove the fleet is stable.** Evaluate totals concurrently alongside baseline source load.

## 39. Monitoring Breaker States and Fallback Effectiveness

| Metric / Signal | Question |
| --- | --- |
| `circuitbreaker_state{dependency}` | CLOSED/OPEN/HALF_OPEN of Redis GET |
| `circuitbreaker_calls_total{outcome}` | Successful, failed, rejected, slow calls |
| `circuitbreaker_state_transitions_total` | Is there flapping or abnormal transitions? |
| `redis_get_latency_p95_p99` | Does dependency meet SLO while CLOSED? |
| `redis_timeout_total` | Real timeouts or just MISSes? |
| `redis_pool_acquire_latency` | Is client contention the root cause? |
| `redis_cluster_redirects_total` | Are MOVED/ASK/failovers impacting clients? |
| `cache_l1_hit_ratio` | Is L1 still offloading when L2 fails? |
| `cache_l2_hit_ratio_conditional` | Is Redis actually warm after recovery? |
| `fallback_to_db_total{reason}` | MISS, OPEN, TIMEOUT, STALE, INVALID_PAYLOAD? |
| `source_budget_denied_total` | Is load shedding protecting the DB? |
| `db_qps / pool_wait / p99` | Is DB suffering a cache avalanche? |
| `stale_served_total / stale_age` | Are freshness contracts violated? |
| `source_revision_rejected_total` | Are stale loaders/values detected? |
| `api_error_rate / p50/p95/p99` | How do users experience the outage? |

Metric names are **logical suggestions**, not guarantees that Spring/Resilience4j emit those exact names automatically. With Micrometer/Actuator/Prometheus, check actual instrument names, tags, and versions.

### Do Not Put Raw Cache Keys in Labels

Reasonable-cardinality dimensions: dependency, instance/pod, cache region, state, outcome, environment, failure category. Never put product IDs, user IDs, disallowed tenant IDs, Redis keys, or tokens into metric labels.

**An OPEN breaker while DB QPS still spikes dangerously indicates fallback protection is insufficient.** That is a design metric, not a breaker bug.

## 40. Health, Liveness, and Readiness When Redis Is Down

When cache is optional:

- **Liveness:** JVM/process is running; a Redis outage is usually not a reason to restart the entire fleet.
- **Readiness:** an instance can continue accepting requests it can handle properly via valid L1/bounded DB fallback.
- **Dependency health:** are Redis PING/GET failing?
- **Degradation mode:** which endpoints continue operating within acceptable staleness?
- **Correctness health:** are access permissions/source revisions still guaranteed?

If Redis timeouts fail liveness, the orchestrator restarts pods en masse; Caffeine L1 hotsets vanish, and the DB gets extra cold misses—making the outage worse.

### Scenario

```text
Redis unavailable
  -> Redis breaker OPEN
  -> Valid L1 keeps serving
  -> DB fallback stays within quota
  -> Certain endpoints without safe fallback return 503
  -> JVMs stay alive and monitored
```

This can be an acceptable degraded mode if product SLOs and correctness policies permit.

**Do not use a "green Redis PING" health check to declare the entire cache recovered**: if DB revision guards, Redis writers, serializers, or invalidation backlogs are still broken, data can still be wrong.

## 41. Reproducible Tests for Circuit Breaker CLOSED → OPEN

A good test must control outcomes of the **Redis port**, without requiring real Redis to fail randomly at the right instant.

### Test Objective

1. Create a small COUNT_BASED breaker window with a defined `minimumNumberOfCalls`.
2. Stub Redis GET returning MISS/HIT for success calls.
3. Stub Redis GET throwing a typed transport exception for failure calls.
4. Send enough calls to exceed the failure threshold.
5. Assert breaker state is OPEN.
6. Invoke another read; assert the Redis port **is not called**.
7. Assert the fallback policy handles CIRCUIT_OPEN distinctly.
8. Assert DB fallback stays within source budget.

### Test Pseudocode

```java
@Test
void opensAfterEnoughRedisFailures() {
    // Arrange breaker with minimumNumberOfCalls = 4,
    // slidingWindowSize = 4 and failureRateThreshold = 50%.
    // Redis port throws RedisTransportException for 3 of 4 calls.
    // One GET returns Optional.empty(): valid MISS, not failure.

    executeFourCacheReadsThroughBreaker();

    assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

    long before = fakeRedis.attemptCount();
    CacheLookup<?> result = guardedReader.get("another-key");

    assertEquals(CacheLookup.Kind.CIRCUIT_OPEN, result.kind());
    assertEquals(before, fakeRedis.attemptCount());
}
```

This is **test harness pseudocode**: create the real breaker and fake port per project conventions. If the library counts one success after three failures in a different order, pinpoint exact transition timing via events/metrics.

### Testing Traps

Do not use `Thread.sleep(30000)` to wait for HALF_OPEN when you can control clocks/schedulers or transition test seams. Tests must be fast and deterministic; use overall timeouts to prevent hanging.

## 42. Testing HALF_OPEN Without Triggering Probe Stampedes

A test suite should verify:

- OPEN rejects calls immediately without hitting Redis.
- After open wait expires → HALF_OPEN on permitted call/probe per config.
- At most the permitted number of probes reach Redis.
- Calls beyond probe quota fast-reject.
- Probes succeeding sufficiently → CLOSED.
- Probe failure/slow rate exceeding threshold → back to OPEN.
- A Redis GET MISS counts as success, not falsely reopening OPEN.
- During HALF_OPEN, DB fallback still honors budgets.
- If a probe hangs, timeouts/deadlines keep the breaker from waiting forever.
- When dozens of pods transition to HALF_OPEN together, total probe rate does not overload restarting Redis.

### Watch Out for Success Counting Semantics

In some breaker implementations, HALF_OPEN transitions only after all permitted calls **complete**, not immediately on the first success. If probes are sparse, HALF_OPEN can linger; under concurrency, results can arrive out of order.

**Do not write unit tests assuming "5 permits = always transitions to CLOSED right after 5 calls start."** Verify exact library semantics and completed callbacks.

## 43. Integration Testing with Real Redis in Spring Boot

You can use Testcontainers for a standalone Redis integration test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class RedisCircuitIntegrationTest {
    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                     () -> redis.getMappedPort(6379));
    }

    @Test
    void redisFailureOpensAndRecoveryCloses() {
        // Inject actual guarded Redis adapter and circuit registry.
        // 1. GET existing and missing key: breaker remains CLOSED.
        // 2. Inject controlled transport timeout/failure.
        // 3. Assert OPEN + no further Redis calls.
        // 4. Restore connectivity, drive HALF_OPEN probes.
        // 5. Assert no unbounded DB fallback.
    }
}
```

This is a **skeleton**, omitting the fault-injection adapter, assertions, and project-specific config. To run for real:

1. Pin the Redis image digest/tag per CI policy.
2. Use compatible Spring Boot, Testcontainers, and Resilience4j versions.
3. Do not rely on ad-hoc container stop/start when deterministic timeouts are needed; use a network fault proxy or fake port for control.
4. Test that Redis exceptions translate into typed port exceptions before the breaker.
5. Test that HIT/MISS never OPEN the breaker.
6. Test that Redis GET timeouts and `CallNotPermittedException` are distinct.
7. Test request budgets and DB fallbacks while the breaker is OPEN.
8. If production uses Redis Cluster, run a Cluster-aware suite for redirects/failover; a standalone container does not prove full topology behavior.

**Never connect CI to production Redis to simulate an outage.**

## 44. Fault-Injection Matrix for Fault-Tolerant Caches

| Fault | Breaker Check | Business Check |
| --- | --- | --- |
| Redis TCP refused | OPEN after threshold | API does not hang, DB bounded |
| Redis GET timeout | Failed calls/slow calls | Request deadline respected |
| Redis GET MISS 100% | Does not OPEN on MISS | Cold cache does not flood DB |
| Redis GET returns stale value | Does not OPEN by default on stale | Source revision guard |
| Redis payload corrupted | Classify decode error separately | Never return wrong data or 404 |
| Client pool exhaustion | Classify resource failure | Never hold threads infinitely |
| Redis primary failover | Appropriate OPEN/HALF_OPEN recovery | Never read stale replica against contract |
| Redis Cluster reshard | Redirect handling, no trip on valid MOVED | Cache accesses right slot |
| Redis restored with empty dataset | CLOSED after GET success | Warm-up/source budget |
| Redis DEL fails after DB COMMIT | Separate read/write policy | Never resurrect old value |
| Old loader puts after invalidation | Breaker does not protect versions | Revision fencing |
| Authorization service down | Not recorded as Redis failure | Fail closed, no stale ALLOW |
| DB overloaded while Redis OPEN | Redis breaker stays accurate | Source bulkhead/reject/circuit |
| Concurrent half-open probes | Exact permit count | No probe stampede |
| Two pods diverge in state | Local breakers differ | Fleet-level fallback budget |
| CDN still cache HIT | Redis breaker not invoked | HTTP freshness not auto-updated |

When writing tests, assert both **breaker state** and **system-wide impact**. A breaker opening properly while the DB crashes is still an overall resilience design failure.

## 45. Testing "No False Trips" Is as Important as Testing Opening

An overly sensitive breaker can cause an outage while Redis is completely healthy.

### Cases That Must Prove the Breaker Stays CLOSED

- 100% GET MISS during warm-up.
- A cache key expiring at normal TTL.
- Valid negative-cache HITs.
- Product key with lower source revision while Redis transport responds normally.
- Business method throws `ValidationException`.
- Authorization service returns DENY.
- DB query after miss times out.
- HTTP request cancelled before reaching Redis (no Redis attempt).
- Redis Cluster client handles MOVED/ASK and GET succeeds.
- Cache admission decides not to write value to Redis.

### Cases Needing Separate Analysis

- Continuous serializer errors: corrupted payload/schema may need cache-region quarantine, invalidation, and migration, without necessarily indicating Redis GET network failure.
- `READONLY` during Redis failover: may be stale routing/config, bounded retry/reconnect; failure accounting must fit the operation type.
- Redis `OOM command not allowed`: memory/capacity failure; may trip write breaker while GET still works.
- Redis ACL authentication failure: configuration or secret rotation, do not retry infinitely.

**The classification matrix must become regression tests**, not remain mere documentation. One exception-handling change can silently turn MISS into ERROR and break availability.

## 46. Calculation: Effectiveness and Limits When Redis Is OPEN

A system has:

- 30,000 GET/s.
- Caffeine L1 hit 85%.
- Redis L2 hit 92% **of L1 misses**.
- Baseline DB serves 400 queries/s from other features.
- DB safe up to 1,500 total queries/s during peak.
- Redis GET timeout 250 ms during incident.
- Circuit breaker has not OPENed during the first 1 second.

### Normal Operation

\[
Q_{\text{L2}}=30.000(1-0{,}85)=4.500/s
\]

\[
Q_{\text{DB,cache-miss}}
=4.500(1-0{,}92)
=360/s
\]

\[
Q_{\text{DB,total}}=400+360=760/s
\]

### Redis Unavailable

If all 4,500 L1 misses/s attempt to go to DB:

\[
Q_{\text{DB,desired}}=400+4.500=4.900/s
\]

More than triple the 1,500/s total capacity. Opening the breaker stops **4,500 Redis timeout attempts/s**, yet **does not** reduce `Q_DB,desired`.

### Source Budget

With 1,500/s total DB capacity and 400/s baseline:

\[
Q_{\text{DB,fallback-budget}}
\le1.500-400=1.100/s
\]

Thus fallback must be capped around ≤1,100/s under the simple assumptions; remaining requests must use valid L1, an approved stale policy, or bounded rejection.

### Cost of Timeouts Before OPEN

At 4,500 L2 attempts/s and 250 ms timeout, concurrent waiting calls per Little's Law approximation:

\[
N \approx 4.500/s\times0{,}25s=1.125
\]

This is an estimate of in-flight attempts assuming steady arrivals and calls living full duration; not necessarily OS thread count with an async client. It shows **a slow-tripping breaker can accumulate huge concurrency** even with a 250 ms timeout.

**Observation:** you must coordinate breaker trip latency, Redis timeout, source fallback budget, L1 hits, and API deadlines.

## 47. Tuning Thresholds by SLO: Avoiding Too Early or Too Late

Do not copy a threshold set verbatim from sample YAML. Measure first:

1. Healthy Redis GET p50/p95/p99 latency.
2. Redis error/slow baseline at peak and off-peak.
3. Throughput per pod/per Redis shard.
4. API request deadlines.
5. Redis failover duration and response behavior.
6. DB source headroom when L2 is unavailable.
7. L1 hit rates during normal and cold workloads.
8. Proportion of cached values needing strong freshness.
9. Whether client timeout errors stem from network or pool queues.
10. Acceptable false-open and flapping rates.

### Illustrative Choices to Benchmark

| Property | Illustrative Value | What to Prove |
| --- | --- | --- |
| Redis GET command timeout | 100–200ms | Does not exceed API deadline |
| Sliding window | 50–200 calls | Statistically stable for traffic |
| Minimum calls | 20–50 | Trips before overload, few false trips |
| Failure-rate threshold | 40–60% | Separates transient errors from outages |
| Slow-call duration | Healthy p99 + margin | Avoids opening under normal Redis |
| Slow-call rate threshold | 50–80% | Protects p99 SLO |
| OPEN wait | 5–30s with jitter evaluation | Avoids retry storms without stalling recovery |
| HALF_OPEN permits | 3–10 | Reliable probes without overloading cold server |
| Global DB fallback QPS | Per source headroom | Never breaks DB when Redis is down |

**Ranges are benchmarking examples**, not absolute safety standards. An API with a 30 ms p99 target cannot share the same Redis timeout as a 2-second API without recalculating budgets.

### Flapping

A breaker oscillating OPEN↔CLOSED causes alternating Redis probes, miss refills, and DB fallbacks, making behavior unpredictable. Monitor state-transition rates; consider OPEN duration backoff, normalizing probe outcomes, and curbing retry storms—without raising open wait infinitely and stalling recovery.

## 48. Case Study A: 12-Pod Catalog, Redis Sentinel Failover

Context:

- 12 Spring Boot pods.
- Caffeine L1 in front of Redis L2.
- Sentinel-managed Redis primary–replica.
- Public catalog has 20s L1 TTL, 2-minute Redis TTL.
- API p99 target 100 ms.
- Redis failover can reset old connections and cause GET timeouts.
- DB tolerates only 600 extra reads/s.
- Display price updates bump source revision; checkout prices must check the source.

### Read Path and Breaker

1. Valid L1 hits skip Redis.
2. L1 misses pass through `redisCatalogRead` breaker.
3. When Redis repeatedly times out, breaker OPENs.
4. Requests use bounded source fallback; public catalog may have an approved stale grace window.
5. Price/checkout **never** uses stale to finalize transactions.
6. Redis reconnects/rediscovers via Sentinel client config.
7. HALF_OPEN probes GET; after success, CLOSED.
8. DB budget stays active during cold-cache refill.

### Invalidation

- DB commit publishes source revision.
- Redis DEL failures go to durable retry/outbox.
- Multi-pod Caffeine L1 does not rely solely on non-durable local events.
- Cache population uses revision-aware writes.
- Upstream CDNs have their own freshness/invalidation; Redis recovery does not purge CDNs.

### Metrics to Watch

Redis failover duration, breaker OPEN length, HALF_OPEN rejected probes, Redis p99, L1 hits, source budget denials, DB QPS/pool wait, stale-served age, source revision mismatches, checkout correctness.

**Desired outcome:** failover degrades the API controllably without turning a cache outage into a DB outage or stale checkouts.

## 49. Case Study B: Permission Cache While Circuit Is OPEN

A profile service has:

- Caffeine L1 caching part of a public profile DTO.
- Redis L2 caching shareable public projections.
- A separate authorization source deciding whether a viewer can see private fields.
- A 2-minute Redis outage.
- A user's permissions were just revoked while Redis is unavailable.

### Wrong Design

```text
Redis GET permissionDecision timeout
-> Redis breaker OPEN
-> fallback to "lastKnownAllow" in Caffeine
-> returns private profile to recently revoked viewer
```

The breaker avoided calling Redis, yet **the business logic failed severely**.

### Conservative Design

1. Authenticate principal and resolve tenant/subject from a trusted source.
2. Check current authorization per security contract, independent of optional Redis data cache.
3. If the authorization source fails, never serve stale ALLOW for private fields; fail closed/return proper error.
4. If only a public projection is needed and publicness is verified, bounded fallback via valid Caffeine L1/public DB is allowed.
5. If private data is needed, read source/projection only after ALLOW; avoid caching full private entities across viewers.
6. Never globally cache 403/404 from Redis infrastructure errors.
7. After revocation, policy generation/read guards must distrust old positive decisions, even after the Redis breaker CLOSEs again.
8. Private HTTP responses use `Cache-Control: no-store` where appropriate, never shared-cached at CDNs.

### What Must Be Tested?

- Authorized viewer warms L1, then gets revoked.
- Redis OPEN and authz service healthy: new request must be blocked.
- Redis OPEN and authz service also failing: never return private data.
- Role/policy revision changes while an old loader is still running.
- DB fallback source budget runs out of permits: return degraded error, never bypass authorization.
- Redis recovers with stale cached ALLOW: never let permission return.

**Circuit breakers do not replace security policies.** They alter request routing, so every fallback path must be security-tested.

## 50. Case Study C: One Shard Fails in Redis Cluster

A system has a Redis Cluster with 6 primary shards. One primary for one slot group fails while other shards stay healthy.

If all GETs share one cluster-wide breaker, after enough failures on the affected keys, the breaker can OPEN and block keys routed to perfectly healthy shards.

### Options

**Option A — One Cluster-Wide Breaker**

- Simple, easy to understand.
- Suitable if dependency health is treated as one failure domain.
- Can over-reduce availability during partial cluster failure.

**Option B — Breaker per Logical Shard Group**

- Better isolates partial outages.
- Requires knowing routing/slot maps aligned with the client.
- During reshard/failover, states must migrate or reset sensibly; never leave old-node breakers permanently OPEN.
- Never create per-key breakers.
- Cap breaker instance counts, metric cardinality, and lifecycle.

### Special Details

- Valid MOVED/ASK redirects should not automatically count as Redis network failures.
- An application multi-key cross-slot error is a design bug, not a transient outage.
- Redis GET nil due to eviction on a new shard is a valid MISS.
- Redis replica replication lag is not masked by a CLOSED breaker.
- In Redis Cluster, a hot key still concentrates load on its slot owner; adding primaries does not automatically shard one key.
- If failover triggers a multi-key miss burst, DB source budgets still need to hold.

**Breaker granularity should follow proven failure domains**, not diagram node counts.

## 51. Runbook When Redis Circuit Breaker Repeatedly Opens

### Phase A — Confirm Protection Is Active

1. Inspect `redisRead` breaker state, CLOSED→OPEN timestamps, and blocked call counts.
2. Confirm Redis GET attempts dropped after OPEN.
3. Confirm DB fallback QPS/concurrency **stays within budget**.
4. Check API error rate, p95/p99 latency, and service saturation.
5. For sensitive data, verify no stale/private data is served against policy.

If the breaker is OPEN yet Redis GET attempts remain high, another code path may bypass the breaker or a retry adapter is misordered.

### Phase B — Find the True Root Cause

1. Classify network refused, DNS/TLS, auth/ACL, command timeouts, MOVED/ASK, READONLY, pool waits, OOM, or serializer errors.
2. Check Redis topology, per-node Redis CPU/network/memory, and latency.
3. Measure client pool/thread/executor utilization and connection leaks.
4. Cross-check sliding window, min-calls, and failure/slow thresholds.
5. Check cache HIT/MISS: cold caches or evictions are not transport errors.
6. Verify whether the incident affects all pods/AZs or one network path.
7. Review recent deployments, credential rotations, client library changes.
8. Check whether retries/redirects are multiplying network calls.

Never conclude "Redis server failed" solely from an OPEN breaker; client-side bottlenecks can trip the breaker too.

### Phase C — Choose Recovery

1. While the dependency still fails, keep OPEN or policy-protected; do not manually force CLOSED indefinitely.
2. Fix network/Redis/pool/ACL/topology per root cause.
3. Allow HALF_OPEN probes with quotas and timeouts.
4. Once closed, retain source budgets and monitor warm-up.
5. Drain outbox/invalidation backlogs before trusting cached data with stale revisions.
6. For stale/negative caches, check schemas, revisions, and TTLs.
7. Perform traffic ramps/canaries as needed; avoid fleet-wide restarts that wipe Caffeine L1.
8. Do not `FLUSHALL` Redis just because the breaker has not CLOSED.

### Phase D — Postmortem

- How long from the first error to breaker OPEN?
- How many Redis attempts were shed and how many API requests succeeded?
- Did DB fallback stay within headroom?
- Did the breaker flap or false-trip?
- Were there any data freshness/permission violations?
- Was any invalidation backlog falsely marked complete?
- Did cache hit rates/source QPS return to baseline after recovery?
- Which thresholds, classification code, deployments, or runbooks need updating?

**A runbook must conclude by verifying correctness and capacity**, not merely a green breaker status.

## 52. Canary Rollout and Rollback of Circuit Breaker Configurations

Changing a breaker threshold can dramatically alter production behavior even without touching business code.

Example: lowering `failureRateThreshold` from 70% to 20% can cause frequent OPEN trips from transients. Raising `waitDurationInOpenState` from 10s→120s can delay recovery and prolong fallback/source load.

### Change Plan

1. Baseline Redis error rate, p99, L1/L2 conditional hits, DB QPS.
2. Select failure categories for the breaker at the cache port.
3. Validate configuration via typed schemas and log redacted effective settings.
4. Canary on a few pods rather than changing the entire fleet simultaneously.
5. Run deterministic Redis timeout/miss/failover tests in staging.
6. Watch false-opens, slow-call rates, and source budget rejects.
7. Verify read, write, invalidation, and authz paths separately.
8. Increase traffic once both availability and correctness hold.
9. Keep config/feature-flag rollbacks ready without dropping versioned keys/outbox events.
10. After rollback, check breaker states held in JVM if hot config reload does not recreate instances.

### Hot Reload Caution

Changing a ConfigMap/env variable does not automatically update every existing `CircuitBreaker` instance. Depending on how Boot/Resilience4j config beans are wired, you may need to rebuild the registry, refresh beans, or rolling-restart. **Never assume deployment uses the new threshold just because YAML changed.**

### Manual Overrides

Some libraries permit forcing OPEN/CLOSED. Use only under audited runbooks with TTL/expiration and explicit owners; forcing CLOSED while Redis is failing brings timeout storms back. Never use manual overrides instead of fixing exception classification or source budgets.

## 53. Practice Exercise: Calculating Source Load When Redis Is OPEN

A Spring Boot application across 60 pods has illustrative specs:

- Total 18,000 logical read requests/s.
- Caffeine L1 hit 75%.
- Redis L2 hit 90% on L1 misses when healthy.
- DB baseline 500 queries/s; total safe capacity 1,300 queries/s.
- Redis GET timeout 200 ms.
- Breaker COUNT_BASED, sliding window 100 calls, min-calls 40.
- Failure-rate threshold 50%; slow-call-rate threshold 60%.
- Slow-call-duration threshold 100 ms; OPEN wait 15 seconds.
- HALF_OPEN allows max 3 probes per pod.
- After Redis restarts, L2 data may be completely cold.
- Public catalog allows bounded stale per policy; checkout prices and permission states must not use stale for decisions.

### Questions

1. Normally, how many Redis GET/s occur?
2. How many DB reads/s come from L2 misses, assuming one source load per miss?
3. What is normal total DB QPS?
4. If a Redis outage sends all L1 misses falling back to DB, what is desired DB QPS?
5. How much fallback budget remains for the DB under these assumptions?
6. With a 200ms Redis timeout, roughly how many GET attempts can be waiting simultaneously before the breaker OPENs?
7. In a 100-call window with 55 timeouts, is the breaker eligible to OPEN?
8. If 100 calls all succeed yet 70 take 150ms, why can the breaker open?
9. Should 100 Redis GET nil responses count as 100 failures?
10. If 60 pods enter HALF_OPEN simultaneously with 3 permits each, at most how many probes are allowed?
11. Once 3 probes/pod succeed while Redis is cold, has the system truly recovered?
12. When Redis is OPEN, can 10s-stale catalog be returned? Can 10s-stale checkout price be used?
13. If Redis is OPEN and the authorization service is unavailable, should a previous cached ALLOW be used to read a private profile?
14. If Redis DEL fails after DB COMMIT, where must invalidation information be kept?
15. Why can placing `@CircuitBreaker` and `@Cacheable` on the same business method mismeasure failures?
16. How do you keep a 503 caused by a Redis outage from being cached long-term by a shared CDN as a business response?
17. If Redis is healthy yet many keys expire together, does the circuit breaker prevent a DB stampede?
18. Name six metric groups and five mandatory tests for this system.

## 54. Answers and Analysis

**1. Redis GET rate:**

\[
Q_{\mathrm{L2}}=18.000(1-0{,}75)=4.500/s
\]

**2. DB reads from cache misses:**

\[
Q_{\mathrm{DB,miss}}=4.500(1-0{,}90)=450/s
\]

Excludes concurrent duplicate loaders, refreshes, negative caching, prefetches, or version checks.

**3. Normal total DB QPS:**

\[
Q_{\mathrm{DB,total}}=500+450=950/s
\]

**4. Outage with unbounded fallback:**

\[
Q_{\mathrm{DB,desired}}=500+4.500=5.000/s
\]

Far exceeds 1,300/s.

**5. Fallback headroom:**

\[
Q_{\mathrm{fallback,budget}}\le1.300-500=800/s
\]

Out of 4,500 fallback attempts/s, at least roughly 3,700/s must be served safely another way or bounded-rejected, never silently sent to the DB. Do not treat stale permissions/checkout as a "rescue path."

**6. Approximate in-flight attempts via Little's Law:**

\[
N\approx4.500/s \times0{,}2s=900
\]

This is ideal in-flight requests/operations, not necessarily OS thread count with an async client.

**7. Failure rate:** 55/100=55%, exceeds the 50% threshold with ≥40 samples; the breaker can OPEN per configured semantics.

**8. Slow-call rate:** 70/100=70% of calls slower than 100ms; exceeds the 60% slow threshold, so it can OPEN even though every call succeeded.

**9. Redis nil:** no; Redis replied validly. This is a MISS, not an infrastructure failure.

**10. HALF_OPEN probe cap:** 60×3=180 potential permitted probes if pods enter HALF_OPEN together with sufficient traffic.

**11. Recovery:** not yet. Redis GET may succeed with nil, yet DB still bears cold-cache refills. Check actual hit rates, source budgets, DB pools, and API SLOs.

**12. Stale:** catalog may be returned if within absolute staleness bounds and visibility policies; checkout prices at decision time must verify the source or fail fast.

**13. Authorization:** no. When current permissions cannot be verified, never serve private fields from stale ALLOW.

**14. Invalidation:** use an outbox/durable retries, revision floors/conditional publication, track event backlogs, and never mark complete when an OPEN breaker blocks DEL.

**15. Spring advice:** `@Cacheable` lookups may run before the business method; advisor order and `CacheErrorHandler` may swallow errors or feed DB exceptions into the Redis breaker. Use an explicit guarded Redis port and integration-test AOP order if using annotations.

**16. HTTP error:** verify `Cache-Control: no-store` or proper error caching policies for 503, and configure CDNs not to cache transient errors like NOT_FOUND/public content. Avoid serving bad data just to keep 200.

**17. Stampede:** no. Valid MISSes do not trip the Redis breaker; single-flight, source rate/bulkheads, and TTL jitter/admission are required.

**18. Example metrics:** breaker state/rejected/transitions; Redis timeouts/p99; L1/L2 conditional hits; DB source QPS/denied permits; API latency/errors; stale-served/revision mismatches. **Tests:** transport timeouts open breaker; 100% cache MISSes do not open; HALF_OPEN probes/recovery; bounded fallback keeps DB within budget; authz fail-closed + invalidation race. Add cold-cache refill/Redis failover suites per topology.

## 55. Common Anti-Patterns

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| Treating cache MISS as breaker failure | Cold caches falsely trip OPEN | Separate MISS from transport ERROR |
| Wrapping whole business method in `redisRead` breaker | DB/validation exceptions open Redis breaker | Wrap Redis GET adapter |
| `CacheErrorHandler` swallows all exceptions | Breaker loses signal, DB avalanche | Typed errors + bounded source fallback |
| Redis timeout larger than API deadline | p99 and in-flight spike sharply | Per-stage deadlines/timeouts |
| Retrying Redis 5 times with no budget | Amplifies network/load | Few bounded retries/backoff |
| Redis OPEN → every request goes to DB | DB collapses | Global source budget/load shedding |
| Breaker OPEN → HTTP 404 | Wrong business logic/negative caching | Return appropriate degraded error |
| Redis nil → failure | False breaker trips | MISS is a successful Redis operation |
| Stale Redis HIT → return because breaker CLOSED | Wrong source revision | Read-time version guard |
| Stale ALLOW used when Redis OPEN | Revoked permissions ignored | Authoritative authz/fail closed |
| Read breaker blocks invalidation too | Stale rev stays until breaker CLOSEs | Separate write/invalidation reliability |
| Ignoring failed Redis DEL after commit | Lost invalidation events | Durable outbox + retries |
| Blind SET right as Redis recovers | Old loader puts lower revision | Conditional writes/fencing |
| Breaker CLOSE = warm cache | DB cold-miss storm | Prewarm/ramp/source budget |
| HALF_OPEN admits all traffic | Redis overloads again | Limited probes |
| One breaker per cache key | Memory/cardinality explodes | Scope by failure domain |
| Valid Redis Cluster MOVED/ASK counted as errors | False open during resharding | Cluster-aware client |
| Storing Redis breaker state in Redis | Unusable when Redis fails | Local breaker, independent source budget |
| Restarting all JVMs on Redis PING fail | Warm L1 lost, DB overload | Separate liveness/readiness |
| Treating `@Cacheable(sync=true)` as global lock | Multiple pods still hit DB | Per-key coordination + global budget |
| Swallowing serializer errors and returning 404 | Data corruption masked | Alerts/migration/bounded repair |
| Skipping cold-refill recovery tests | Redis healthy yet DB crashes | Chaos/load tests with empty Redis |
| Not measuring API/DB when breaker OPEN | Only know Redis is spared | Multi-tier SLO metrics |
| Stale fallback with no absolute deadline | Staleness stretches infinitely | Hard staleness bounds |
| Arbitrary force CLOSED | Timeout storm returns | Audited manual override/runbook |
| Copying example thresholds to production | False trips/slow trips | Baseline measurement and tuning |
| Testing only happy Redis GETs | Misses races/outages | Fault injection and HALF_OPEN suites |

## 56. Acceptance Checklist for Circuit Breaker Configuration

### Dependency and State Classification

- [ ] Exact Redis READ/WRITE/invalidation boundaries exist.
- [ ] HIT, MISS, EXPIRED, NEGATIVE_HIT are never counted as infrastructure errors.
- [ ] Redis TIMEOUT/CONNECTION/POOL failures are explicitly recorded.
- [ ] Business/authorization/DB exceptions do not accidentally open the Redis breaker.
- [ ] Payload/schema mismatches are handled separately, never blindly network-retried.
- [ ] Breaker scope matches node/shard groups and operations.
- [ ] No per-key breakers with unbounded cardinality.
- [ ] CLOSED/OPEN/HALF_OPEN and per-state policies are clearly defined.

### Timeouts, Thresholds, and Probes

- [ ] Sliding window and minimum calls are chosen from real traffic.
- [ ] Failure/slow-call thresholds passed load/fault tests.
- [ ] Redis connect/GET/acquire timeouts fit inside HTTP deadlines.
- [ ] OPEN fast-rejects without still retrying Redis via another path.
- [ ] HALF_OPEN bounds probes, measuring latency and outcomes accurately.
- [ ] Plan exists to prevent multi-pod probe storms.
- [ ] CLOSED breaker is never equated with fresh source data.
- [ ] OPEN wait is not raised infinitely, delaying recovery.

### Fallbacks and Correctness

- [ ] Redis ERRORs are never turned into MISS/NOT_FOUND.
- [ ] DB fallback has global concurrency/QPS budgets and load shedding.
- [ ] Retries have clear deadlines, max attempts, and backoff+jitter.
- [ ] Stale or unauthorized L1 values are never served as valid fallbacks.
- [ ] Stale-when-error is enabled only for data classes permitted by contract.
- [ ] Hard stale deadlines exist, never reset infinitely on each read.
- [ ] Permissions/checkout and critical data fail closed/use authoritative source.
- [ ] Source revision/generation fencing blocks old loaders from publishing.
- [ ] Post-commit invalidations have retries/outboxes and reconciliation.
- [ ] Cache-aside and write-through have distinct error policies.
- [ ] Negative caching never records Redis errors as 404.
- [ ] Cold Redis refills have warm-up and source budgets.
- [ ] Multi-key miss stampedes have dedicated single-flight and bulkheads.

### Spring Boot and Operations

- [ ] The breaker is actually invoked inside the Redis port, not just declared in YAML.
- [ ] `CacheErrorHandler` does not silently drop errors and trigger unbounded fallbacks.
- [ ] Spring cache/proxy/AOP ordering has been integration-tested.
- [ ] Effective Resilience4j configuration is verified in a real environment.
- [ ] Redis failovers/Cluster redirects are classified properly.
- [ ] Metrics exist for breaker state, transitions, and blocked calls.
- [ ] Metrics exist for Redis p95/p99/timeouts, pool waits, and actual HIT/MISS.
- [ ] Metrics exist for DB QPS, source budget denials, and API p95/p99.
- [ ] Metrics exist for stale-served/revisions rejected and authz outcomes.
- [ ] Health/liveness avoids restart storms when cache is optional.
- [ ] Raw keys, auth tokens, or user PII are never logged or placed in labels.
- [ ] Tested OPEN/HALF_OPEN, cold Redis restarts, and out-of-order events.
- [ ] Canary/rollback and approved runbooks/manual overrides exist.
- [ ] STEP 4 only stores Knowledge article content, without altering production project config.

## 57. Conclusion

**A circuit breaker does not make Redis healthy again; it stops the system from continuing to pay the cost of failing Redis calls.** CLOSED permits and measures outcomes, OPEN fast-rejects, and HALF_OPEN allows a few probes to test recovery. A valid cache MISS is not a Redis failure; timeouts/connection failures are the availability signals to weigh, while stale data, schema mismatches, and access permissions follow their own policies.

In DATA_CACHING, proper fault tolerance combines **timeouts/deadlines**, **exception classification**, **circuit breakers at the exact Redis port**, **bounded retries**, **single-flight**, **bulkheads/rate limits protecting the source**, **bounded stale fallbacks**, **after-commit outboxes and revision fencing**, and **testing Redis recovery while cache remains cold**. Measure effectiveness not merely by how often the breaker opens, but by API latency, DB QPS, correctness, access security, and system-wide recovery speed.
