# Per-Failure-Domain Retry Limits

An application often calls multiple dependencies: databases, caches, payment services, identity providers, search services, and internal APIs. When one dependency is slow or failing, retries can help overcome transient errors. However, if all dependencies share a single retry quota, one failing system can exhaust the retry budget of the entire application. Healthy dependencies also lose their ability to retry, while growing attempt counts hold threads, connections, sockets, and queues longer.

Isolating retry limits per dependency failure domain contains the blast radius: each dependency has an appropriate retry budget, concurrency limit, timeout, and error policy. A global quota can still be maintained as a final safeguard, but separate quotas ensure failures in dependency A do not consume retries reserved for dependency B.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, configure timeouts, enforce load limits, monitor JVM/container metrics, and handle saturation or leaks. The focus here is bounding retries per failure domain to protect each dependency's resources and preserve capacity for healthy flows.

## 1. Why Must Retries Be Isolated by Dependency?

Suppose a request crosses three dependencies:

~~~text
Incoming request
      |
      +----> Catalog API
      |
      +----> Inventory API
      |
      +----> Payment API
~~~

Catalog is healthy, Inventory has elevated latency, and Payment is returning errors. If all three share a single retry budget, Payment errors can consume the entire quota. When Catalog hits a brief network glitch, the application has no tokens left to retry even though Catalog has ample capacity and the operation is safe.

Retries also increase load on a failing dependency. If 1,000 requests/second each retry twice, the backend can receive up to 3,000 attempts/second. An overloaded backend slows down further, creating more timeouts and retries; this feedback loop can turn a localized fault into a cascading outage.

Per-dependency retry limits solve two problems:

- **Quota isolation:** Inventory retries do not spend tokens belonging to Catalog or Payment.
- **Resource isolation:** threads, connections, queues, and concurrency dedicated to one dependency do not exhaust resources of other dependencies.

Separating retry budgets alone is not enough. If all initial requests still share an unbounded executor or connection pool, a failing dependency can still stall other flows. Combine retry budgets with bulkheads and admission control.

## 2. Retry Amplification and Multiplied Load

Every retry is a new attempt. If a request has at most \(A\) attempts, including the initial attempt, the maximum number of additional attempts is \(A-1\).

With \(R\) initial requests and a retryable failure rate \(p\), the approximate retry load in an observation interval is:

\[
R_{retry}\approx R\times p\times E[\text{retry attempts per failed request}]
\]

For example, 1,000 requests/second, 40% transient failures, and an average of 1.5 extra attempts per failed request:

\[
1.000\times 0,4\times 1,5=600
\]

The application generates roughly 600 extra retry attempts/second. Total load reaching the dependency can rise to around 1,600 attempts/second if all initial attempts are sent.

This is an average-based estimate and does not describe bursts or tail behavior. Under overload, failure rates typically rise at the exact moment service rates drop, so retry load can surge precisely when the backend is least able to handle it.

### 2.1. Multi-Layer Retries Multiply Attempt Counts

If three independent layers each permit up to three attempts, a single logical request can generate up to:

\[
3\times3\times3=27\ \text{attempts at the final tier}
\]

Not every request reaches the maximum, but nested retries can amplify load dramatically. Designate one layer to own retries for each dependency call, or propagate retry contexts/budgets across layers so each layer does not grant fresh quotas on its own.

### 2.2. Timeouts and Retry Overlap

A caller timeout does not prove the previous attempt has stopped. If the application launches a new attempt while the prior attempt is still running, the dependency can receive two concurrent operations for the same logical request. For queries or HTTP calls that are not truly cancelled, retry overlap raises concurrency and can duplicate side effects.

Count running attempts toward the bulkhead. Allow overlap only intentionally, bound parallel hedges/attempts, and guarantee idempotency.

## 3. Defining Each Dependency's Failure Domain

A retry budget should map to an operationally meaningful failure domain. Do not lump every API into one quota simply because they live in the same client class.

A dependency key can be defined by:

