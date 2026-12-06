# Concurrency Limiting and Circuit Breakers When Stores Fail

A database that serves hundreds of queries smoothly under normal conditions can stop responding during network flaps, node failovers, or traffic spikes. If every Java request keeps opening operations, waiting on connections, and retrying, the system **amplifies traffic into an overloaded dependency**: queues lengthen, wait times climb, threads stall, and eventually the API stops serving even unrelated healthy features.

Within the **Error Handling** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, this lesson covers two complementary safeguards:

- **Concurrency limiting / bulkheads:** allow at most a bounded number of concurrent or queued calls per resource pool, rejecting excess work early rather than letting backlog grow unbounded.
- **Circuit breakers:** monitor failure/slowness rates for an operation group and temporarily **stop dispatching** calls to a likely unhealthy dependency; after a cooldown, allow a few probe calls to check recovery.

Examples span Java with MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph). The objective is designing reads and writes with explicit resource and time budgets, accurate fault classification, transaction/consistency safety, and controlled recovery. Numeric thresholds in examples are illustrative; always measure and tune against real workloads.

## 1. Why One Slow Store Can Take Down the Entire Application

Suppose `GET /users/u42/progress` normally reads MongoDB in 150 ms. During a replica-set failover, calls wait nearly 2 seconds before timing out. Even if inbound request rate stays flat, **in-flight calls surge dramatically**.

By Little's approximation in a roughly steady state:

\[
L \approx \lambda W
\]

where `L` is average concurrent work in the system, `λ` is arrival rate, and `W` is average processing/wait time. At 200 requests/second:

| Condition | Average Latency | Approximate Concurrent Waiting/Active Calls |
| --- | ---: | ---: |
| Healthy | 0.15 s | 30 |
| Store slowed down | 2 s | 400 |
| Store slow + clients retry 3 times | Load depends on retry policy | Potentially much higher, not a simple fixed multiple |

400 is an **illustrative estimate**, not a MongoDB benchmark or universal safe limit. It demonstrates how a thread/connection pool sized for normal latency saturates rapidly as latency rises.

```mermaid
flowchart TD
    A[Slow datastore or lost node] --> B[Java calls wait longer]
    B --> C[In-flight requests/commands grow]
    C --> D[Pools, threads, or queues saturate]
    D --> E[Timeouts and retries spike]
    E --> F[Extra load hits datastore]
    F --> A
    D --> G[Unrelated APIs degrade too]
```

Without breaking this feedback loop, a disconnected Redis cache can tie up every servlet thread; a slow Neo4j recommendation query can starve progress-tracking APIs; or competing Cassandra LWTs on a hot partition can trigger cascading timeouts and retries.

**Two separate questions:** "How many calls may enter at once?" is answered by concurrency limiting. "Should we keep sending calls to a store that is currently failing?" is answered by a circuit breaker.

## 2. Comparing Bulkheads, Circuit Breakers, Timeouts, Retries, and Rate Limits

| Mechanism | Primary Decision | When Useful | What It Cannot Do Alone |
| --- | --- | --- | --- |
| **Concurrency limiter / bulkhead** | Is a slot available for this call? | Pool exhaustion, slow dependencies, isolating feature pools | Does not judge store health; keeps calling if slots remain free |
| **Circuit breaker** | Over a sliding window, should calls to this store proceed? | Persistent timeouts, failures, or excessive slow calls | Does not cap concurrency; won't block spikes when store answers fast |
| **Timeout / deadline** | How long may one attempt or request occupy resources? | Prevents threads/queues from hanging indefinitely | Cannot guarantee server-side work stops |
| **Bounded retry** | Should a transient error be retried? | Brief glitches on retry-safe operations | Worsens overload if aggressive or used on non-idempotent ops |
| **Rate limit** | How many requests are admitted per time window? | Absorbs bursts/abuse, enforces tenant quotas | Cannot cap in-flight concurrency if latency balloons |
| **Connection pool limit** | How many physical connections/channels exist per driver? | Caps open DB connections | Does not necessarily bound multiplexed commands or app queues |
| **Load shedding** | Should non-essential work reject early under pressure? | Protects critical path latency | Cannot synthesize fallbacks or solve consistency |

**A 100 req/s rate limit does not mean at most 100 active operations.** If each operation takes 5 seconds, concurrent waiting calls far exceed 100. Conversely, a 20-slot bulkhead does not restrict throughput when calls finish in 1 millisecond.

Nor does a bulkhead equal "opening 20 TCP connections." Redis Lettuce multiplexes many commands onto one connection; Cassandra Driver keeps multiple in-flight frames per node connection; MongoDB Sync Driver combines connection pools with server-selection waits; Neo4j Driver pools connections while `Session` scopes lifecycle separately.

