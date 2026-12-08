# Rate Limiting and Concurrency Limiting with Aspect-Oriented Programming (AOP)

## 1. Why place limiting policies in an aspect?

In a system with many execution points, not every method should be allowed to accept unlimited calls. An operation may consume connections, threads, CPU, memory, or external service quotas. When multiple places share the same load-control policy, **Aspect-Oriented Programming (AOP)** lets you enforce limiting logic at selected *join points* rather than scattering check and resource-release code into every business method.

There are two independent questions:

1. **Rate limiting:** within a given time interval, how many requests may begin? For example, an average of 10 requests/second with burst tolerance up to 20 requests.
2. **Concurrency limiting:** at a given instant, how many operations may be in progress/unfinished? For example, at most five operations using a connection pool.

They can be applied individually or combined. A rate limiter regulates the **start cadence**; a concurrency limiter regulates the **number of active tasks**. An appropriate aspect intercepts calls at entry, decides accept/reject/wait, and forwards or halts execution according to the published policy.

**Learning objective:** understand limiting algorithms, define accurate measurement units and pointcut scope, implement advice preserving results/exceptions/cancellation, bound memory and wait times, and assess behavior across multithreading, asynchrony, and multiple instances.

## 2. Distinguishing the two limits by example

Suppose a system allows at most **20 calls per second** and at most **4 concurrent calls**.

- If 20 calls arrive rapidly and each finishes in 1 ms, concurrency may never exceed 4, yet the rate limiter still rejects calls beyond the allocated budget.
- If only 5 calls arrive within one second but each takes 10 seconds, rate is valid while the concurrency limiter must block the fifth call if the prior four have not finished.
- If one call finishes and another immediately replaces it, active tasks stay at most 4; capping starts per second is a separate control axis.

| Property | Rate limiter | Concurrency limiter |
| --- | --- | --- |
| Target of limit | Arrivals/permitted starts over time | Unfinished in-flight operations |
| Configuration unit | calls/s, calls/min, tokens/s, burst capacity | Permits, slots, or in-flight tasks |
| Core state | Tokens, time windows, counts within window | Held permits and available permits |
| On operation completion | Usually does not refund consumed tokens | Releases permit exactly once |
| When quota exhausted | Reject or bounded wait | Reject or bounded wait |
| Risk if missing | Bursts/spam and quota exhaustion | Resource exhaustion, pool starvation, OOM |
| Hard part | Defining time, bursts, quota partitioning | Defining lifecycle, timeouts, cancellation, deadlocks |

When a task completes, freed slots become available immediately; with rate limiting, finishing fast **does not create extra rate budget**. Avoid confusing the two when configuring both.

### In-flight limits are not thread limits

An asynchronous task may leave the calling thread and continue awaiting I/O later. If the goal is limiting active in-progress requests, the slot must be held until a terminal state, **not** only until the method returns a `Future` or `CompletionStage`. Conversely, if the policy only limits concurrent threads inside a synchronous CPU section, a shorter slot scope can be right. Before coding, always specify the unit and exact “start/end” moments.

## 3. Where an aspect sits on the execution path

In general AOP:

- **Join point:** a point where interception can apply, such as executing a selected method.
- **Pointcut:** an expression/policy selecting controlled methods, operation classes, resource groups, or code regions.
- **Before advice:** can check quota before running work, but cannot easily guarantee permit release on every exit path without coordination.
- **Around advice:** suited for acquiring permits/tokens, forwarding the target call **exactly once**, observing success/exceptions, and releasing permits in `finally` for synchronous lifecycles.
- **After advice:** can observe completion, provided it pairs cleanly with the corresponding acquire and real completion path.

General flow of a synchronous around advice:

~~~mermaid
flowchart TD
    A[Call matches pointcut] --> B{Concurrency slot available?}
    B -->|No| R[Reject or bounded wait]
    B -->|Yes| C[Acquire slot]
    C --> D{Rate token available?}
    D -->|No| E[Release slot then reject]
    D -->|Yes| F[Invoke business logic once]
    F --> G[Return result or rethrow original error]
    G --> H[Release slot in finally]