- Target service/host or cluster.
- Operation class, such as read, write, search, or payment.
- Pool/connection route if endpoints have independent capacities.
- Region or shard if failures affect only one zone.
- Tenant/workload class when fairness protection is required.

Do not create a separate quota for every URL or every request ID; the number of budgets must be finite and operable. If a service exposes multiple endpoints that all depend on one shared database, the quota may belong at the database failure domain rather than per endpoint.

### 3.1. One Dependency Does Not Mean All Operations Are Equal

A service may have cheap read operations and critical write operations. If both share one quota, read traffic retries can consume the retry share needed by writes. You can split budgets by operation class while keeping a global cap so total service retries remain bounded.

Example:

| Failure Domain | Separate Budget | Bulkhead |
|---|---|---|
| Catalog read | Catalog-read retry quota | Catalog-read concurrency |
| Inventory lookup | Inventory retry quota | Inventory connection/concurrency |
| Payment write | Payment-write retry quota | Payment-write concurrency |
| Identity lookup | Identity retry quota | Identity client pool |

Budget names and counts should reflect domains that can fail independently. Splitting too finely complicates configuration and measurement; grouping too broadly loses isolation.

## 4. What Is a Retry Budget?

A retry budget limits how many additional attempts the system may dispatch within a time window or as a ratio of original requests. The first attempt normally does not consume a retry token; each retry actually dispatched consumes one token.

A budget can be expressed as:

- Maximum retries within a time window.
- A token bucket with capacity and refill rate.
- A ratio of retries to original requests or successful requests.
- Caps per dependency and operation class.

A retry budget complements `max attempts`. `Max attempts` caps attempts for a single logical request; a retry budget caps total extra attempts across many concurrent requests.

### 4.1. Token Bucket

A token bucket has:

- \(C\): maximum tokens in the bucket.
- \(r\): refill rate, tokens/second.
- \(T(t)\): available tokens at time \(t\).

Tokens accumulate over time without exceeding capacity:

\[
T(t)=\min(C,\ T(t_0)+r(t-t_0))
\]

This expression describes the refill step prior to deducting tokens for retries dispatched during that interval.

A retry is dispatched only if the bucket holds at least one token. When the bucket is empty, the application stops retrying, returns an appropriate error, or falls back.

For instance, a dependency has a capacity of 60 tokens and refills at 6 tokens/second. After a burst, up to 60 retries can be accepted immediately; thereafter, the budget recovers gradually at 6 retries/second.

Token buckets allow bounded bursts. If a dependency needs smoother retry throttling, reduce capacity or use a sliding window/ratio budget.

### 4.2. Ratio Budget

Another policy limits retries as a proportion of original requests in a window:

\[
\text{retry ratio}=
\frac{\text{retry attempts}}{\text{original requests}}
\]

For example, allow at most 10 retries per 100 original requests in the measurement window. A ratio budget scales automatically with traffic: higher original traffic creates more quota, while low traffic does not accumulate unbounded quota.

Define the denominator clearly. You can use received original requests, successful original requests, or a stable baseline. If using successful requests, when a dependency fails completely no new quota is refilled; that can be desirable to halt a retry storm quickly.

### 4.3. Max Attempts Is Still Required

A dependency-wide retry budget does not replace per-logical-request limits. A single request could keep retrying multiple times if the budget still has tokens and the deadline is long. Therefore, enforce all of:

- Max attempts per request.
- Max elapsed time/deadline.
- Per-dependency retry budget.
- Bulkhead/concurrency limit for running operations.

## 5. Every Dependency Has Its Own Budget

Do not use a single retry counter for the entire application. Each dependency policy keeps its own quota:

~~~text
                 Retry admission
                       |
          +------------+------------+
          |            |            |
       Catalog      Inventory     Payment
       budget        budget        budget
          |            |            |
       Catalog      Inventory     Payment
       bulkhead     bulkhead      bulkhead
          |            |            |
       client        client        client
~~~