## 3. Concurrency Limiting: Reject Early Rather Than Piling Up

### 3.1. Semaphore Bulkhead

A semaphore with `N` permits allows at most `N` concurrent executions. When permits run out, the application can:

1. **Reject immediately:** suited for synchronous low-latency APIs facing a congested store.
2. **Wait briefly up to a tight cap:** helps absorb micro-jitter within a clear deadline.
3. **Enqueue in a bounded queue:** fits background jobs with backpressure, expiry, cancellation policies, and durable persistence.

Never wait unboundedly inside a request. Time spent waiting for a permit eats into the **overall deadline**; acquiring a slot with only a few milliseconds left leaves no time for meaningful DB work.

Plain Java example—easy to test with zero framework dependencies:

```java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

public final class ConcurrentCallLimiter {
    private final Semaphore permits;

    public ConcurrentCallLimiter(int maxConcurrentCalls) {
        if (maxConcurrentCalls <= 0) {
            throw new IllegalArgumentException("maxConcurrentCalls must be > 0");
        }
        this.permits = new Semaphore(maxConcurrentCalls);
    }

    public <T> T execute(Supplier<T> operation) {
        if (!permits.tryAcquire()) {
            throw new TooManyConcurrentCallsException(
                "Dependency concurrency budget exhausted");
        }
        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    public static final class TooManyConcurrentCallsException
            extends RuntimeException {
        public TooManyConcurrentCallsException(String message) {
            super(message);
        }
    }
}
```

Usage:

```java
ConcurrentCallLimiter mongoProgressLimiter =
    new ConcurrentCallLimiter(32); // illustrative number

ProgressView view = mongoProgressLimiter.execute(
    () -> progressRepository.readProgress("u42", "lesson17")
);
```

`finally` guarantees permit release even when the operation throws. Because `tryAcquire()` does not wait, excess requests fail fast once 32 concurrent calls run **inside one Java instance**. Across 10 identically configured instances, aggregate concurrency can reach ~320—**not 32 cluster-wide**. Size budgets based on max autoscale instance count plus headroom for failovers.

**Never instantiate a new limiter per request:** calling `new ConcurrentCallLimiter(32)` per call grants each request 32 private permits and enforces nothing. Share limiters at the dependency/operation-group scope across the app lifecycle.

### 3.2. Choosing Appropriate Bulkhead Scopes

Never lump every NoSQL dependency under one global semaphore:

| Resource Pool | Example | Why Isolate? |
| --- | --- | --- |
| MongoDB – critical progress reads | `progress.read` | Prevents recommendations or heavy scans from starving core reads |
| MongoDB – reporting exports | `reports.export` | Heavy reads/long streams stay in their own budget |
| Redis – cache lookups | `cache.profile` | Lagging cache never blocks threads and drags down the source store |
| Cassandra – activity appends | `activity.append` | Batch writes cannot crowd out partition-key reads |
| Neo4j – recommendation queries | `recommendation.graph` | High fan-out traversals stay independently capped |

You can combine a **per-dependency total cap** with **per-operation-group caps** so no single workload drains the physical pool. Splitting into overly tiny bulkheads wastes idle capacity and complicates tuning; start along boundaries with distinct workloads, SLOs, and failure blast radii.

One client command hitting multiple shards or replicas creates work across multiple server nodes; one app permit **does not automatically map** to one slot per DB node. Especially for scatter-gather MongoDB scans or Cassandra fan-out queries, bound query size, graph depth, page size, and deadlines alongside concurrency.

### 3.3. Queues Must Bound Both Capacity and Wait Time

For background work, `Semaphore` only limits active executions; an upstream queue can still grow without bound. A safe queue requires:

- Maximum capacity and full-queue behavior (reject or signal producer backpressure).
- Maximum queue wait time, cancelling expired items.
- Priority lanes or separate queues for critical workflows.
- Durable persistence/checkpoints for work that cannot be lost—**never treat an in-memory queue as durable event storage**.
- Telemetry for `queued`, `running`, `rejected`, and `queueAge`.

If a request sits queued for 4 seconds before starting a 3-second query, a 5-second total deadline is already blown. Include **queueing and connection-pool acquisition** inside the total request budget.

## 4. Circuit Breakers: Pausing Traffic, Not Shutting Down the Database

A circuit breaker is a **client-side decision gate**, not a power switch for MongoDB/Redis/Cassandra/Neo4j. It tracks call outcomes and moves between three primary states:

| State | Incoming Calls | Behavior |
| --- | --- | --- |
| **CLOSED** | Admitted per other guards | Records failures, timeouts, and slow calls over a window |
| **OPEN** | Rejected immediately without touching the protected path | Gives dependency breathing room and preserves threads/pools |
| **HALF_OPEN** | Only a small number of trial calls admitted | Probes health; closes if healthy enough, re-opens if still failing |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Enough samples and failure/slow threshold crossed
    OPEN --> HALF_OPEN: Wait duration elapsed or probe allowed
    HALF_OPEN --> CLOSED: Probes meet health criteria
    HALF_OPEN --> OPEN: Probe fails or is too slow
