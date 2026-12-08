# Caching and Conditions Under Which a Call May Skip Original Execution in AOP

## 1. The central question

An aspect in Aspect-Oriented Programming (AOP) is often thought of as code running before or after a method: logging, timing, authorization checks. However, **around advice** has a more powerful capability: deciding **whether to proceed with invoking the target method at all**. With caching, if a suitable and still-valid result already exists, advice can return immediately **without executing the target method**.

For example, `catalog.findLabel("A")` takes time to read from a data source. An advice can store the result of the first call. On the next call, if all factors determining the result are unchanged and the entry remains valid, the advice returns the stored value. This is *short-circuiting* — branching to finish the call early.

~~~text
Caller
  |
  v
Around advice
  |
  +--> Check checks mandatory on every call
  |
  +--> Allowed to use cache?
  |       |
  |       +-- No: BYPASS -> proceed() -> return result
  |
  +--> Build key, read entry
          |
          +-- Valid HIT -> return cached result
          |                (target not invoked)
          |
          +-- MISS/stale -> proceed() -> target runs
                                      |
                                      +--> if result may be stored: put
                                      +--> return result
~~~

The crux is not merely “the data is already in a map,” but **whether skipping the original call still preserves the business contract**. Improper caching can bypass authorization checks, drop mandatory side effects, return stale or cross-tenant data, amplify asynchronous errors, and obscure aspect ordering.

## 2. At what level does AOP intercept a call?

Related concepts:

- **Join point:** a point that can be observed or intercepted, such as a method call/execution depending on tool capabilities.
- **Pointcut:** a rule selecting a set of join points.
- **Advice:** behavior executed at selected join points.
- **Around advice:** wraps invoking the target; can decide to call `proceed()`, return an alternative value, or throw an exception.
- **Proceed:** the operation continuing to subsequent advices or the target, depending on platform model and API.
- **Aspect ordering:** nesting order of multiple advices, affecting which branches run on a cache hit.

A *before advice* runs prior to the target but normally cannot replace the return value on its own. An *after returning advice* receives the result after the target has already run: it can store the result into cache, yet cannot save that execution. **Around advice** or an interceptor controlling invocation is the right place to **avoid calling** the target on a cache hit.

Illustrative pseudocode:

~~~text
around(invocation):
    if not eligible(invocation):
        return proceed()

    key = buildKey(invocation)
    entry = cache.find(key)

    if entry exists and entry is valid:
        return entry.value        # DO NOT call proceed

    result = proceed()            # Target executes on cache miss
    if mayStore(invocation, result):
        cache.put(key, result)
    return result
~~~

This is pseudocode, not a built-in Java API. Real policies must handle exceptions, nulls, stale states, permissions, concurrency, timeouts, and return types.

A short-circuit can also **skip advices located inside the caching advice**, because that branch never calls `proceed()`. Therefore, the ordering of caching relative to authorization, validation, transactions, auditing, tracing, and retries determines correctness.

## 3. Distinguishing *hit*, *miss*, and *bypass*

| Branch | Cause | Is target invoked? | Can a new result be stored? |
| --- | --- | --- | --- |
| **Hit** | Valid entry matching context and policy exists | **No** | Usually no; access metadata may update if policy allows |
| **Miss** | Call is cache-eligible but no usable entry exists | **Yes** | Yes if the result meets write criteria |
| **Stale** | Entry exists but expired or mismatched version/permissions | **Yes** or dedicated refresh policy | May replace with a valid entry |
| **Bypass** | Policy forbids using cache for this call | **Yes** | Depends on policy; usually do not write |
| **Rejected** | Invalid input, missing permissions, or call forbidden by policy | Not necessarily | No; may throw before target |

**Miss differs from bypass.** On a miss, the system tried the cache and found no usable entry. On a bypass, the system intentionally avoids reading cache, such as requesting realtime data or calls excluded from result reuse. Bypass still runs the target method, whereas only a valid hit is the standard branch permitted to skip target execution.

**Rejected is not a type of cache miss.** If the caller lacks access rights, neither return a cached value nor fall through to the target when policy requires blocking.

A valid cache hit must satisfy at least:

~~~text
selectedJoinPoint
AND mandatoryChecksPassed
AND requestEligibleForCache
AND stableCacheKeyAvailable
AND entryFound
AND entryNotExpired
AND versionMatches
AND contextAndPermissionsMatch
AND returnContractCompatible
~~~

Not every system needs to store all metadata on the entry, but the system must enforce every condition affecting correctness.

## 4. Which methods are suitable for caching?

Ideal candidates are computations whose output is determined by inputs and a clear data snapshot/version, with no side effects required per invocation. Examples:

- Looking up a product name by code and catalog version.
- Computing an expensive yet deterministic arithmetic result.
- Reading reference data with appropriate TTL/invalidation.
- Converting formats or parsing immutable data structures.
- Building a view by parameters + locale + defined permissions.

Methods that **should not be short-circuited by ordinary read caching** when running them *is* the business effect:

- `chargeCard(request)` executing payment.
- `reserveInventory(sku, amount)` decrementing stock.
- `sendEmail(message)` sending notifications.
- `incrementCounter()` generating sequence numbers or incrementing stats.
- `recordAccess()` writing mandatory per-call audits.
- `refreshLease()` extending state leases.
- `consumeOneTimeToken()` consuming a token.

A return value may look identical across two calls while the **observable contract differs** due to side effects. Skipping the target on a hit breaks behavior. For writes needing duplicate protection, use an **idempotency key + durable processing state** contract rather than conflating it with read-result caching.

### Time sensitivity and volatile data

Methods reading current time, random numbers, network state, live exchange rates, or rapidly changing source data may still be cached if the contract explicitly permits specific *staleness*, provided output-determining parameters enter the key or clear versions/TTLs apply. If the system promises strong consistency, an arbitrary TTL cannot satisfy that contract.

### Mandatory checks on every call

If permission checks live only inside the target method, a cache hit skipping the target also skips authorization. Place permission checks at a boundary that always executes, or design policy so hits can never expose unauthorized data. Including tenant/user ID in the key may be necessary, yet **does not replace checking that permissions are still valid**. The same applies to quotas, input validation, and mandatory auditing.

## 5. Java 17 example: a dynamic proxy that truly skips the target

The following program uses `java.lang.reflect.Proxy` to simulate around advice on calls through an interface. A custom annotation marks methods eligible for caching. Three branches are demonstrated: hit skipping the target, miss running the target then storing, and bypass always running the target.

**Note:** this single-threaded example intentionally uses a `HashMap` and plain counter so output is easy to verify. It does not provide TTL, persistence, thread safety, or distributed caching. Business results do not depend on the counter: invocation counts are printed via `[target]` lines solely to prove whether execution occurred. This lets cache hits preserve the result contract for the same `code` in the example.