When Inventory fails continuously and exhausts its tokens, Inventory retries are blocked. Catalog retains its own quota and keeps retrying transient errors as long as deadline, idempotency, and capacity remain.

### 5.1. Add a Global Budget as a Final Safeguard

Per-dependency budgets stop one dependency from taking another's quota, yet if all dependencies suffer issues simultaneously, aggregate retries can still be high. You can combine:

- Per-dependency budgets.
- A global retry budget for the entire process or service.
- A fleet-wide budget if total retries across multiple replicas must be controlled.

A retry is dispatched only when all required quotas permit it. The global budget must be wide enough not to erase isolation between dependencies.

Per-replica local budgets are easy to implement and avoid network calls on the retry path, though fleet-wide quota scales with replica count. If a hard fleet-wide cap is needed, allocate quotas per instance or use a distributed coordinator—weighing coordinator cost, latency, and failure modes. Never add a synchronous central service to every retry if that service itself can become a bottleneck.

## 6. Retry Budgets Do Not Replace Bulkheads

A retry budget limits extra attempts. A bulkhead limits active operations and resources a dependency may hold.

A slow dependency can fill a connection pool even with zero retries. Conversely, a retry budget may still have tokens when an executor is out of workers. Both mechanisms protect different dimensions:

| Mechanism | Protects |
|---|---|
| Retry budget | Total retry attempts |
| Max attempts | Attempts per logical request |
| Semaphore/bulkhead | In-flight operations |
| Dedicated executor | Dependency workers and queue |
| Connection pool limit | Borrowed connections |
| Bounded queue | Waiting tasks and retained payloads |
| Deadline/timeout | Duration resources are held |
| Circuit breaker | Stops calling a dependency with high error rates |

### 6.1. Separate Workers and Connection Pools

If Catalog and Payment share an executor, a wave of Payment timeouts can occupy all workers and starve Catalog. Use dedicated executors or semaphores per failure domain.

Connection pools must also be sized per dependency. Do not create huge pools for every service, as total sockets, threads, and connections can exceed process budgets or backend limits.

### 6.2. Retry Lanes with Lower Quotas Than Initial Requests

Under overload, fresh requests may matter more than retries of older requests. You can:

- Reserve most concurrency for first attempts.
- Cap retry concurrency lower than initial concurrency.
- Use a separate retry queue with small capacity.
- Prioritize tasks with sufficient remaining deadline.
- Reject retries when queues or dependency pools reach watermarks.

Never hold semaphore permits during backoff. Release permits when an attempt ends; wait out backoff outside the permit before requesting a slot for the next attempt.

## 7. Classifying Errors Before Spending Retry Tokens

Not all errors are retryable. Classify by semantics and operation state:

| Error | Typical Appropriate Action |
|---|---|
| Connection reset before sending request | Can retry if budget/deadline remain |
| Transient DNS/connect failure | Can retry with limits |
| HTTP 429 | Respect `Retry-After` and budget |
| HTTP 503/502 | Can retry if dependency indicates transient failure |
| Timeout after sending write request | Outcome may be unknown; needs idempotency/status lookup |
| Validation/authentication error | Do not retry automatically |
| Schema/serialization mismatch | Do not retry; fix contract |
| Circuit breaker open | Fail fast, do not spend retry tokens |
| Local bulkhead full | Do not retry immediately; local capacity is lacking |
| Deadline expired | Stop retrying |

Spend a token only right before dispatching an attempt classified as retryable. If tokens are acquired before knowing whether an error is retryable, non-retryable errors can drain the quota.

## 8. Backoff and Jitter per Dependency

Backoff spaces out attempts so the backend has time to recover. A bounded exponential backoff formula:

\[
d_n=\min(d_{max},d_0\times 2^{n-1})
\]

Add jitter so clients do not retry in lockstep:

\[
d_{actual}\sim U(0,d_n)
\]

Or use equal/decorrelated jitter per library policy. For HTTP 429/503, if the server sends `Retry-After`, respect it while enforcing the request deadline and local max delay.