```

Beyond these three, some libraries expose `DISABLED`, `FORCED_OPEN`, or `METRICS_ONLY` operational overrides. **Operational overrides never substitute for testing real transition behavior.**

### 4.1. One Error Must Not Immediately Trip the Breaker

Illustrative configuration:

```text
Sliding window:              last 40 calls
Minimum number of calls:     20
Failure-rate threshold:      50%
Slow-call threshold:         70%
Slow-call duration:          500 ms
Open wait:                   10 seconds
Half-open permitted calls:   3
```

Before gathering at least 20 samples, do not trip on a couple of random errors (unless other specialized rules dictate). Once minimum samples exist, the breaker opens if failure rate or slow-call rate crosses thresholds per library rules. While `OPEN`, normal calls fail fast before reaching the driver.

**These numbers are not universal defaults across stores.** A dependency receiving 20 req/min needs a different window than one serving 2,000 req/s. A legitimate multi-hop graph traversal has higher baseline latency than a Redis cache GET, so never apply one `slowCallDurationThreshold` everywhere.

### 4.2. Scope Breakers by Dependency and Operation—and Filter Error Types

Separate "the dependency is unhealthy" from "business logic rejected a valid request":

| Outcome | Count as Store Failure in Circuit Breaker? | Reason |
| --- | --- | --- |
| TCP reset, connection refused, no suitable topology node | **Yes, per infrastructure error taxonomy** | Store or network path may be temporarily unavailable |
| Timeout from slow backend execution | **Usually yes**, weighing deadline and cause | Latency degradation requires shedding load |
| MongoDB duplicate key | **Not automatically** | Often a valid creation conflict |
| Cassandra LWT `[applied]=false` | **No** | Unmet business condition, not store outage |
| Redis `SET NX` declined because key exists | **No** | Known conditional outcome |
| Neo4j finds no node or returns 0 rows | **No** | Normal data result, not an outage |
| `BulkheadFullException` – limiter out of permits | **Separate metric**; do not blindly count as store failure | May reflect local overload rather than dead datastore |
| Wrong URI/credentials/TLS or invalid schema query | **Config/code bug to fix**, not infinite retries | Opening breaker sheds load without curing the bug; alert immediately |

If a breaker **counts every exception**, a burst of duplicate-email signups can trip MongoDB's breaker while the database is completely healthy, or LWT contention can block all Cassandra writes. Moreover, an **open** circuit does not prove the database itself is down: the culprit could be networking, client pools, auth, or an unindexed query.

### 4.3. Half-Open Is Not Readiness and Does Not Probe in the Background

An `OPEN` breaker transitions to `HALF_OPEN` when its wait timer expires, yet **not every library probes automatically on a background schedule**. Many rely on incoming requests as probes; with zero traffic, they stay `HALF_OPEN` or never detect recovery. Across multiple instances, independent timers can align and send a burst of probes together.

Bound probe counts, add jitter where appropriate, and avoid using non-idempotent writes as "health probes." Critical write paths may separate a **lightweight health probe** from **live traffic**, while ensuring readiness and circuit breakers stay honest: a passing ping never guarantees complex writes with high consistency/transactions will succeed.

**Breakers do not replace driver reconnection.** MongoDB Java Driver, Lettuce, Cassandra Driver, and Neo4j Driver maintain their own topology discovery and pool recovery. While a breaker is open, keep the shared client intact so the driver keeps tracking topology—never destroy and recreate the whole client on every `OPEN`/`HALF_OPEN` transition.

## 5. Combining Bulkheads and Circuit Breakers in Java

Java projects often use **Resilience4j** for `Bulkhead` and `CircuitBreaker` at the adapter layer. The snippet below demonstrates Resilience4j's general API wrapping an application-defined repository; include the library dependency matching your version.

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.time.Duration;
import java.util.function.Supplier;

BulkheadConfig bulkheadConfig = BulkheadConfig.custom()
    .maxConcurrentCalls(32)
    .maxWaitDuration(Duration.ZERO) // reject immediately when full
    .build();

CircuitBreakerConfig circuitConfig = CircuitBreakerConfig.custom()
    .slidingWindowSize(40)
    .minimumNumberOfCalls(20)
    .failureRateThreshold(50.0f)
    .slowCallRateThreshold(70.0f)
    .slowCallDurationThreshold(Duration.ofMillis(500))
    .waitDurationInOpenState(Duration.ofSeconds(10))
    .permittedNumberOfCallsInHalfOpenState(3)
    // Bulkhead rejection is a local overload signal,
    // not a failed call at the datastore.
    .ignoreException(e -> e instanceof BulkheadFullException)
    .build();

Bulkhead bulkhead = Bulkhead.of("mongo-progress-read", bulkheadConfig);
CircuitBreaker breaker =
    CircuitBreaker.of("mongo-progress-read", circuitConfig);

// progressRepository.read(userId, lessonId) is application-defined.
// CircuitBreaker wraps outside: when OPEN, it consumes zero bulkhead permits.
Supplier<ProgressView> protectedRead = CircuitBreaker.decorateSupplier(
    breaker,
    Bulkhead.decorateSupplier(
        bulkhead,
        () -> progressRepository.read("u42", "lesson17")
    )
);

try {
    ProgressView progress = protectedRead.get();
} catch (CallNotPermittedException e) {
    // Circuit is OPEN or HALF_OPEN probe slots are exhausted.
    // Return contract-appropriate transient error/fallback without calling MongoDB.
} catch (BulkheadFullException e) {
    // Local in-flight cap reached; fail fast.
}
```