~~~

Ensuring **the policy applies at the right places** matters as much as the algorithm. A direct call bypassing a proxy, an internal self-call bypassing interception, or an unselected API path will silently evade limits. With bytecode weaving, intercepted points can differ. Verify actual pointcuts with tests rather than trusting declarations alone.

### Placing limits at a meaningful business boundary

If each request traverses three methods A→B→C all guarded by the same limiter, one request can consume three tokens or three slots and block itself. Identify **one logical unit**:

- Per user/API key: one customer's quota.
- Per endpoint/operation: protect one kind of operation.
- Per resource pool: protect a database, filesystem, or external service.
- Per logical request: each request receives one admission decision at one consistent boundary.
- Per attempt: each retry counts as a real call, potentially charged against quota to prevent load amplification.

An overly broad pointcut can also match the quota-control library itself, creating recursion. Scope intentionally and exclude enforcement/telemetry code from protected join points.

## 4. Rate-limiting algorithms

### 4.1 Fixed window counter

Divides time into fixed windows, such as per minute. Each window counts requests; once reaching N, further requests are rejected until the next window.

**Pros:** simple to implement and store. **Cons:** can admit nearly 2N requests in a very short span straddling two windows: N calls at the end of the old window and N at the start of the new window. Thus “100/min” does not guarantee every sliding 60-second span sees at most 100 calls.

### 4.2 Sliding window log or sliding window counter

- **Sliding log:** retains timestamps of requests within the rolling window; before deciding, evicts expired timestamps and counts. Exact, yet memory scales with request and key counts.
- **Sliding window counter:** aggregates smaller sub-buckets or interpolates between current and previous windows; lowers memory at the cost of algorithm-dependent approximation error.
- Document inclusive/exclusive bounds, backward clock jumps, and inter-machine clocks.

### 4.3 Token bucket

A bucket with maximum `capacity` and refill `rate` tokens/second. Starting work consumes one or more tokens. Tokens accumulate during idle periods up to capacity, allowing short bursts while keeping the long-term average rate bounded.

Example `capacity = 5` and `rate = 2 tokens/s`:

- Initially full at 5 tokens, admitting five requests immediately.
- A sixth request immediately after is rejected until refilled.
- After 0.5 seconds with no consumption, the bucket gains roughly one token.
- After long idle periods, the bucket never exceeds 5 tokens.

Update model at time `now`:

`tokens = min(capacity, tokens + elapsedSeconds × rate)`

When `tokens >= cost`, subtract `cost` and admit; otherwise reject or compute wait duration. With fractional `double` tokens, watch floating-point rounding and test boundary conditions; for strict quotas use integer units and sufficiently fine time granularity. Use a monotonic clock for elapsed time; wall-clock time can jump during clock syncs.

**Strengths:** supports bounded bursts and is relatively straightforward. **Weaknesses:** average rate and burst caps do not stop tight micro-bursts; if smooth pacing is required, consider pacing/bounded queuing.

### 4.4 Leaky bucket and pacing

The leaky bucket model often places requests into a bounded buffer and processes/releases them at a steady rate. It smooths traffic, at the cost of **queuing latency**, queue saturation, and cancellation responsibilities for waiting callers. What a specific “leaky bucket” does also varies across references/tools: verify whether it is a queued traffic shaper or an equivalent timestamp meter.

**No algorithm is “best” for every workload.** To tolerate small bursts then recover, token bucket fits well; to cap requests in any rolling window, pick a sliding window; to emit at a steady cadence, consider a bounded scheduler/queue.

## 5. Limiting concurrent calls with permits

A counting semaphore suits synchronous operations:

1. Define maximum slots `maxConcurrent`.
2. On entering advice, call `tryAcquire()` for one permit; if unavailable, reject immediately or wait bounded by timeout.
3. Only after acquiring a permit may business logic run.
4. Use `finally` to release the permit when business logic finishes or throws.
5. Never release if not acquired; never release twice; never hold a permit after the task ends.

Ideal invariants at steady state:

`0 <= inFlight <= maxConcurrent`

`availablePermits + inFlight = maxConcurrent`

Note this general model assumes one task holds one permit and nothing else resizes permits. When multiple threads concurrently acquire/release, instantaneous snapshots of separate counters may momentarily diverge.

### Fail-fast or wait?

**Fail-fast:** `tryAcquire()` returns immediately. Advantage: predictable rejection latency without building queues. Disadvantage: higher “busy” error rates during brief bursts.

**Bounded wait:** `tryAcquire(timeout, unit)` lowers rejection rates when slots free up quickly, provided timeouts, waiting threads, cancellation, and request deadlines are bounded. Spawning unlimited threads to wait on permits merely shifts overload into memory and scheduler exhaustion.

**Unbounded wait:** easily stalls systems and breaches latency SLOs; avoid as a default on latency-sensitive APIs. On event loops or critical callbacks, never block threads waiting for semaphores; use bounded async queues or early rejection.

### Fairness and priority

A semaphore can use a fair policy, yet fairness neither creates extra capacity nor guarantees deadlines are met. Fairness often adds coordination overhead; for multi-priority traffic, reserve slots or isolate pools explicitly. Do not let slow calls or retries consume every slot needed by high-priority work without admission control.

## 6. Combining both limits in a single around advice

When both rate and concurrency apply, check order alters semantics:

**Option A: check rate then concurrency.** Naturally charges every attempt against rate quota, yet if concurrency rejects the call, a token was already spent; refunding tokens requires explicit fairness rules and rollback logic.

**Option B: acquire concurrency slot then check rate.** Calls rejected for full concurrency do not spend rate tokens; if rate tokens are exhausted, release the slot immediately. Useful when rate quota applies only to requests actually admitted to execution. Under heavy permit contention, admission order may differ from arrival order.

No single order fits every quota; decide explicitly **whether concurrency rejections count against rate quota**, and who owns policy decisions (client, endpoint, operation, tenant). The Java example below demonstrates **Option B, fail-fast**, keeping code clear and permits balanced.

Rejection responses must be meaningful:

- In APIs, define rate-limit / busy errors, e.g., matching protocol status codes and retry hints when reasonably estimable.
- In method libraries, throw distinct exceptions like `RateExceeded` and `CapacityExceeded` so callers can handle them.
- Never pretend a call succeeded when business logic never ran.
- Never replace a business error with “rate exceeded” after business logic already started, unless active interruption and contracts explicitly allow it.

## 7. Standalone Java 17+ example: token bucket + semaphore in advice

This example creates a **JDK dynamic proxy** illustrating around advice for interface `Task`. The token bucket uses an injected monotonic clock so refill can be tested by advancing virtual time without `Thread.sleep()`. A semaphore caps concurrent executions; the second test intentionally holds one call blocked via `CountDownLatch` to verify rejecting another call. The two tests use two independent limiters.

**File: `AopAdmissionDemo.java`**

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

public class AopAdmissionDemo {
    public interface Task {
        String execute(String id) throws InterruptedException;
    }

    static final class RateExceeded extends RuntimeException {
        RateExceeded() {
            super("rate limit");
        }
    }

    static final class CapacityExceeded extends RuntimeException {
        CapacityExceeded() {
            super("concurrency limit");
        }
    }

    static final class ManualClock implements LongSupplier {
        private final AtomicLong now = new AtomicLong();

        @Override
        public long getAsLong() {
            return now.get();
        }

        void advanceNanos(long nanos) {
            now.addAndGet(nanos);
        }
    }

    static final class TokenBucket {
        private final double capacity;
        private final double refillPerSecond;
        private final LongSupplier ticker;
        private double tokens;
        private long lastNanos;

        TokenBucket(double capacity, double refillPerSecond,
                    LongSupplier ticker) {
            if (!(capacity > 0) || !(refillPerSecond > 0)) {
                throw new IllegalArgumentException("positive limits required");
            }
            this.capacity = capacity;
            this.refillPerSecond = refillPerSecond;
            this.ticker = ticker;
            this.tokens = capacity;
            this.lastNanos = ticker.getAsLong();
        }