Each dependency may need different backoff. Database lock contention, rate-limited APIs, and connection resets have different recovery patterns. Do not apply a single fixed delay to every service.

Never hold workers or connections while sleeping. Backoff must be interruptible and stay within the overall deadline.

## 9. Deadlines Must Encompass All Retries

Having tokens in the retry budget does not mean the request has time left. Total request budget must include:

\[
T_{total}=
T_{attempts}
+T_{backoff}
+T_{queue/pool\ wait}
\]

Before each attempt:

1. Compute remaining deadline.
2. If expired, stop.
3. Wait for backoff if needed, without exceeding remaining time.
4. Request a bulkhead permit within remaining time.
5. For attempts after the first, check the retry budget.
6. Call the dependency with a timeout less than or equal to remaining deadline.
7. Release the permit when the attempt actually finishes.

If a prior attempt timed out on the caller side while still running, do not assume the permit has been returned. The operation owner must terminate or safely abort before resources are reused.

## 10. Idempotency and Unknown Outcomes

A timeout after sending a request does not tell you whether the server processed it. For write operations, retrying can duplicate side effects.

Example:

~~~text
Client sends payment creation command
        |
        v
Server commits payment
        |
        v
Response is lost
        |
        v
Client times out and retries
~~~

Before retrying writes:

- Use a stable idempotency key for the same logical operation.
- Server stores outcomes keyed by idempotency key with proper transaction semantics.
- Provide a status lookup API when outcomes are unknown.
- Never change the key across retries.
- Retry only operations with safe semantics or deduplication mechanisms.

A retry budget bounds attempt counts, but does not guarantee side effects happen only once.

## 11. Circuit Breakers Coordinating with Retry Budgets

A circuit breaker monitors dependency errors/latencies and transitions states:

- **Closed:** permits requests under the bulkhead and retry budget.
- **Open:** fails fast when the dependency shows signs of failure; dispatches no retries.
- **Half-open:** permits a bounded number of probes to check recovery.

When a breaker is open, retry tokens should not be spent by locally fast-failed requests. Half-open probes should have their own tiny quota instead of flushing the entire retry queue right as the dependency begins recovering.

Retry budgets and circuit breakers play different roles. The budget caps total retries; the breaker decides whether to send requests to the dependency right now. The bulkhead limits concurrent in-flight requests. Combining all three avoids retry storms and preserves capacity for healthy regions.

## 12. Java Example: Dedicated Token Bucket per Dependency

The snippet below illustrates a thread-safe retry budget. Each dependency gets its own instance; the first attempt does not call `tryAcquire()`, and only retries consume tokens.

~~~java
final class RetryBudget {
    private final double capacity;
    private final double refillTokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    RetryBudget(int capacity, double refillPerSecond) {
        if (capacity <= 0 || !Double.isFinite(refillPerSecond)
                || refillPerSecond <= 0) {
            throw new IllegalArgumentException("budget values must be positive");
        }
        this.capacity = capacity;
        this.refillTokensPerNano = refillPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        long elapsedNanos = now - lastRefillNanos;
        if (elapsedNanos > 0) {
            tokens = Math.min(
                    capacity,
                    tokens + elapsedNanos * refillTokensPerNano);
            lastRefillNanos = now;
        }

        if (tokens < 1.0) {
            return false;
        }

        tokens -= 1.0;
        return true;
    }
}
~~~

This example uses `System.nanoTime()` for monotonic refill; `synchronized` protects token state under concurrent calls. Capacity and refill values are per-dependency configurations, not shared defaults for all services.

Registering separate policies:

~~~java
Map<String, RetryBudget> retryBudgets = Map.of(
        "catalog-read", new RetryBudget(80, 8),
        "inventory-read", new RetryBudget(30, 2),
        "payment-write", new RetryBudget(10, 0.5)
);
~~~

These numbers only illustrate configuration structure. In real applications, use enums or dependency descriptors rather than arbitrary strings, validate configurations at startup, and do not allocate new budgets per request.

## 13. Example Orchestrating Per-Dependency Retries