**This is a configuration sample, not a complete controller.** Create `Bulkhead` and `CircuitBreaker` once per shared scope—never per request. Define `ProgressView`/`progressRepository` and translate exceptions per your app contract. When using Spring Boot starters/annotations, verify interceptor ordering with tests rather than trusting intuition.

In real configurations, **classify recorded failures explicitly**: timeouts, network errors, and driver unavailability count toward breaker failure; duplicate keys, not-found, and CAS non-applied are business outcomes; local bulkhead rejections emit their own metrics. Use `recordException`/`ignoreException` predicates and test them. Never assume every driver exception is retryable or signals dependency health.

### 5.1. Why Decorator Order Changes Behavior

Above, the circuit breaker sits outside the bulkhead:

```text
Request
  -> CircuitBreaker: OPEN? => reject early
      -> Bulkhead: permit free? => execute
          -> Repository / Java driver
```

The advantage is an `OPEN` circuit consumes zero bulkhead permits. Putting the bulkhead outside the breaker causes calls against an open circuit to grab permits briefly before failing. When nesting retries and time limiters as well, ordering matters even more: retries can either acquire permits per attempt or hold one permit across attempts. Decide whether **limits apply per attempt or per logical request**.

A typical read pipeline order might be:

```text
HTTP deadline + global admission control
    -> retry policy with bounded attempts / time / concurrency
        -> circuit breaker + bulkhead per attempt
            -> driver operation with timeout and pool limits
```

This is **one option to analyze**, not a mandatory order for every library. Whether the breaker sees individual attempt failures or only the final logical failure changes observed failure rates. Align metrics, prevent retry storms, and keep retries inside the overall deadline.

## 6. Aligning Timeouts and Retry Budgets

A 32-permit bulkhead does little good if every call holds its permit for 30 seconds on an overly long driver timeout. Conversely, a 100 ms timeout creates false errors if normal workloads take 150 ms.

Separate three timing intervals:

| Timing Interval | Meaning | Failure Example |
| --- | --- | --- |
| **Queue / acquire wait** | Waiting for admission, semaphore, or connection pool | App slot acquired, yet driver pool is empty so request still stalls |
| **Driver attempt timeout** | Server selection, connect/handshake, and single operation run | Server-selection or read timeout exceeds API budget |
| **Overall deadline** | End-to-end budget covering waits, retries, work, and response prep | Three 700 ms attempts cannot fit inside a 1,000 ms HTTP deadline |

Illustrative budget for a 1-second API deadline:

```text
HTTP overall budget:                1,000 ms
  validation + mapping:               100 ms
  datastore total attempt budget:     750 ms
  response reserve:                   150 ms

Attempt #1 deadline:                <= 400 ms
Backoff before attempt #2:           50..150 ms (jitter)
Attempt #2:                          only if sufficient time remains
Max attempts:                        2
```

When a call holding a permit times out in Java, **the server may not have aborted the command**. A MongoDB update may have committed despite a lost reply; Redis `INCR` may have incremented; Cassandra `IF NOT EXISTS` may have applied; Neo4j may have committed before the network error. Two separate problems arise:

1. **Load protection:** should another call be allowed?
2. **Correctness:** if the earlier command may have run, is resending safe?

For **pure reads** without side effects, bounded retries are generally acceptable. For **non-idempotent writes** or uncertain transactions, rely on operation IDs, version conditions, reconciliation reads, or appropriate primitives—never retry just because the breaker is `CLOSED`.

### 6.1. Backoff and Jitter

If 20 Java instances all retry after an exact 500 ms pause, they produce **synchronized load spikes** on a recovering store. Exponential backoff with jitter disperses probes. Pair it with instance/tenant **retry budgets** so requests don't all multiply attempts:

```text
attempt 1: execute immediately if permit and circuit allow
attempt 2: only on transient error, retry-safe op, remaining deadline
attempt 3: only if policy allows and retry budget remains
stop: conflict / permission error / deadline expired / circuit OPEN
```

Never stack **independent retry loops** across driver + repository + service + gateway without tracking aggregate dispatches. Three retries across every layer multiplies total attempts.

## 7. What Limiters and Breakers Must Protect in Each Datastore

### 7.1. MongoDB: Pools, Server Selection, and Failovers

**MongoDB Java Sync Driver** manages a long-lived `MongoClient`, connection pools, and topology state. Calls may wait for primary selection or pool connections during replica-set failovers. If every servlet thread blocks waiting, the application stops accepting new requests.

Isolate by workload group:

- **Critical progress reads:** dedicated bulkhead and tuned driver timeouts; feed server-selection/socket timeouts into circuit-breaker failures.
- **Long reports/aggregations:** tighter concurrency cap, `maxTimeMS`/data limits where applicable; never starve primary API pools.
- **Conditional writes:** cap concurrency while classifying `duplicate key` and `matchedCount=0` as business outcomes; reconcile post-write timeouts rather than blindly retrying.

Java Sync Driver read example using a singleton `mongoClient`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import java.util.concurrent.TimeUnit;

MongoCollection<Document> progress = mongoClient
    .getDatabase("learning")
    .getCollection("progress");

Document view = progress.find(
        Filters.eq("_id", "u42:lesson17"))
    .maxTime(400, TimeUnit.MILLISECONDS)
    .first();
```

`maxTime`/`maxTimeMS` bounds server-side execution for supported operations; **it does not replace** client-side deadlines or server-selection/pool-acquisition timeouts. Verify exact option names and applicability for your driver version.

A MongoDB breaker should never trip on bad query filters or optimistic version conflicts; configure exception predicates carefully. When `HALF_OPEN`, avoid probing with non-idempotent writes.

### 7.2. Redis: Preventing Command Queues During Disconnects

With **Lettuce**, a single connection multiplexes many async/pipelined commands. Low TCP connection count therefore does not imply low `in-flight` command load. When Redis drops, depending on client settings, commands may accumulate in an internal queue to replay upon reconnection.

Practical safeguards:

- Bound **in-flight commands** and **queues** in application logic; configure Lettuce `autoReconnect`, disconnected behavior, and request-queue options appropriately for your version.
- For cache `GET`, when the circuit is `OPEN` or the bulkhead is full, bypass cache to read MongoDB **only if the primary store has its own limiter** and spare capacity—otherwise fallback causes a "cache stampede."
- Never mark the entire API `NOT_READY` on a Redis glitch if the cache is optional and a valid degraded path exists.
- For `INCR`, `LPUSH`, scripts, or write transactions, timeouts never prove the command stayed unexecuted. Use idempotency keys or event IDs/versions.

Java Lettuce cache lookup:

```java
import io.lettuce.core.api.sync.RedisCommands;

RedisCommands<String, String> redis = redisConnection.sync();
String cached = redis.get("profile:u42");
if (cached == null) {
    // Cache miss: call source of truth only through its dedicated bulkhead.
}
```

When Redis is the authoritative store for sessions or locks, **bypassing cache** is not a valid fallback; preserve correctness or return a temporary error. Never skip timeouts and load caps just because Redis is fast when healthy.

### 7.3. Cassandra: Consistency, Requests per Connection, and Hot Partitions

**Apache Cassandra Java Driver 4.x** keeps a long-lived `CqlSession`, routes by partition key/topology, and limits in-flight frames per node connection. A query missing a partition key or a heavily contended LWT drives high latency; adding connections or concurrent permits rarely helps.

At minimum, apply:

- Separate budgets for **partition-key lookups** vs. costly **batches, scans, or LWTs**.
- Deadlines and business-mandated consistency levels; a `LOCAL_QUORUM` timeout must not silently fall back to `LOCAL_ONE` when correctness requires quorum.
- Breaker scoping broad enough to cover failing nodes/paths yet mindful not to block healthy partitions unnecessarily on a single hot key—while avoiding creating millions of per-user breakers.
- Classify `Unavailable`, read timeouts, and write timeouts as availability faults; LWT `[applied] = false` is a **conditional outcome**, not an outage.

Java Driver 4.x read with explicit timeout and consistency:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement find = cqlSession.prepare("""
    SELECT state FROM progress_by_user
    WHERE tenant_id = ? AND user_id = ? AND lesson_id = ?
    """);

Row row = cqlSession.execute(
    find.bind("t1", "u42", "lesson17")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(400))
).one();
```