Save file **`CachingAdviceDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

public class CachingAdviceDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface CacheableResult {}

    interface CatalogService {
        @CacheableResult
        String lookup(String code);
    }

    static final class CatalogServiceImpl implements CatalogService {
        private int calls;

        @Override
        public String lookup(String code) {
            calls++;
            System.out.println("[target] lookup " + code + ", call=" + calls);
            return "VALUE(" + code + ")";
        }

        int executions() {
            return calls;
        }
    }

    static Object proceed(
            Object target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException e) {
            throw e.getCause();
        }
    }

    static CatalogService withCachingAdvice(CatalogService target) {
        Map<String, Object> cache = new HashMap<>();

        return (CatalogService) Proxy.newProxyInstance(
                CatalogService.class.getClassLoader(),
                new Class<?>[] {CatalogService.class},
                (proxy, method, args) -> {
                    if (!method.isAnnotationPresent(CacheableResult.class)) {
                        return proceed(target, method, args);
                    }

                    String code = (String) args[0];
                    if (code == null || code.isBlank()) {
                        throw new IllegalArgumentException(
                                "code must not be blank");
                    }

                    if (code.startsWith("LIVE:")) {
                        System.out.println("[cache] bypass " + code);
                        return proceed(target, method, args);
                    }

                    String key = method.getName() + "|" + code;
                    if (cache.containsKey(key)) {
                        System.out.println("[cache] hit " + code);
                        return cache.get(key);
                    }

                    System.out.println("[cache] miss " + code);
                    Object result = proceed(target, method, args);
                    cache.put(key, result);
                    return result;
                });
    }

    public static void main(String[] args) {
        CatalogServiceImpl target = new CatalogServiceImpl();
        CatalogService service = withCachingAdvice(target);

        System.out.println("1=" + service.lookup("A"));
        System.out.println("2=" + service.lookup("A"));
        System.out.println("3=" + service.lookup("LIVE:X"));
        System.out.println("4=" + service.lookup("LIVE:X"));
        System.out.println("5=" + service.lookup("B"));
        System.out.println("[stats] target calls=" + target.executions());
    }
}
~~~

Run with JDK 17 or newer:

~~~bash
javac CachingAdviceDemo.java
java CachingAdviceDemo
~~~

Deterministic output:

~~~text
[cache] miss A
[target] lookup A, call=1
1=VALUE(A)
[cache] hit A
2=VALUE(A)
[cache] bypass LIVE:X
[target] lookup LIVE:X, call=2
3=VALUE(LIVE:X)
[cache] bypass LIVE:X
[target] lookup LIVE:X, call=3
4=VALUE(LIVE:X)
[cache] miss B
[target] lookup B, call=4
5=VALUE(B)
[stats] target calls=4
~~~

**Branch-by-branch explanation:**

1. `withCachingAdvice` returns a proxy implementing `CatalogService`. Only calls going through `service` are observed by the handler.
2. The handler reads `@CacheableResult` metadata on the interface method. That annotation is only a marker for the handler; **an annotation by itself cannot make caching run**.
3. First call `lookup("A")`: key is absent, advice calls `proceed`, target computes `VALUE(A)`, and it gets stored.
4. Second call `lookup("A")`: cache hit, handler returns `VALUE(A)`. The target does not run, so no new `[target]` line appears and the counter does not increment.
5. Both `lookup("LIVE:X")` calls enter the bypass branch: the handler **skips cache lookup** and always invokes the target, raising the counter to 2 and 3.
6. `lookup("B")` is another miss: the target runs a fourth time. Five proxy calls yet **only four target executions** — direct evidence of short-circuiting.
7. `proceed` unwraps `InvocationTargetException` to propagate the true error from the target. `cache.put` runs only after the target returns normally; thrown exceptions do not become success entries.
8. Input validation sits **before cache lookup**, so a blank-input call cannot receive a cached result and evade validation.

Limitations: the simple key contains only method name and `code` because the demo has one cached method. With overloads or multiple interfaces, full method/signature identity is required. Do not share `HashMap` across threads in production; add versioning, TTL, authorization context, capacity bounds, and invalidation as needed.

## 6. The cache key is the condition for a hit to be truly valid

A **hit** is valid only if the current call is allowed to share the same result as the prior call: same operation, arguments, security/tenant context, locale, version, or other factors capable of changing output. The demo key `method.getName() + "|" + code` **is only for one method and one fixed context**; it does not fit multi-tenant systems, overloads, or permission-dependent results.

For example, `quote(tenant, sku, currency, priceVersion)` needs an immutable tuple key with namespace and all relevant components. If two tenants have different prices yet share key `sku`, that is a **correctness bug and potential data leak**. Authorization must still be checked at the right boundary even with caching; TTL/invalidation must guarantee freshness.

Do not normalize inputs with `trim`/`lowercase` if the domain distinguishes those values. Never place tokens or raw sensitive data into cache keys/logs. For arrays and mutable objects, pick a stable canonical representation rather than relying on object identity or unstable hashes.

Multi-dimensional context key design, versioning, canonicalization, and partition testing are examined in detail in a dedicated lesson; here, an accurate key is the **precondition** permitting advice to short-circuit.

## 7. Read conditions and write conditions are not identical

A **read condition** is normally evaluated *before* `proceed` to decide whether to consult the cache. For example, read cache only for standard-mode requests, not when the user requests realtime.

A **write condition** is evaluated *after* obtaining the real result to decide whether to store an entry. For example, cache only a successful result within size limits from sufficiently stable data.

~~~text
if invalidRequest:
    rejectAccordingToContract

if mustBypassCache:
    return proceed()

key = buildKey()
entry = readValidEntry(key)

if entry found:
    return entry.value

result = proceed()

if mayCacheResult(result):
    store(key, result, ttl)

return result
~~~

“Allow cache read” may depend on input and context. “Allow cache write” may need to inspect output, error type, size, privacy policy, source version, and the outcome of related transactions.

Some outcomes require explicit policies:

- **`null`:** caches may need a dedicated sentinel, since “no entry” and “entry with null payload” differ. `ConcurrentHashMap` forbids null values.
- **Not found:** *negative caching* helps repeated queries, but needs TTL/invalidation when new data appears.
- **Error:** by default do not treat exceptions as success entries. A policy might cache certain deterministic errors, whereas transient network/timeout errors should normally not be held long.
- **Mutable value:** store an immutable snapshot or defensive copy if callers can mutate cached data.
- **Return object identity:** returning the same object instance breaks contracts promising a fresh object per call.

A faulty write condition can store a transient failure and serve it as a valid result for hours.

## 8. TTL, invalidation, and keeping data fresh

An entry valid when created can become wrong when source data changes. Lifecycle policies typically include:

- **TTL:** expires after a duration from write/refresh.
- **Time-to-idle:** expires when unaccessed for a configured interval.
- **Explicit invalidation:** removes or replaces entries on source-update events.
- **Versioned key:** switches to a new key version when data/logic changes.
- **Refresh-ahead:** reloads data prior to expiration.
- **Stale-while-revalidate:** intentionally serves slightly stale data briefly while refreshing in the background, if accepted by the API.

Long TTLs raise hit rates at the cost of stale latency; short TTLs increase loader traffic. If the contract demands strong consistency, an arbitrary TTL cannot replace proper versioning/invalidation.

An important race condition:

~~~text
A: begins loading data version V1
B: updates source to V2 then invalidates cache
A: finishes reading V1 and writes V1 back into cache
C: cache hit, receiving stale V1
~~~

Consider version checks, generation tokens, or conditional writes to stop stale loaders from repopulating entries after invalidation. Simply “having called invalidate” does not guarantee every subsequent request reads fresh data in a concurrent system.

## 9. Concurrency: cache stampede and single-flight

If many callers simultaneously miss on the same key, each may invoke the target:

~~~text
Caller A --- miss ---> expensive target
Caller B --- miss ---> expensive target
Caller C --- miss ---> expensive target
~~~

This phenomenon is a *cache stampede*. Mitigation strategies depend on infrastructure:

| Approach | Mechanism | Watch out for |
| --- | --- | --- |
| Per-key lock | One loader per key per instance | Deadlocks, timeouts, lock release |
| Single-flight | Callers sharing a key await one in-flight computation | Failure, cancellation, and ownership |
| Atomic compute | Synchronized entry creation via cache API | Keep loader short in critical section, avoid reentrancy |
| Early refresh | Refresh before expiration | Refresh overhead |
| TTL jitter | Spread expiration times | Does not eliminate concurrency completely |
| Distributed lock/coordinator | Coordinate across multiple instances | Network issues, lock TTL, partial failures |

`ConcurrentHashMap` guarantees safety for its documented operations, yet doing separate `get` then `put` steps still lets multiple threads observe a miss simultaneously. `computeIfAbsent` can help specific synchronous loaders; the computation callback must not violate constraints like recursively modifying the same map. For asynchronous computations, a dedicated in-flight cache model is needed.

If multiple callers share one in-flight `CompletableFuture`, one caller cancelling must not automatically cancel work serving other callers. Ownership rules for cancellation/timeouts must be explicit.

## 10. Caching for asynchronous methods

With `CompletionStage<T>` or `Future<T>`, a method may return a handle **before work finishes**. If caching advice stores the handle immediately upon method return:

~~~text
stage = proceed()  // just a handle
cache.put(key, stage)
return stage
~~~

then it cached a **representative handle**, not yet proof of a cached successful payload. This can be an intentional choice for sharing an in-flight computation (*single-flight*), provided you account for:

- The stage may fail, be cancelled, hang, or time out.
- Keeping a failed future cached forever causes new callers to receive the old error.
- Cancelling a shared handle may affect other callers.
- Completion callbacks may run on another thread, requiring thread safety and context propagation.
- Invalidation while a task is in flight could be overwritten by the stale loader.
- Swapping the returned handle can alter identity and cancellation/exception propagation.

Another approach is **caching only the payload after successful completion**. On a hit, advice can return an already-completed stage with the cached payload **if the contract permits**. Properly handle failure/cancel/timeout and stay non-blocking. Never call `join()` inside advice just to grab the concrete value if the API promises immediate return: that blocks the caller and risks contention/deadlock.

For lazy publishers or streams, returning a publisher does not necessarily trigger work. One publisher may have multiple subscribers; caching the publisher object does not mean caching all emitted items or terminal outcomes. To replay/share streams, define explicit policies for subscription, demand, backpressure, memory, errors, and cancellation. An aspect subscribing on its own to “fill the cache” can trigger extra work and alter caller behavior.

## 11. Aspect ordering: what else can caching skip?

Suppose authorization, metrics, and caching are present:

~~~text
Option A
authorization {
    metrics {
        cache {
            target
        }
    }
}

Option B
cache {
    authorization {
        metrics {
            target
        }
    }
}
~~~

**Option A:** every caller passes through authorization and metrics, even on cache hits. **Option B:** cache hits may skip inner authorization/metrics. If authorization is mandatory on every access, Option B violates policy.

Similarly:

- **Validation outside cache:** checks input every time; validation only inside target is skipped on hits.
- **Audit outside cache:** logs every read if required by contract; audit inside target logs only misses/bypasses.
- **Tracing/metrics outside cache:** observes both hits and misses; inside cache measures only target executions.
- **Retry outside or inside cache:** alters which attempts, errors, and cache loaders are retried; retrying a target with side effects needs its own policy.
- **Transaction outside cache:** a cache hit may open an unnecessary transaction; putting transaction inside cache lets hits skip opening a transaction.
- **Cache writing uncommitted results:** can expose unconfirmed state. Coordinate post-commit invalidation/refresh or appropriate consistency strategies when source data is transactional.

There is no universal aspect ordering for all systems. Determine which policies apply to **every call**, which apply only to **target execution**, and verify the actual nesting order of your AOP tool.

## 12. Dependence on platform capabilities

**Not every call path passes through advice.** Interception conditions vary by technique:

| Technique | Short-circuit capability | Typical limitations |
| --- | --- | --- |
| Manual decorator | Wrapper can return directly without calling original | Caller must use the wrapper |
| Interface-based dynamic proxy | Invocation handler can skip invoking target | Only methods/call paths going through proxy |
| Subclass-based proxy | Can override/intercept eligible methods | `final`, `private`, constructors, and visibility limit it |
| Bytecode weaving | Can alter behavior at supported join points | Requires proper weaving/pointcut config and bytecode access |
| Runtime instrumentation | Can intercept/skip when hooks support replacing return | Depends on runtime, classloader, module access, instrumentation |

**Self-invocation:** if a method in an implementation calls `this.otherMethod()`, that internal call may bypass the outer proxy, so cache advice on `otherMethod()` does not run. Weaving that intercepts execution join points can behave differently. Verify the actual tool and pointcuts rather than just reading annotations.

A short-circuit must return a value **compatible with the declared type and contract**. Never return `null` for primitives, never replace exceptions with arbitrary values, and never break identity/side-effect constraints. For `void` methods producing mandatory side effects, skipping the body is not a harmless cache optimization.

Pointcuts can also differ across call vs. execution, overloads, bridge/synthetic methods, constructors, and callbacks invoked by other runtimes. Base caching decisions on verified interception scope.

## 13. Observability and operations

A solid cache aspect should classify metrics:

| Metric | Interpretation |
| --- | --- |
| `cache.hit` | Returned valid entry, target did not run |
| `cache.miss` | Eligible call had to run target due to missing entry |
| `cache.bypass` | Skipped cache per policy and called target |
| `cache.stale` | Entry existed but failed freshness/version check |
| `cache.load_success` | Real loader completed successfully |
| `cache.load_failure` | Real loader failed |
| `cache.invalidation` | Entry removed because source data changed |
| `cache.eviction` | Entry removed due to capacity limits |
| `cache.inflight_shared` | Caller shared an in-flight computation under single-flight |

Hit rate is usually `hit / (hit + miss)` over eligible calls; bypasses can be reported separately to avoid misinterpreting cache efficiency. Separate **cache lookup latency**, **loader latency**, and **caller-perceived latency**. A fast cache hit that returns wrong permissions or unacceptable staleness is still a severe bug.

Operational limits: unbounded caches cause memory/GC growth; high-variance keys cause high cardinality; synchronized TTLs cause stampedes; distributed caches can disconnect; sensitive data can leak if the cache tier is unprotected. Define clear fallback when the cache is unavailable: some systems may *fail open* by calling the target; others must not because the cache enforces security or abuse protection.

## 14. Testing critical behaviors

| Scenario | Verification |
| --- | --- |
| First call with new key | Miss, target runs exactly once |
| Subsequent call, same key, valid entry | Hit, target does not run, correct result |
| Different input | Does not reuse wrong entry |
| Bypass | Always calls target, no “false hit” |
| Invalid input | Rejected before cache hit if contract requires |
| Entry TTL expired / version changed | Target re-runs or refreshes per policy |
| Tenant/permissions changed | Does not receive out-of-scope data |
| Exception from target | Propagates original cause, creates no success entry |
| Null/not-found | Policy distinguishes negative entry from miss |
| Mutable return | Caller cannot corrupt shared entry beyond contract |
| Concurrent misses on same key | Loader run count follows policy |
| Async failure/cancellation | Does not keep an exceptional/cancelled handle cached forever unintentionally |
| Invalidation while loader runs | Does not repopulate stale entry of wrong version |
| Self-invocation | Accurately accounts for proxy-bypassed calls |
| Caching + authorization/transaction | Ordering does not break checks/commits |
| Cache outage | Falls back per policy without leaking data |

In the Java example, `[stats] target calls=4` proves 5 proxy calls ran the target only 4 times. However, **correct return values and target call counts** are only the starting point; real deployments also require tests for freshness, concurrency, security, partial failures, and cache bounds.

## 15. Common design mistakes

1. Checking only `cache.containsKey(key)` without verifying TTL, version, and permissions.
2. Building keys from only a subset of arguments while output also depends on tenant, locale, or config.
3. Caching a side-effecting method and skipping mandatory business actions.
4. Putting authorization/validation inside the target while cache hits happen outside.
5. Assuming an annotation automatically brings interception and caching.
6. Misunderstanding proxy self-invocation and expecting hits/misses incorrectly.
7. Using thread-unsafe `HashMap` across concurrent threads.
8. Doing separate `get` then `put` and assuming concurrent loaders run only once.
9. Caching `null`, “not found”, and errors identically without a policy.
10. Retaining failed or cancelled futures forever as completed success cache entries.
11. Returning mutable cached objects that allow one caller to corrupt data for others.
12. Caching uncommitted data or invalidating before transaction completion without considering races.
13. Subscribing to a publisher yourself just to “cache results” and triggering side effects.
14. Optimizing for high hit rate without checking correctness and security.
15. Equating “cache hit skipping target” with write idempotency.

## 16. Caching advice design checklist

Before allowing around advice to skip target execution, answer:

1. Is returning the stored result **behaviorally equivalent** to executing the target per contract?
2. Does the AOP platform genuinely intercept the call and support returning without `proceed()`?
3. Which mandatory policies must execute **on every call**, including hits?
4. Which conditions determine hit/miss/bypass/rejected?
5. Does the cache key include all inputs, tenant, locale, version, mode, and output-dependent context?
6. Do TTL/invalidation/versioning satisfy promised freshness?
7. Which outcomes are cached: success, null, not-found, failure, in-flight future?
8. Is the return value mutable or identity-sensitive?
9. Are stampede, single-flight, timeout, and cancellation policies sound under concurrency?
10. Does caching alter semantics of transactions, retries, security, auditing, tracing, or metrics?
11. When the cache backend fails, should it call the target, return an error, or follow another policy?
12. Do tests verify **output**, **target execution count**, and **permissions/freshness**?

## 17. Conclusion

In AOP, **around advice** can skip target execution by returning a cached result instead of calling `proceed()`. The prerequisite is that the entry remains valid, the result matches the input/context, and skipping the target violates neither side effects nor per-call policies. Cache hit, miss, and bypass are distinct branches; only a valid hit is a normal short-circuit.

Safe usage requires understanding platform interception capabilities, designing keys and lifecycles properly, checking authorization before serving cache, coordinating aspect ordering, and handling concurrency and asynchronous states. Only then does caching advice optimize execution while preserving the business contract.