The pseudocode below shows admission ordering. Helpers like `Deadline`, `RetryBudget`, `Bulkhead`, and client timeouts are application abstractions:

~~~java
Result callDependency(
        DependencyPolicy policy,
        Deadline deadline,
        Request request) throws Exception {

    Exception lastFailure = null;

    for (int attempt = 1; attempt <= policy.maxAttempts(); attempt++) {
        Duration remaining = deadline.remaining();
        if (remaining.isZero() || remaining.isNegative()) {
            throw new RequestDeadlineExceededException(lastFailure);
        }

        boolean acquired = policy.bulkhead().tryAcquire(
                remaining.toNanos(), TimeUnit.NANOSECONDS);
        if (!acquired) {
            throw new DependencySaturatedException(policy.name(), lastFailure);
        }

        try {
            Duration attemptRemaining = deadline.remaining();
            if (attemptRemaining.isZero() || attemptRemaining.isNegative()) {
                throw new RequestDeadlineExceededException(lastFailure);
            }

            if (attempt > 1 && !policy.retryBudget().tryAcquire()) {
                throw new RetryBudgetExhaustedException(
                        policy.name(), lastFailure);
            }

            Duration attemptTimeout =
                    min(policy.perAttemptTimeout(), attemptRemaining);
            // This client must return/throw after the attempt ends or safely aborts.
            return policy.client().execute(request, attemptTimeout);
        } catch (RequestDeadlineExceededException expired) {
            throw expired;
        } catch (RetryBudgetExhaustedException exhausted) {
            throw exhausted;
        } catch (Exception failure) {
            lastFailure = failure;
            if (!policy.isRetryable(failure)
                    || attempt == policy.maxAttempts()) {
                throw failure;
            }
        } finally {
            policy.bulkhead().release();
        }

        Duration delay = policy.backoffWithJitter(attempt);
        if (delay.compareTo(deadline.remaining()) >= 0) {
            throw new RequestDeadlineExceededException(lastFailure);
        }
        sleepInterruptibly(delay);
    }

    throw new IllegalStateException("unreachable");
}
~~~

This pseudocode explains policy rather than serving as a complete copy/paste implementation. In production code:

- `bulkhead.tryAcquire` must bound wait time by the deadline and release the permit exactly once.
- Retry tokens are spent only when ready to dispatch a retry; if local admission fails before dispatch, do not count it as a retry attempt.
- If both per-dependency and global budgets are required, check/consume both quotas with an atomic coordinator or explicit reservation rollback to avoid spending one token without dispatching.
- The pseudocode assumes `client.execute` returns/throws only after the attempt ends or safely aborts. For async clients or caller timeouts before I/O finishes, bind permit release to the completion/termination callback.
- `client.execute` must push timeouts down to the HTTP/JDBC/socket layer; a caller-side timeout does not automatically stop I/O.
- Backoff runs outside the bulkhead permit so concurrency slots are not held while waiting.
- Never retry when the circuit breaker is open or when the error is outside the retryable set.

## 14. Configuring Retry Budgets by Failure Domain

Illustrative configuration example:

~~~yaml
dependencies:
  catalog-read:
    max-attempts: 3
    per-attempt-timeout: 400ms
    retry-budget:
      capacity: 80
      refill-per-second: 8
    bulkhead:
      max-in-flight: 40
      queue-capacity: 20

  inventory-read:
    max-attempts: 2
    per-attempt-timeout: 250ms
    retry-budget:
      capacity: 30
      refill-per-second: 2
    bulkhead:
      max-in-flight: 20
      queue-capacity: 10

  payment-write:
    max-attempts: 2
    per-attempt-timeout: 700ms
    retry-budget:
      capacity: 10
      refill-per-second: 0.5
    bulkhead:
      max-in-flight: 8
      queue-capacity: 2
~~~

Numbers only illustrate configuration structure. Production values must be based on service rates, SLAs, dependency quotas, connection pools, peak traffic, payload sizes, and retry success rates. For payment writes, idempotency is a prerequisite before automatic retries.