`setTimeout` bounds one driver request per API support; manage the overall HTTP deadline independently. Timeouts may indicate lost quorum or a slow replica; infinite retries worsen load. Reconcile indeterminate LWT writes before retrying state-mutating operations.

### 7.4. Neo4j: Heavy Traversals, Sessions, and Transaction Retries

**Neo4j Java Driver** uses a long-lived `Driver` and short-lived `Session` per task. Graph queries can expand across huge relationship fan-outs; a supernode makes traversal expensive even when the starting node hits an index.

Isolate concurrency across workloads:

- **Graph reads/recommendations:** cap fan-out, hop depth, `LIMIT`, query timeout, and apply a tight bulkhead for costly traversals.
- **Critical write transactions:** separate pool/limiter from recommendations to minimize lock/transaction contention.
- **Managed transaction retries:** the driver re-runs callbacks on transient errors; keep external HTTP calls, emails, and event publishing out of callbacks.

Bounded graph read example (do not rely on `LIMIT` alone to cure unconstrained traversals):

```java
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

try (Session session = neo4jDriver.session()) {
    List<String> following = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
            RETURN v.id AS id
            LIMIT $limit
            """, Map.of("userId", "u42", "limit", 20))
        .list(record -> record.get("id").asString())
    );
}
```

If the recommendation breaker opens, return a documented **"recommendations temporarily unavailable"** degraded payload—never use a degraded/fallback graph response to decide authorization or financial invariants.

## 8. Designing Fallbacks Without Trading Away Correctness

Fallbacks do not always mean "serve stale cache." Ask which data can safely be stale or omitted, and which cannot:

| Scenario | Acceptable Fallback | Fallback to Avoid |
| --- | --- | --- |
| Redis profile cache unavailable | Query primary store behind its bulkhead/deadline; or serve valid alternate cache if freshness permits | Unbounded flood of same-key queries straight into MongoDB |
| Neo4j recommendation circuit OPEN | Return empty/precomputed list tagged degraded | Interpreting "no recommendations" as "user does not exist" |
| Cassandra activity feed lagging | Indicate feed delay, paginate from known checkpoint | Claiming critical events persisted when unconfirmed |
| MongoDB progress write failing | Return temporary error with operation ID for reconciliation | Returning `200 OK` when commit state is unknown |
| Authorization source unavailable | Deny or fail safely per security policy | Granting access from stale cached roles that may be revoked |

A naive fallback can shift load onto a **weaker dependency**. If Redis fails and every request hits MongoDB without a MongoDB limiter, a "helpful" fallback takes down the source of truth too. Pair fallbacks with key-level request coalescing/single-flight, concurrency caps, and backpressure.

A circuit breaker **protects dependencies**; it is never an excuse to mask faults with fake success responses. When a critical store cannot serve without breaking invariants, returning an explicit error beats corrupting state.

## 9. Rejections Should Reflect the True Root Cause

Libraries throw exceptions when bulkheads saturate or circuits open. The API layer must translate them into clear, appropriately retryable outcomes without leaking driver exceptions, URIs, credentials, or cluster topology.

| Cause | Application Outcome | Suggested HTTP |
| --- | --- | --- |
| Client/tenant quota exceeded | `RATE_LIMITED` | `429 Too Many Requests`; optionally `Retry-After` per quota policy |
| Instance bulkhead out of permits | `LOCAL_OVERLOADED` | Usually `503 Service Unavailable`; never fake auth or not-found errors |
| Circuit OPEN due to unhealthy store | `DEPENDENCY_UNAVAILABLE` | `503 Service Unavailable` or degraded response for optional features |
| Deadline expired before read completed | `TIMED_OUT` | Depends on API/gateway; typically timeout or 503, never 404 |
| Conditional write returned non-applied | `CONFLICT` / `NOT_APPLIED` | `409 Conflict` or corresponding domain code |
| Post-write timeout with unknown result | `UNKNOWN_OUTCOME` | Provide lookup via operation ID; never tell client to create a brand-new request |

Exact HTTP codes depend on which layer owns the timeout and documented contracts; a gateway waiting on upstream may emit `504`, while an internal service need not emit `504` for every DB exception. Include `Retry-After` only with grounded estimates, and never promise the circuit will definitely close at a fixed timestamp.

Return `requestId`, `operationId`, and stable error codes; never encourage infinite client retries on `503`. For non-idempotent writes, instruct clients to reuse the **same operation ID** and poll status before submitting fresh writes.

## 10. Observability, Alerting, and Threshold Tuning

Watching aggregate `5xx` alone is blind. Emit metrics tagged by **dependency**, **operation**, and **instance**, avoiding high-cardinality labels like `userId` or `requestId`.