        synchronized boolean tryConsume() {
            long now = ticker.getAsLong();
            // With a monotonic clock, normal elapsed time is always >= 0.
            if (now > lastNanos) {
                double elapsedSeconds =
                    (now - lastNanos) / 1_000_000_000.0;
                tokens = Math.min(
                    capacity, tokens + elapsedSeconds * refillPerSecond
                );
                lastNanos = now;
            }

            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }

    static final class AdmissionAdvice implements InvocationHandler {
        private final Object target;
        private final TokenBucket bucket;
        private final Semaphore slots;

        AdmissionAdvice(Object target, TokenBucket bucket, int concurrent) {
            if (concurrent <= 0) {
                throw new IllegalArgumentException("positive slots required");
            }
            this.target = target;
            this.bucket = bucket;
            this.slots = new Semaphore(concurrent);
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            if (method.getDeclaringClass() == Object.class) {
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException error) {
                    throw error.getCause();
                }
            }

            if (!slots.tryAcquire()) {
                throw new CapacityExceeded();
            }

            try {
                if (!bucket.tryConsume()) {
                    throw new RateExceeded();
                }

                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException error) {
                    // Preserve original business error cause.
                    throw error.getCause();
                }
            } finally {
                // Exactly one release for each successful acquire.
                slots.release();
            }
        }
    }

    static Task guarded(Task target, TokenBucket bucket, int concurrent) {
        return (Task) Proxy.newProxyInstance(
            Task.class.getClassLoader(),
            new Class<?>[] {Task.class},
            new AdmissionAdvice(target, bucket, concurrent)
        );
    }

    static final class HeldTask implements Task {
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);

        @Override
        public String execute(String id) throws InterruptedException {
            if ("hold".equals(id)) {
                entered.countDown();
                release.await();
            }
            return "ok-" + id;
        }
    }

    public static void main(String[] args) throws Exception {
        ManualClock ticker = new ManualClock();
        Task rateTask = guarded(
            id -> "ok-" + id,
            new TokenBucket(2, 2, ticker),
            2
        );

        System.out.println(rateTask.execute("first"));
        System.out.println(rateTask.execute("second"));

        try {
            rateTask.execute("third");
        } catch (RateExceeded error) {
            System.out.println("rate=blocked");
        }

        ticker.advanceNanos(500_000_000L);
        System.out.println(rateTask.execute("after-refill"));

        HeldTask held = new HeldTask();
        Task concurrentTask = guarded(
            held,
            new TokenBucket(100, 100, System::nanoTime),
            1
        );

        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            Future<String> first = pool.submit(
                () -> concurrentTask.execute("hold")
            );
            held.entered.await();

            try {
                concurrentTask.execute("other");
            } catch (CapacityExceeded error) {
                System.out.println("concurrency=blocked");
            }

            held.release.countDown();
            System.out.println(first.get());
            System.out.println(concurrentTask.execute("after-release"));
        } finally {
            held.release.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

Run commands:

~~~bash
javac AopAdmissionDemo.java
java AopAdmissionDemo
~~~

**Expected stdout** (barring abnormal external interruption):

~~~text
ok-first
ok-second
rate=blocked
ok-after-refill
concurrency=blocked
ok-hold
ok-after-release
~~~

Explanation:

1. `rateTask`'s bucket has capacity 2 tokens; the first two calls are admitted. The third occurs at the same virtual timestamp and is rejected.
2. Advancing the virtual clock by 500 million nanoseconds equals 0.5 seconds. At 2 tokens/second, the bucket gains one token; the next call is admitted.
3. `HeldTask` holds one call blocked on a pool thread. Once inside the method body, the proxy's single-slot semaphore is busy. The call from `main` is rejected for concurrency.
4. Releasing the latch lets the first call finish and `finally` frees the slot. The subsequent call succeeds.
5. If business code throws an exception, advice unwraps `InvocationTargetException` so callers see the real error; `finally` still releases the slot. A request rejected by rate limit after acquiring a slot also releases its slot exactly once.

**Limitations of this example:** This is an in-JVM proxy, protecting only calls **actually passing through the proxy**. Token bucket uses `double` and a `synchronized` lock, great for explaining the algorithm yet potentially creating contention under high thread counts. `Semaphore` is process-local; across multiple instances each instance gets its own quota. The program illustrates **synchronous** methods; for futures/streams, releasing permits when `method.invoke` returns is premature. These concerns must be addressed in real systems.

## 8. Synchronous calls, asynchronous calls, and permit lifecycles

### Synchronous

For synchronous calls, `try/finally` is standard and reliable:

~~~java
boolean acquired = semaphore.tryAcquire();
if (!acquired) {
    throw new CapacityExceeded();
}
try {
    return invokeOriginal();
} finally {
    semaphore.release();
}
~~~

This is **conceptual code** where `semaphore` and `invokeOriginal()` are supplied by the application. `finally` runs whether the method returns normally or throws. If using interruptible permit waits, preserve or handle interruption state per application contract.

### `CompletionStage` or future

A method may return a `CompletionStage<Result>` almost immediately while inner work runs for seconds. If execution advice releases the permit as soon as the stage returns, the system can accumulate **unbounded I/O-waiting tasks** despite a tiny semaphore. To cap **logical in-flight operations**, hold the slot until successful completion, exceptional completion, or cancellation per chosen semantics.

Conceptual design:

1. Acquire permit before calling the target method; reject if unavailable.
2. Call the target method once and obtain the stage.
3. If the synchronous invocation throws before returning a stage, release immediately and rethrow.
4. Attach a completion callback releasing once; if observation callbacks can fire redundantly or another cleanup path exists, guard with an at-most-once guard.
5. Ensure wrapper cancellation (if any) propagates per contract and never releases permits before the true terminal point.
6. Keep heavy callbacks off completion threads; distinguish expired deadlines from target tasks **actually having stopped**.

Conceptual example, **not a standalone program**:

~~~java
if (!semaphore.tryAcquire()) {
    throw new CapacityExceeded();
}

CompletionStage<Result> stage;
try {
    stage = invokeOriginalReturningStage();
} catch (Throwable original) {
    semaphore.release();
    throw original;
}

if (stage == null) {
    semaphore.release();
    throw new IllegalStateException("Unexpected null stage");
}

stage.whenComplete((result, error) -> semaphore.release());
return stage;
~~~

Here `semaphore`, `invokeOriginalReturningStage()`, `Result`, and exceptions are placeholders. The snippet shows only **holding the permit until stage completion**. Full implementations must handle callback registration failures, null-stage policies, cancellation/timeout details, and guaranteeing single release across multiple terminal paths. Notably, calling `cancel(true)` on a `CompletableFuture` does not ensure the background task stopped; you cannot claim underlying processing capacity is freed merely because the representative future became canceled.

### Stream or `Publisher`

A publisher can be subscribed to multiple times, emit many items, cancel mid-stream, or run indefinitely. Limiting **active subscriptions** differs from limiting **calls that construct a publisher**. To hold slots over subscription lifetimes, an aspect or decorator must hook `subscribe`, terminal signals `onComplete`/`onError`, and `cancel`, preserving `request(n)` and backpressure. Never subscribe additionally just to measure or claim a slot.

If a subscription never terminates or cancels, a slot can be held forever. Define maximum lifetimes, idle timeouts, and cleanup policies; observation timeouts do not by themselves prove the upstream source stopped emitting.

## 9. Rejection, waiting, and retry policies

### Fast rejection

When tokens or permits run out, throw a typed exception, return a domain “busy” result, or map to a protocol status code at system boundaries. Distinguish **rejection before business logic starts** from **errors during business execution**.

In HTTP APIs, rate-limit rejections typically map to `429 Too Many Requests`; temporary resource exhaustion may use a separate response policy per API design, such as `503 Service Unavailable`. Specific codes must align with the contract. Include `Retry-After` only when a reasonable wait estimate exists; never fabricate recovery timestamps when conditions depend on unpredictable load.

### Bounded waiting

A token bucket can calculate token wait times; semaphores offer `tryAcquire(timeout, unit)`. Waiting makes sense only when:

- Remaining request deadline is long enough and the client has not cancelled.
- Queues/waiting thread pools are **bounded**.
- Mechanisms exist to evict expired or client-cancelled requests from queues.
- Wait times and priority ordering are clearly defined.
- Full-system states do not trigger internal retry loops making every request wait longer.

Never use an unbounded queue to “smooth” rate limits: it inflates latency, consumes memory, and hides overload.

### Uncontrolled retries create traffic storms

If callers get rejected and immediately retry, the system sees **more attempts** than original requests. Clients should apply exponential backoff, jitter, deadlines, and attempt caps where permitted. Servers must decide whether retries spend fresh tokens or share the logical request's quota; both choices affect fairness and capacity.

An advice silently retrying the target operation can duplicate side effects (DB writes, payments, notifications). An advice solely meant for load limiting should usually **not re-invoke** business logic to “wait for a slot”.

## 10. Quota scope: global, grouped, or per customer?

Each limiter needs a **policy identity key**. Examples:

| Key | Goal | Concerns to verify |
| --- | --- | --- |
| Application-wide | Protect CPU/memory of one instance | Multiple instances can exceed aggregate quota |
| Per-operation | Protect one method or resource class | Nested pointcuts, multiple overloads |
| Per-client/API key | Fair quota across clients | Identity verification, key proliferation, churn |
| Per-tenant | Prevent one tenant from starving others | Shared account quotas, large buckets |
| Per-external dependency | Protect downstream capacity | Multiple operations sharing one real quota |
| By priority tier | Reserve capacity for critical requests | Starvation, dynamic priority shifts |

Never treat a raw IP as the sole trusted identifier across proxies/NAT or spoofable headers. Extract identity from authenticated sources, normalize keys, and bound stored buckets. Creating a bucket per user ID without eviction leaks memory; use TTLs, map size caps, eviction policies, and synchronized bucket creation.

A **per-tenant** quota does not automatically mean an instance-local limit. Across 5 instances each allowing 100 requests/s, balanced traffic lets the system accept nearly 500 requests/s rather than a global 100 requests/s quota.

## 11. Multiple instances and distributed coordination

To enforce shared limits across multiple JVMs/processes, quota state requires shared coordination or controlled budget allocation. Common approaches:

- **Atomic counters/token buckets in a shared data store:** check-and-deduct must be atomic; separate read→if→write races allow exceeding limits.
- **Per-instance budget leases:** lowers coordinator round-trip latency at the cost of imbalance, unused quota on lightly loaded nodes, or overshoot during redistribution.
- **Gateway/admission layer:** limits at the edge before entering apps; local concurrency limits may still be needed to protect internal pools.
- **Distributed semaphores or leases:** require renewal, expiration, dead-process handling, and preventing dual ownership when leases expire.

### Clocks and accuracy

Distributed token buckets or sliding windows must define a clock source; each instance's `System.nanoTime()` cannot be compared across processes. Coordinators may provide authoritative time or use skew-tolerant algorithms. Global fairness and strict caps generally trade off against latency, availability, and network cost.

### What if the coordinator fails?

An aspect can choose:

- **Fail-closed:** reject when quota decisions are unavailable; prevents overruns at the cost of service availability.
- **Monitored fail-open:** admit controlled traffic during coordinator outages, prioritizing availability while accepting overshoot risk.
- **Small local fallback budget:** temporary per-instance limit curbing bursts, requiring consistency rules once the coordinator recovers.

No single rule suits every system. Contractual commercial quotas, scarce physical resources, and anti-abuse limits require different guarantees. Document behavior for coordinator outages, connection timeouts, retries, and delayed events.

## 12. Lock management, contention, and advice overhead

Limiting policies are potential hotspots: every call sharing a key contends on quota state.

- `synchronized` around a token bucket guarantees in-JVM consistency yet can bottleneck when thousands of threads share one bucket.
- CAS/atomics reduce some contention, but must safely combine reading time, refilling, and deducting tokens; simply making a counter atomic does not remove multi-step races.
- `Semaphore` coordinates permits with contention costs; fairness settings change throughput.
- Too many per-key limiters bloat memory; too few force unrelated groups to share locks and quotas.
- Synchronous logging on rejection paths can bottleneck during traffic spikes or attacks.
- Measure lock/queue wait times separately from business duration to see if the limiter itself inflates latency.

Rough illustration: if advice adds 3 µs CPU per call at 100,000 calls/s, added CPU time is ~0.3 CPU-seconds/second, **excluding** cache contention, GC, logging, thread scheduling, or saturation effects. That is illustrative arithmetic, not a benchmark.

Run A/B measurements across load levels tracking p95/p99 latency, achieved throughput, CPU, allocation/GC, timeouts, queue depth, and rejection rates. Optimizing a limiter in ways that break quota accuracy is not an improvement.

## 13. Observing and evaluating policies

A helpful metric set:

| Metric | Meaning |
| --- | --- |
| `admission_attempts_total` | Calls reaching the limiter advice |
| `admission_allowed_total` | Calls permitted and started |
| `admission_rejected_total{reason="rate"}` | Calls rejected due to exhausted tokens |
| `admission_rejected_total{reason="concurrency"}` | Calls rejected due to exhausted slots |
| `admission_wait_seconds` | Wait-time distribution if waiting is enabled |
| `admission_in_flight` | Tasks currently holding permits |
| `admission_duration_seconds` | Execution duration per defined lifecycle |
| `admission_limiter_failures_total` | Failures in the limiter itself (coordinator, registry…) |
| `admission_active_keys` | Number of active buckets/keys stored |
| `admission_queue_depth` | Requests queued in bounded wait queues |

Pre-business rejections and business errors should carry **distinct** outcome labels. For example, quota rejection rate is `rejected / attempts` over an interval; business failure rate can be `business_failed / admitted_and_completed`. Do not fold admission rejections into the business-error denominator silently.

Overload rejections rising can indicate the limiter is actively protecting an otherwise healthy app; conversely, `admission_rejected_total = 0` proves nothing about capacity if a call path bypasses the pointcut.

Control cardinality: never put raw request IDs, unbounded user IDs, secret tokens, or stack traces into metric series labels. With many tenants, aggregate by quota tier or drill down via access-controlled logs/traces. Avoid logging every individual rejection during attacks; aggregated counters are far safer for resources.

## 14. Functional and edge-case testing

### Rate limiter tests

1. **Fresh bucket:** admits exactly `capacity` tokens, rejects the next request before refill.
2. **Controlled refill:** using a fake clock, 0.5 seconds at 2 tokens/s yields one additional token.
3. **Capacity cap:** prolonged idle never refills beyond bucket capacity.
4. **Boundaries:** exact window edges, fractional tokens, tiny deltas, stagnant or skewed clocks per implementation model.
5. **Single-bucket concurrency:** multiple threads calling `tryConsume` concurrently never spend the same token twice.
6. **Per-key isolation:** account A exhausting quota never drains account B under isolated policies.
7. **Retries:** retry attempts count per policy rather than silently bypassing quota.

### Concurrency limiter tests

1. Hold `N` unfinished calls, submit call `N+1`, verify rejection/waiting matches config.
2. Once a call completes, a new call acquires a permit.
3. When business logic throws, permit is released and original error propagates.
4. When rate policy rejects after acquiring a slot, the slot is released immediately.
5. Under timeouts, interrupts, and cancellations, ensure lifecycle-accurate cleanup with no double release.
6. Across many threads, never exceed `maxConcurrent` at any valid observation point; do not rely on `sleep` timing to induce flaky races.
7. For reentrant calls or nested pointcuts, test against self-deadlock and double counting; decide whether internal calls share permits.

### AOP and integration tests

- Verify pointcuts truly pass through proxy/weaving with no direct-call bypasses.
- Target executes once when admitted and zero times when rejected.
- Return values, exceptions, side effects, and context stay unaltered outside policy.
- Async tasks keep slots until terminal completion; never release early when returning a future.
- All queues, waiting threads, and rejection latencies stay within resource budgets.
- Multi-instance scaling preserves intended aggregate quota; test slow or unreachable coordinators.
- Under heavy load, confirm policies do not induce starvation, retry storms, or secondary logging failures.

### Load testing

Run explicit offered-load and duration scenarios: below rate threshold, near threshold, burst above capacity, slow tasks filling the semaphore, cancelled requests, business errors, and coordinator faults. Measure both **offered rate** and **completed rate**, because if load generators stall, the system looks healthy without actually being stressed to threshold.

Alongside throughput, monitor p95/p99 latency, wait time, accepted/rejected ratios, connection/thread counts, CPU, heap, queues, and downstream latency. Set pass criteria beforehand: e.g., at most three tasks using a capacity-3 resource, bounded queues, classified rejections, and no starvation of priority traffic.

## 15. Common misconceptions

**“Rate limit 100/s means at most 100 concurrent requests.”** False. Bursts or long execution times can push in-flight counts far higher; a separate concurrency limiter is needed.

**“A 10-slot semaphore means at most 10 requests per second.”** False. If each request finishes in 1 ms, 10 slots can cycle many waves per second; there is no start-rate cap.

**“`finally` is enough for any async method.”** Incorrect. `finally` runs when the method returns a future/publisher, potentially long before actual work finishes.

**“100 tokens/s per instance means 100 tokens/s system-wide.”** False with independent instances; coordinated quotas or distributed budgets are required.

**“Letting every request wait until runnable avoids rejections.”** Causes backlogs, deadline breaches, and OOM. Waiting must be bounded with cancellation policies.

**“Reject as few requests as possible.”** Admitting everything until resources collapse prevents protecting any work. Proactive admission control preserves service quality for admitted requests.

**“Turning off logging makes any policy fast enough.”** Not necessarily: locks, registries, key hashing, quota coordinators, serialization, or proxy dispatch can still bottleneck.

**“A very broad pointcut automatically protects the whole program.”** Can double-count, self-lock on reentrancy, or apply quotas to infrastructure code. Select business boundaries intentionally and verify call paths.

**“Token-exhaustion rejections are business-processing errors.”** Admission rejection occurs prior to business execution; track it separately from business exceptions.

## 16. Practical rollout workflow

1. **Identify the protected resource:** CPU, connections, remote API quota, tenant SLA, queue, or specific operation.
2. **Write the contract:** rate over time vs. in-flight cap; burst allowance; shared quota owners; how errors/cancellations count.
3. **Choose algorithm:** window, token bucket, scheduler, or semaphore based on workload and accuracy/fairness needs.
4. **Choose pointcut:** verify which calls truly hit policy; avoid double counting, bypasses, and recursion.
5. **Choose reject/wait mode:** fail-fast or bounded queue; define caller errors/timeouts/retries.
6. **Design slot lifecycle:** `finally` for sync; terminal signals for async; subscriptions for streams; handle cancellation.
7. **Design quota state:** per-instance, per-key, or distributed coordination, handling clocks and races.
8. **Measure & test:** boundary cases, parallel calls, load bursts, slow resources, timeouts, collector/coordinator errors, advice overhead.
9. **Roll out gradually:** start with conservative limits, monitor accepted/rejected counts, latency, and resource utilization; tune from observed metrics and service requirements.

## 17. Conclusion

Rate limiting and concurrency limiting address two distinct dimensions of overload. **Rate limiters** govern the start budget over time; **concurrency limiters** govern how much work is active simultaneously. AOP can enforce both at a shared boundary using around advice, provided the policy hits the right pointcuts, calls business logic at most once, preserves results/errors, and manages tokens/permits over the chosen lifecycle. For asynchronous tasks or multi-instance systems, lifecycle definitions and quota state matter far more than a standalone `tryAcquire()` statement. A safe design pairs bounded queues, explicit error policies, observability, and load tests proving real protection.