## 15. Local vs. Fleet-Wide Retry Budgets

With 10 replicas each having a bucket capacity of 80, the fleet can emit bursts of up to 800 retries. A refill rate of 8 tokens/second per replica becomes 80 retries/second fleet-wide.

This may fit if budgets are sized per instance capacity. If the backend has a hard fleet-wide quota, coordinate:

- Divide the backend quota across replicas based on expected instance count.
- Adjust quotas when scaling up or down.
- Use a centralized quota service or distributed limiter when a hard global cap is truly necessary.
- Keep a local emergency cap so the dependency stays protected if the quota coordinator fails.

A centralized limiter adds a network dependency and can slow down or break the retry path. Do not make retry admission depend on a single central service without a local fallback.

## 16. Multi-Tenancy and Fairness

One tenant can generate many transient errors and exhaust a dependency's retry budget if quotas are shared only by service. You can layer quotas:

1. Per-tenant retry quota to cap hot tenants.
2. Per-dependency retry quota to protect the target service.
3. Global retry quota to bound total retries.

A retry is dispatched when all required quotas permit it. Avoid creating unbounded buckets by tenant ID; keep state only for active tenants with TTLs or use bounded-cardinality limiters.

Tenant quotas do not replace queue and bulkhead fairness. A single tenant can still occupy connections with initial attempts without an independent concurrency quota.

## 17. Metrics to Monitor per Dependency

Do not measure only total service-wide retries. Each failure domain needs its own metrics:

| Metric | Meaning |
|---|---|
| Original request rate | Initial logical request rate |
| Retry attempt rate | Additional attempts per second |
| Retry ratio | Retry attempts / original requests |
| Retry budget available | Remaining tokens or quota |
| Retry budget exhausted | Retries blocked due to empty quota |
| Retry success rate | Ratio of retry attempts succeeding |
| Attempts per logical request | Average/maximum attempts |
| Bulkhead in-flight | Operations currently holding slots |
| Bulkhead rejected/wait | Admission failures or wait times |
| Pool active/pending | In-use connections and waiting borrowers |
| Dependency latency/error | Latency and errors per operation |
| Circuit state/probe | Closed/open/half-open and probe counts |
| Orphan attempts | Attempts timed out at caller yet still running |

Use bounded-cardinality dependency names and operation classes as labels. Never use full URLs, request IDs, user IDs, or exception messages as metric labels. Use traces to correlate attempts belonging to the same logical operation.

### 17.1. Interpreting Signals

- Retry rate rising, budget draining fast, dependency latency rising: the dependency is degrading and retries are amplifying load.
- Budget exhausted while initial requests still succeed: the retry policy may be too aggressive or error classification too broad.
- Retry budget still has tokens while bulkhead rejects: the bottleneck is concurrency/resource capacity, not retry quota.
- Retry attempts low while pool pending is high: initial load or long-held operations are causing saturation.
- Retry success rate persistently low: reduce retries, open the circuit, or switch to fallback.
- One dependency's budget exhausted while others stay normal: isolation is containing the fault; investigate that dependency separately.

## 18. Incident Runbook When a Dependency Exhausts Its Retry Budget

1. Identify which dependency and operation class exhausted its budget.
2. Compare original request rate, retry rate, and retry ratio.
3. Inspect latency, error codes, timeout phases, and circuit state.
4. Check whether old attempts continue running after caller timeouts.
5. Check the dependency's bulkhead, executor queue, and connection pool.
6. Verify errors are truly retryable and operations are idempotent.
7. Stop retrying once the budget is exhausted; do not introduce new retry loops at another layer.
8. Open the circuit or shed load if the dependency has no remaining capacity.
9. Use fallbacks/caches/stale responses if semantics permit.
10. Protect capacity for healthy dependencies via separate executors, pools, and budgets.
11. When the dependency recovers, let retry quotas refill gradually and bound half-open probes.
12. Confirm retry ratio, queues, pool pending, and latency return to baseline.