| Metric Group | Questions Answered |
| --- | --- |
| `bulkhead.availablePermits`, `inFlight`, `rejected` | Are slots exhausted? Which operations reject early? |
| `queueDepth`, `queueAge`, `poolAcquireWait` | Are queues growing? Are threads stalled waiting for connections? |
| `circuitBreaker.state` and transitions | When and how long is the circuit OPEN/HALF_OPEN? |
| `failureRate`, `slowCallRate`, window samples | Did the breaker open from sufficient data or misclassified errors? |
| `dependencyLatency p50/p95/p99` | How severe is datastore latency and when did it start? |
| `retryAttempts`, `retryBudgetExhausted` | Is retry traffic amplifying load? |
| `timeoutRate`, `unknownWriteOutcomes` | How many writes require post-timeout reconciliation? |
| `driverPoolInUse`, `poolWait`, reconnect/topology | Is the bottleneck driver pools or networking? |
| `fallbackCount` and fallback latency | Is degraded fallback overloading the primary store? |

Operational dashboards should clearly separate **circuit open from dependency errors** from **bulkhead reject from local caps**. Seeing only "requests failing" misleads operators into raising connection pools or tweaking thresholds during a hot-partition incident.

### 10.1. Estimating Initial Concurrency Limits

Never guess a limit blindly. Measure:

1. Operation latency `p50/p95/p99` and variance by query shape.
2. Sustainable datastore throughput before latency degrades sharply.
3. Max Java instances under autoscaling and how many workloads share the same pool.
4. API deadlines/SLOs and acceptable rejection rate under overload.
5. Fallback capacity plus background load (batches, compaction, repair, failover).

`inFlight ≈ throughput × latency` is only a **starting estimate**. Pick limits below the knee where latency degrades, leaving headroom for failovers. Validate under load tests: ramp load until bulkheads reject, verify accepted-request p99 stays within SLO, and confirm recovery once load subsides.

### 10.2. Never Let a Circuit Breaker Hide Persistent Bugs

A breaker stuck `OPEN` for minutes signals an incident to investigate—not a success because error connections dropped. Monitor blocked calls, half-open probe outcomes, and recovery speed. If a heavy query triggers full collection scans, fix the **access pattern and index** rather than hiding it behind a breaker.

## 11. Scenario-Based Fault and Contention Testing

Mocks throwing exceptions test only `catch` blocks—never backlogs, pool exhaustion, failovers, or unknown write outcomes. Pair **unit tests** of policies with **integration tests** against real stores/topologies and controlled fault injection.

| Scenario | Expectation |
| --- | --- |
| 40 concurrent requests enter an 8-slot bulkhead with slow ops | At most 8 run simultaneously inside the instance; excess reject/wait per config |
| Sustained store connectivity failures | Breaker moves CLOSED → OPEN after minimum calls and threshold; subsequent calls skip driver |
| Open timer expires while store still fails | Only bounded half-open probes run; breaker re-opens without a storm |
| Store recovers | Half-open probes pass and breaker closes cleanly without spikes |
| Burst of valid MongoDB duplicate keys | Breaker stays closed on business conflicts |
| Repeated Cassandra LWT `[applied]=false` | Condition conflicts never trip cluster outage breaker |
| Redis `INCR` timeout after server executes | Blind retries do not double-increment; uses operation ID / reconciliation |
| Neo4j managed transaction retries | External side effects never execute multiple times |
| Redis cache fails and falls back to MongoDB | Primary store's limiter protects critical paths from cache stampede |
| Full queue with request past deadline | Expired request never hits the driver after waiting |
| One Cassandra node fails while other partitions stay healthy | Breaker scope avoids needlessly blocking healthy traffic |
| 10 instances recover together | Jitter/probe caps prevent synchronized recovery spikes |

In plain Java, use `CountDownLatch`/`CyclicBarrier` to force threads into the guarded section concurrently and track `maxInFlight` with `AtomicInteger`. With Resilience4j, use controllable clocks or short open durations in tests to verify state transitions without relying on brittle timing sleeps.

### 11.1. Minimal Unit Test for a Semaphore Bulkhead

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

ConcurrentCallLimiter limiter = new ConcurrentCallLimiter(1);
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);
AtomicInteger executed = new AtomicInteger();

Thread first = new Thread(() -> limiter.execute(() -> {
    executed.incrementAndGet();
    entered.countDown();
    try {
        release.await();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(e);
    }
    return "ok";
}));
first.start();
entered.await();

// First call holds the sole permit; second call must be rejected.
try {
    limiter.execute(() -> {
        executed.incrementAndGet();
        return "unexpected";
    });
    throw new AssertionError("Expected overload rejection");
} catch (ConcurrentCallLimiter.TooManyConcurrentCallsException expected) {
    // Expected: second operation did not execute.
} finally {
    release.countDown();
    first.join();
}

assert executed.get() == 1;
```

This test is **illustrative**; production tests should pass timeouts to `await`/`join` to avoid hanging on prior failures, and use JUnit assertions rather than Java `assert` when `-ea` is off. It proves the **limiter** rejects when out of permits, not breaker transitions, reconnects, or failover delays.

## 12. Practice Problem: Slow Redis Cascading into MongoDB

A learning platform runs two APIs:

- `GET /users/u42/dashboard` reads Redis cache, falls back to MongoDB progress on miss, and optionally calls Neo4j for recommendations.
- `POST /users/u42/lessons/l17/complete` updates MongoDB conditionally on `version`, then updates read models via events.

Incident: Redis degrades, with `GET` taking 2 seconds instead of 5 ms; concurrent API traffic jumps from 100 to 500 req/s. MongoDB is healthy yet near its connection limit. Neo4j has a heavy recommendation query for well-connected users taking 1 second.

**Design tasks:**

1. Size/assign **bulkheads** across Redis cache GET, critical MongoDB reads, MongoDB conditional writes, and Neo4j recommendations. Why not use one shared semaphore?
2. Configure **circuit breakers** for Redis cache GET and Neo4j recommendations. Which errors count as dependency failures? Should `version conflict` open MongoDB's breaker?
3. Allocate timeout/queue budgets so a dashboard request with a 1-second deadline doesn't stall in Redis for 2 seconds.
4. When the Redis breaker opens, should all 500 req/s fall back directly to MongoDB? What single-flight, limiting, and caching policies apply?
5. When the circuit enters `HALF_OPEN`, how do you stop all Java instances from probing in a burst?
6. For the completion `POST`, if Java loses the response after MongoDB may have written, why is **exception-only retry** dangerous?
7. Once Redis recovers, which metrics prove the API cleared backpressure and workers synced caches to current versions?
8. For Cassandra/Neo4j read models, can you weaken consistency or skip permission checks just to "fall back fast"?

**Comparison hints:** Separate bulkheads for critical vs. optional paths, give cache GET tight timeouts, open Redis circuit when error/slow rates cross thresholds without flooding MongoDB. Guard every MongoDB fallback with its own limiter; coalesce concurrent same-key misses and return degraded responses past budget. In Neo4j, cap traversal depth and concurrency, returning empty recommendations only if product rules permit. Guard MongoDB `POST` with `operationId` and conditional version/state; reconcile timeouts before reporting or safely retrying. Track circuit transitions, in-flight counts, rejections, retries, p95/p99 latency, backlogs, and stale-read rates during recovery.

## 13. Java Implementation Checklist

1. **Scope:** Which dependencies/operations carry distinct SLOs or resource costs needing separate bulkheads or breakers?
2. **Limits:** Are in-flight permits, queue sizes, and acquire waits derived from load tests and max instance counts?
3. **Time budgets:** Do driver timeouts, pool waits, retries/backoff, and overall deadlines add up within budget?
4. **Classification:** Are timeouts/network failures cleanly separated from conflicts, not-found, duplicate keys, and bulkhead rejections?
5. **Opening thresholds:** Do sliding windows, minimum calls, failure/slow thresholds, and open wait times reflect real traffic?
6. **Recovery:** Are half-open probes capped, staggered across instances, and avoiding critical non-idempotent writes?
7. **Safe retries:** Do writes enforce idempotency, operation IDs, conditional updates, and `UNKNOWN_OUTCOME` handling?
8. **Fallbacks:** Is stale data acceptable, and are fallback stores protected by their own limiters against load spikes?
9. **Drivers:** Are clients/pools reused, and are reconnect/topology, request queues, and timeouts configured accurately for the version?
10. **Operations:** Do dashboards and alerts cover rejections, open durations, latency, pool waits, backlogs, failure classes, and stale reads?
11. **Testing:** Have overload, post-write timeouts, half-open recovery, and realistic topology failovers been tested?
12. **Security and consistency:** Can any fallback ever bypass authorization, weaken consistency improperly, or return false success?

## 14. Conclusion

**Concurrency limiting** protects resources by capping active calls; **circuit breakers** protect systems by pausing calls when failure/slowness signals show an unhealthy store. They solve two distinct problems and work best alongside **deadlines, bounded queues, budgeted retries, accurate error classification, and safe fallbacks**.

Across Java and NoSQL, no single protection template fits all stores: MongoDB involves pools, topology, and conditional writes; Redis involves command queues, cache misses, and stampede risk; Cassandra involves consistency levels, hot partitions, and LWTs; Neo4j involves graph traversals and transaction retries. True fault tolerance does more than lower exception counts—it **preserves business correctness**, keeps recovering stores from re-collapsing, and gives operators clear visibility into slowness, intentional shedding, and genuine recovery.