Do not raise the retry budget simply because requests are failing heavily. First verify whether the dependency has capacity to accept extra attempts.

## 19. Load Testing and Fault Injection

Test these scenarios:

1. Catalog fails continuously while Inventory and Payment stay healthy.
2. Two dependencies fail concurrently while keeping separate retry budgets.
3. A dependency returns 429/503 with a long `Retry-After`.
4. A dependency times out while old attempts keep running.
5. Initial request traffic spikes while the retry budget is nearly empty.
6. One tenant triggers a retry storm.
7. Replicas scale up from few to many and aggregate local budgets shift.
8. Retry token bucket drains and refills gradually.
9. Circuit breaker transitions open/half-open while retries are waiting.
10. Bulkhead fills even though retry budget still has tokens.
11. Executor queue rejections and connection pool pending waits increase.
12. Remote write timeout with unknown outcome and idempotency key.
13. Global quota coordinator becomes unavailable.
14. Backend recovers slowly while multiple replicas resume retrying.

Measure per-dependency retry rate, total attempt amplification, budget exhaustion, in-flight counts, queues/pools, downstream latency, and recovery time. Confirm failures in one dependency do not drain retry quotas of others, retries never exceed budget, and initial requests remain controlled by bulkheads.

## 20. Common Mistakes

1. **Using one global retry budget:** a failing dependency can consume quota meant for healthy dependencies.
2. **Isolating only retry budgets:** threads and connections may still be shared enough that one dependency stalls everything.
3. **Not bounding initial requests:** even with retries blocked, baseline traffic can overload the backend.
4. **Omitting max attempts:** one request can spend many tokens and hold deadlines too long.
5. **Retrying at multiple layers:** attempt counts multiply across layers.
6. **Spending tokens before checking retryability:** non-retryable errors drain quota.
7. **Holding bulkhead permits during backoff:** slots stay occupied while nothing runs.
8. **Releasing permits on caller timeout:** operations may still be consuming resources.
9. **Retrying non-idempotent writes:** side effects can duplicate.
10. **Retrying when the circuit is open:** sending attempts to a dependency already blocked by local policy.
11. **Sharing quota across tenants without fairness:** hot tenants consume the retry allowance.
12. **Giving every replica a large bucket without totaling the fleet:** aggregate retries exceed backend quotas.
13. **Centralized limiters with no local fallback:** limiter outages break all retry admission.
14. **Not measuring retry success rate:** the system keeps paying the cost of futile retries.
15. **Raising quotas while the backend is overloaded:** amplifies the outage instead of recovering.

## 21. Per-Dependency Retry Limit Checklist

- Identify each dependency's failure domain and operation classes.
- Give each dependency its own retry budget with no unintended token sharing.
- Add a global retry cap if aggregate load must be bounded.
- Enforce max attempts and deadlines per logical request.
- Retry only classified transient errors.
- Spend tokens only when a retry attempt is actually dispatched.
- Use backoff with jitter and respect `Retry-After` within the deadline.
- Never hold bulkhead permits during backoff.
- Enforce appropriate concurrency, executor, queue, and connection pool limits.
- Keep retry concurrency lower than or separately quotaed from initial attempts when needed.
- Ensure attempt timeouts never exceed remaining request deadlines.
- Cancel/terminate old attempts or count them as in-flight before overlapping retries.
- Write operations carry idempotency keys and status lookup for unknown outcomes.
- Circuit breakers prevent retries when a dependency is open.
- Account for tenant fairness and fleet-wide quotas where applicable.
- Track retry ratio, budget exhaustion, in-flight counts, and pool pending per dependency.
- Fault tests prove one dependency's failure does not exhaust another dependency's retry budget.

Separate retry budgets limit extra attempts within each failure domain. Combined with bulkheads, timeouts/deadlines, circuit breakers, idempotency, and per-dependency observability, an application can retry transient faults without letting one broken dependency consume the threads, connections, queues, and recovery headroom of healthy dependencies.
