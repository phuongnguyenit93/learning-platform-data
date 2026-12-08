# Testing Overall Behavior Instead of Only Individual Advices

## 1. Problem: every advice works individually, yet the system still fails

In **Aspect-Oriented Programming (AOP)**, **pointcuts** select *join points* for interception and **advice** is additional behavior running at selected points. When multiple aspects coordinate on a single call, they form a composition that may include **authorization, caching, retry, tracing, auditing, metrics**, or exception handling.

Testing an `authorize()` function in isolation proves it can reject unauthorized users. Testing `cache()` in isolation proves it returns stored values. Testing `audit()` in isolation proves it logs the right event given a result. **None of those three tests proves the composed structure is safe**.

Consider two chains:

~~~text
CORRECT PER ILLUSTRATIVE POLICY:
Caller -> AUTH -> CACHE -> AUDIT -> BUSINESS

DANGEROUS IF CACHE RETURNS BEFORE PERMISSION CHECK:
Caller -> CACHE -> AUTH -> AUDIT -> BUSINESS
~~~

In the second chain, a **cache hit** can return directly to the caller **without passing through AUTH**. Every isolated unit test of `AUTH` and `CACHE` can still PASS, while the end-to-end contract fails.

Mindset of this lesson:

> The subject of testing is not only individual advices, but **the behavior of the entire call through the real interception path**, including application order, result/exception seen by caller, business execution counts, side effects, skipped paths, and error cases.

This topic sits in the context of **multi-aspect coordination**, not a call to abandon unit tests. Unit tests remain essential to isolate bugs within single components; **integration/behavior tests complement them** to prove components collaborate properly.

## 2. Distinguishing testing layers

| Test layer | What is verified | What remains unproven |
| --- | --- | --- |
| **Advice unit test** | Internal logic of one advice given mocked context/result | Is the advice actually invoked by the engine at real join points? |
| **Pointcut matching test** | Selector matches/rejects specific signatures accurately | Does the runtime call path pass through the proxy/weaver? |
| **AOP integration test** | Target + multiple advices + proxy/weaving + ordering and outcome | Does the full multi-service system with external dependencies behave like production? |
| **End-to-end/system test** | Complete workflow via a trusted entry point, side effects, and observed outputs | Harder to isolate bugs to individual advices |
| **Concurrency/stress test** | Stability under concurrent calls, retries, timeouts, and races | Does not replace semantic assertions per scenario |
| **Deployment/compatibility test** | Final artifact, agent, classloader, JVM flags, policy version | Does not prove all production business data cases |

An ideal test does not cram everything into one giant test case. Write **multiple independent cases**, each verifying one overall invariant, plus several end-to-end scenarios with realistic constraints.

### 2.1. Unit tests are important yet insufficient

For instance, unit-testing `AuditAdvice.afterReturning("receipt:A")` may pass. Yet in real execution:

- The interception point may **not match** the implementation method.
- Callers may hold the **raw target** instead of the proxy.
- The advice may sit **after a cache short-circuit**, never running on cache hits.
- Retry may trigger audit **per attempt** rather than once per request.
- An inner advice may transform the result before audit reads it.
- Another advice may throw after target returns, leaving caller with an error even though audit logged success.

Therefore test **through the real invocation path**, not just calling advice methods directly.

## 3. Write the “overall contract” before writing test cases

Before testing, state requirements as measurable sentences. For an order-processing service:

1. **Every unauthorized caller is rejected**, even when the cache already holds data.
2. **Each valid cache miss** calls target once, assuming no retry.
3. **A cache hit** returns the appropriate result without calling target again.
4. **Business exceptions** are never silently turned into success by an observation advice.
5. **Failed results are not cached** if that is the policy.
6. **Per-execution audit** runs only when target really executes; **per-request audit** may run even on cache hits—those are two distinct contracts.
7. **Event order** must match published precedence.
8. **Observation-only advices** must preserve results, exceptions, and target call counts.
9. **Unselected join points** suffer no aspect side effects.
10. **Deployment configuration** must actually activate the intended chain.

One test can assert **caller-received outcome**, **trace events**, and **business execution counter**. All three supply distinct evidence. Seeing the right result while target ran twice can still be a bug (e.g., charging twice). Seeing the right target call count while audit emitted two events can also be a bug.

### 3.1. Which unit is being counted?

Distinguish:

| Unit | Example |
| --- | --- |
| **Logical request** | One user order-processing request |
| **Method invocation** | One call crossing the API boundary |
| **Target execution** | One actual execution of the business method body |
| **Attempt** | One try inside retry |
| **Advice entry** | One entry into a specific handler/advice |
| **Event emission** | One audit/metric event emitted |
| **Event delivery** | One event arriving at consumer/sink |

`requestCount=1` does not imply `targetExecutionCount=1` with retry; `auditCount=1` does not imply `eventDeliveredCount=1` if a queue redelivers.

Name test variables after exact units: `businessCalls`, `attempts`, `auditEntries`, `logicalRequests`, avoiding vague `count`.

## 4. Most dangerous point: advice order changes semantics

Suppose two handlers are both right in isolation:

~~~text
AUTH:
  if actor unauthorized -> throw SecurityException
  if authorized -> proceed()

CACHE:
  cache hit -> return result immediately
  cache miss -> proceed() and store normal return result
~~~

Two ways to assemble the chain:

~~~text
Safe chain:
AUTH(
    CACHE(
        BUSINESS
    )
)

Unsafe chain:
CACHE(
    AUTH(
        BUSINESS
    )
)
~~~

With an existing cache hit, in the unsafe chain `CACHE` can return without calling `AUTH`. This is a **composition security flaw**, not a bug inside either handler function.

### 4.1. Tests must establish appropriate pre-state

A test case that only sends uncached requests walks through `CACHE miss → AUTH`, making both orders look safe. To expose the flaw:

1. Use an authorized actor to populate the cache entry.
2. Resend the same resource ID with an unauthorized actor.
3. Assert the second request is rejected **even though the cache already holds a value**.
4. Count target executions and audit events to verify where cache short-circuited.

This is an example of a **state-dependent integration test**: pre-test state is a mandatory part of the specification.

### 4.2. Can cache outside authorization ever be safe?

Possibly in certain systems, if the cache boundary **already enforces equivalent protection**, cache keys include principal/permission scope, or callers cannot access unauthorized resources through that entry point. Never assume safety merely because “cache hits are fast”. Every design must prove its **authorization invariant** via tests, covering permission changes, expiration, key collisions, invalidation, and multi-tenancy.

In the demo, `AUTH` wraps `CACHE` to make the guarantee “every request passes authorization before being served” clear.

## 5. Nested around advices: assert both entry and unwinding

A normal chain `A(B(C(target)))` runs:

~~~text
A.enter
B.enter
C.enter
TARGET
C.returning
B.returning
A.returning
CALLER
~~~

This is the **event order** assuming each layer calls `proceed()` once and target returns normally. Inner layers complete before outer layers because outer layers await `proceed`.

When an exception occurs:

~~~text
A.enter
B.enter
C.enter
TARGET throws
C.throwing
C.finally
B.throwing
B.finally
A.throwing
A.finally
CALLER sees original exception
~~~

This is a conceptual diagram; which events actually appear depends on code and advice kinds. For instance, `after-returning` does not run on exceptional completion, whereas `finally` runs upon leaving scope under standard Java semantics.

**Proper tests must assert both order and outcome type**. Never assert just “events A and B are present” because two right events in the wrong order can break security, caching, result transformation, or transactions.

### 5.1. Asserting event lists

A convenient approach in single-threaded tests is recording events into `List<String> events` and comparing against an expected list:

~~~text
expected = [
  "AUTH allow alice",
  "CACHE miss O1",
  "AUDIT before O1",
  "BUSINESS O1",
  "AUDIT success O1"
]
~~~

Never assert only `events.size()==5`; a broken chain can still emit 5 events with wrong ordering or wrong event kinds. In concurrent environments, attach invocation/correlation IDs so you do not demand a strict global order across **all system-wide requests**.

## 6. Return values and exceptions: preserving the caller contract

Situations easily overlooked:

- **Reference return `null`:** a method can complete normally returning `null`. Never automatically treat it as exceptional completion.
- **`void`:** has no business result object yet can still complete normally.
- **Primitive `int`/`boolean`:** if an around adapter returns an incompatible `null`, unboxing fails.
- **`Optional.empty()`:** an empty container object, not a missing normal return.
- **`Result.failure(...)`:** can be a normal Java return representing a domain failure.
- **Target exception:** observation advices must not replace it with a new error unless explicitly contracted.
- **Advice exception:** target may have succeeded while caller receives an audit/metrics error; identify the source.
- **Fallback:** an inner advice catches an error and returns a valid result, making outer advices see **normal completion**.

Thus test cases must assert **exception type and message** when required by contract, rather than vague `assertThrows(Exception.class)`. For intentional error handling, assert the translation policy and verify which boundary receives fallbacks.

### 6.1. Non-commutative result transformations

Suppose `Normalize` and `Encode` are both around advices. The result of:

~~~text
Encode(Normalize(result))
~~~

does not necessarily match:

~~~text
Normalize(Encode(result))
~~~

Tests must therefore verify **the final value seen by the caller**, not only each transform function individually. With mutable objects, an advice returning the same reference while mutating fields is still modifying state.

## 7. Cache, retry, and short-circuiting: counting executions accurately

### 7.1. Cache hit

A cache hit may not call `proceed` into inner layers; tests must assert:

- Correct result returned.
- Advices **outside cache** can still run.
- Advices **inside cache** do not run when short-circuited.
- Target execution count does not increase.
- No mandatory policy is unintentionally skipped.

An assertion like “target was called at least once” is too weak; on a second cache-hit call, the expectation is usually **no increment**.

### 7.2. Retry

With a two-attempt retry:

~~~text
Outer timing entry: 1
Inner target executions: 2
Inner audit entries: possibly 2
Outer timing completion: 1
~~~

This is not necessarily double weaving. Tests need to check **retry policy**, which error types trigger retry, max attempts, backoff, and whether side effects are idempotent.

Never test retry assuming every exception is retried: a `SecurityException` from denied access should generally not be retried multiple times. Add a test **denial does not retry**.

### 7.3. Multiple proceeds

In an around advice, calling `proceed()` twice causes target to run twice. Unless it is intentional retry/fan-out, this is a dangerous bug for operations with side effects.

Tests must not assert only final output; assert **businessCalls** and measurable side effects. If a transaction creates two rows and returns the same result, checking only the return value misses the bug.

### 7.4. Per-attempt audit vs per-request audit

If audit must emit one event per **request**, test both cache hits and retries. If audit must record **every target execution**, tests may expect events matching attempt count. Before asserting “audit appears exactly once”, define the unit being measured.

## 8. Standalone Java 17 example with automated assertions

The following program constructs an interceptor chain in plain Java, **without using a specific AOP framework and without claiming to be bytecode weaving**. It validates a multi-aspect coordination scenario:

- `authorization`: only actor `alice` is allowed.
- `caching`: caches by `orderId`, storing only normal return results.
- `auditing`: records before/success/failure for calls passing through it.
- `business`: executes core logic with an independent call counter and exception branch.
- `run()`: builds the chain in **outer → inner** order by iterating the list from the end.
- `expectEvents`: compares the entire event sequence **in exact order**, not only count.

Test cases include **authorized cache miss**, **authorized cache hit**, **unauthorized cache hit rejected**, **business exception not cached**, and a test **intentionally wiring an unsafe order to expose the vulnerability**. The unsafe test serves as a control check in an isolated environment, **not a recommended production design**.

Create the file `AopIntegrationTestDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class AopIntegrationTestDemo {
    record Request(String actor, String orderId) {}

    @FunctionalInterface
    interface Proceed {
        String call() throws Exception;
    }

    @FunctionalInterface
    interface Around {
        String apply(Request request, Proceed next) throws Exception;
    }

    @FunctionalInterface
    interface Business {
        String execute(Request request) throws Exception;
    }

    static final class Harness {
        final List<String> events = new ArrayList<>();
        final Map<String, String> cache = new HashMap<>();
        int businessCalls;

        final Around authorization = (req, next) -> {
            if (!"alice".equals(req.actor())) {
                events.add("AUTH deny " + req.actor());
                throw new SecurityException("access denied");
            }
            events.add("AUTH allow " + req.actor());
            return next.call();
        };

        final Around caching = (req, next) -> {
            String cached = cache.get(req.orderId());
            if (cached != null) {
                events.add("CACHE hit " + req.orderId());
                return cached;
            }
            events.add("CACHE miss " + req.orderId());
            String result = next.call();
            cache.put(req.orderId(), result);
            return result;
        };

        final Around auditing = (req, next) -> {
            events.add("AUDIT before " + req.orderId());
            try {
                String result = next.call();
                events.add("AUDIT success " + req.orderId());
                return result;
            } catch (Exception ex) {
                events.add("AUDIT failure " + ex.getClass().getSimpleName());
                throw ex;
            }
        };

        final Business business = req -> {
            businessCalls++;
            events.add("BUSINESS " + req.orderId());
            if ("bad".equals(req.orderId())) {
                throw new IllegalStateException("storage unavailable");
            }
            return "receipt:" + req.orderId();
        };

        String run(Request request, List<Around> outsideToInside)
                throws Exception {
            Proceed chain = () -> business.execute(request);
            for (int i = outsideToInside.size() - 1; i >= 0; i--) {
                Around layer = outsideToInside.get(i);
                Proceed inside = chain;
                chain = () -> layer.apply(request, inside);
            }
            return chain.call();
        }

        void expectEvents(String label, String... expected) {
            List<String> want = List.of(expected);
            if (!events.equals(want)) {
                throw new AssertionError(label + " expected " + want
                        + " but was " + events);
            }
            events.clear();
            System.out.println("PASS " + label);
        }
    }

    static void equal(Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError("expected=" + expected + ", actual=" + actual);
        }
    }

    public static void main(String[] args) throws Exception {
        Harness h = new Harness();
        List<Around> safe = List.of(h.authorization, h.caching, h.auditing);
        Request aliceA = new Request("alice", "O1");

        equal("receipt:O1", h.run(aliceA, safe));
        h.expectEvents("authorized miss",
                "AUTH allow alice", "CACHE miss O1", "AUDIT before O1",
                "BUSINESS O1", "AUDIT success O1");
        equal(1, h.businessCalls);

        equal("receipt:O1", h.run(aliceA, safe));
        h.expectEvents("authorized hit", "AUTH allow alice", "CACHE hit O1");
        equal(1, h.businessCalls);

        try {
            h.run(new Request("blocked", "O1"), safe);
            throw new AssertionError("expected SecurityException");
        } catch (SecurityException ex) {
            equal("access denied", ex.getMessage());
        }
        h.expectEvents("unauthorized blocked", "AUTH deny blocked");
        equal(1, h.businessCalls);

        for (int attempt = 0; attempt < 2; attempt++) {
            try {
                h.run(new Request("alice", "bad"), safe);
                throw new AssertionError("expected IllegalStateException");
            } catch (IllegalStateException ex) {
                equal("storage unavailable", ex.getMessage());
            }
            h.expectEvents("failure attempt " + (attempt + 1),
                    "AUTH allow alice", "CACHE miss bad",
                    "AUDIT before bad", "BUSINESS bad",
                    "AUDIT failure IllegalStateException");
        }
        equal(false, h.cache.containsKey("bad"));
        equal(3, h.businessCalls);

        List<Around> unsafe = List.of(h.caching, h.authorization, h.auditing);
        equal("receipt:O1", h.run(new Request("blocked", "O1"), unsafe));
        h.expectEvents("unsafe ordering exposed", "CACHE hit O1");
        equal(3, h.businessCalls);
        System.out.println("FINAL businessCalls=3 cachedOrders=" + h.cache.size());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 AopIntegrationTestDemo.java
java AopIntegrationTestDemo
~~~

Exact output verified by running:

~~~text
PASS authorized miss
PASS authorized hit
PASS unauthorized blocked
PASS failure attempt 1
PASS failure attempt 2
PASS unsafe ordering exposed
FINAL businessCalls=3 cachedOrders=1
~~~

### 8.1. Why is `authorized miss` an integration test?

The first case does not test just one advice. It runs the entire `AUTH → CACHE → AUDIT → BUSINESS` chain and simultaneously asserts:

- Valid actor is permitted.
- Cache lacks the entry, so it misses.
- Audit before runs **before** business.
- Business runs once.
- Audit success runs **after** business.
- Caller receives `receipt:O1`.

All events must appear in exact order. If `audit` is wired in the wrong position, caller output might match while the event list differs and the test fails.

### 8.2. `authorized hit` protects real execution counts

The second case resends the same `O1`, expecting:

~~~text
AUTH allow alice
CACHE hit O1
~~~

There is no `AUDIT before` or `BUSINESS` because audit sits **inside cache**. `businessCalls` remains `1`. This matches the demo's policy: audit is **per-target-execution**, not auditing every API request.

If policy requires auditing every caller request for data, change audit's placement/design and **update expected events accordingly**; never evaluate old logic against a new contract.

### 8.3. `unauthorized blocked` even when cache already holds the value

The third case sends `actor="blocked"` and the same `orderId="O1"`. Since `AUTH` sits outside cache, the call is rejected immediately. The test verifies the exact `SecurityException`, exact message, only `AUTH deny blocked`, and zero `CACHE hit`, `AUDIT`, or `BUSINESS`.

This is an **end-to-end security contract**, impossible to prove solely by unit-testing `authorization` with a mocked `next`.

### 8.4. Two `bad` calls remain cache misses

Target `business` with `orderId="bad"` throws `IllegalStateException`. `AUDIT` logs failure and rethrows; `CACHE` receives no normal result to `put`. Therefore trying `bad` a second time is still a **CACHE miss**, and `businessCalls` rises from `1` to `3` across the two attempts.

What is tested here is **two independent calls** with the same failing input; this is **not** an automatic retry advice. If an application uses around retry, test attempt count, backoff, and retryable error kinds separately.

### 8.5. `unsafe ordering exposed` intentionally confirms a design bug

The last case flips the order to:

~~~text
CACHE -> AUTH -> AUDIT -> BUSINESS
~~~

Since cache already holds `O1` from earlier requests, actor `blocked` immediately receives `receipt:O1` while `AUTH` **is never called**. The test explicitly verifies the broken state to show **advice order is a functional requirement**, not merely a logging preference.

This is a **negative demonstration** in the curriculum. In a real system, “unauthorized actor received receipt” must make the security test **FAIL** and block the deployment pipeline rather than being accepted behavior.

### 8.6. Limitations to understand

- `HashMap`, `ArrayList`, and `int businessCalls` are used in a **single-threaded test**. They are not thread-safe; never copy them into shared handlers for multi-threaded production.
- `authorization` checks `actor` against a fixed string for reproducibility. Real systems need trustworthy principal/permission policies; never trust a caller-supplied actor name directly to protect resources.
- `cache` only demonstrates non-null results and a simple cache key. For multi-tenant data, access rights and cache keys must be designed carefully.
- `run()` builds the chain with Java closures. It **does not perform bytecode weaving**, has no general pointcut language, and does not prove a real AOP engine intercepted the target.
- There is no real retry advice or persistence; every event and state stays in test memory.
- The unsafe test runs only in an isolated context with mock data to demonstrate the consequences of a misordered chain.

## 9. Testing matching points, non-matching points, and bypass paths

An AOP integration test must confirm **advice runs when expected** and **does not run when unselected**.

Examples:

| Situation | Assertion target |
| --- | --- |
| Public method with selected marker | Advice runs exactly once |
| Method without marker | Zero events from that advice |
| Overload with different signature | Not falsely matched when pointcut requires specific signature |
| Method returning `void` | Advice observes normal completion without requiring a result object |
| Method throwing exception | Advice follows exceptional branch; caller receives error per contract |
| Caller goes through proxy | Handler is triggered |
| Caller holds raw target | Confirm presence/absence of interception per real mechanism |
| Internal `this.method()` | Check self-invocation behavior of the specific proxy/weaving model |
| Class in another module | Check whether weaving/classloader scope includes it |
| Bridge/synthetic method | Do not count unintended duplicate logical events |
| Final/private/static/constructor | Test only points actually supported by the engine |

**Never assume a validly parsed pointcut means advice runs.** The pointcut may not match, the target may lie outside weaving scope, proxies may be bypassed, or the class may load before the transformer.

### 9.1. Proxy coverage differs from code transformation coverage

A typical JDK interface proxy receives calls **through the proxy interface**. Calling the target directly or internally via `this.method()` can bypass the wrapper. An engine weaving method execution into bytecode can observe those paths if the class and join point are supported and instrumented.

Therefore, integration tests must simulate **the exact real caller path**; calling advice methods directly to test logic does not prove coverage.

### 9.2. Negative assertions are vital for security

If a method must never bypass authorization, do not only assert that authorized requests work. Assert **all unauthorized paths are blocked**, including cache hits, callbacks, direct target calls where exposed by APIs, and alternative object instantiation paths.

If AOP is a mandatory protection layer yet uncontrollable bypass paths exist, strengthen enforcement at another trusted boundary rather than relying on one unit test result.

## 10. Comprehensive multi-aspect test scenarios

Below is a suggested matrix. You do not need to cram everything into one test; pick small cases verifying coordination invariants.

| Case | Setup | Overall assertions |
| --- | --- | --- |
| 1. Authorized cache miss | Empty cache | Auth before cache, target=1, audit right, return right |
| 2. Authorized cache hit | Warm cache | Auth still runs, target does not increment, result right |
| 3. Unauthorized cache hit | Cache warmed by valid actor | Deny, no leaked result, target untouched |
| 4. Business exception | Target throws | Original error propagated, audit failure, not cached |
| 5. Retry allowed | Transient error for fixed attempts | Target count and per-attempt audit right |
| 6. Retry forbidden | Security/validation failure | Forbidden errors are not retried |
| 7. Around short-circuit | Cache hit or deny | Inner layers skipped, outer layers still run per contract |
| 8. Two result transforms | Target returns known value | Caller sees right composition order |
| 9. After callback failure | Audit sink throws | Caller outcome follows defined fail-open/fail-closed |
| 10. Nested business call | Method A calls B | Separate invocation IDs, not confused with advice nesting |
| 11. Direct target call | Controlled proxy bypass | Coverage gap surfaced, not assumed advised |
| 12. Double instrumentation | Proxy and woven advice share policy | Count events to catch unintended duplicates |
| 13. Asynchronous success | Future pending then completed | Distinguish method return from task completion |
| 14. Asynchronous failure | Future completes exceptionally | Completion event and error match policy |
| 15. Concurrent cache miss | Multiple requests for one key | No race/bypass, business calls match cache contract |
| 16. Dynamic config change | Toggle an advice | Transition within defined bounds |
| 17. Deployment change | Different agent/classloader | Right join points, right precedence on final artifact |

Expected counts should be **parameterized by policy**—for example, “cache stampede may execute multiple times for simplicity” vs “single-flight executes once per key”.

## 11. Test doubles vs real tests: where to use fakes?

A **fake target** or **spy** produces predictable outcomes:

- Returns `"ok"` to test after-returning.
- Throws `IllegalArgumentException` to test after-throwing.
- Tracks execution count to distinguish duplicate advice from duplicate business calls.
- Returns a pending `CompletableFuture` to test lifecycle.
- Records an event trace to verify ordering.

However, a spy **replacing the entire weaver/proxy by invoking advice manually** skips the most critical question: is advice truly installed at the join point?

A balanced approach:

1. Use a **business fake** to isolate AOP logic.
2. Invoke calls **through the exact proxy or woven artifact that will be used**.
3. Assert fake target execution count + advice events + caller outcome.
4. Include some tests with **real implementations and key dependencies**, especially where transactions, caching state, or external side effects exist.

Never mock all interceptors simultaneously in an integration test and claim you tested their coordination.

### 11.1. Testing results/exceptions without spy distortion

If a spy returns `null` for a method declared returning a primitive, the proxy adapter can fail in ways absent from real business code. Fakes must uphold return-type and exception contracts. If testing such an edge case intentionally, name the test **invalid contract**, not as a normal-path simulation.

## 12. Test state and independence

Caches, registries, static aspect state, or thread-local context can persist across tests. If test cases depend on accidental execution order, a green run does not prove correctness.

Good practices:

- Each test builds its own target/chain/config and sets up required cache state.
- When testing cache hits, **explicitly warm the cache** within the test or a clear fixture.
- Reset counters, event lists, and subscriptions at the end of each case.
- Never share mutable singletons across parallel tests without isolation.
- Never rely on `Thread.sleep(20)` to prove async events completed.
- Use test synchronization with deadlines and clear failure assertions when needed.
- Document configuration inputs affecting precedence and pointcuts.
- With randomized/property tests, keep seeds to reproduce failures.

In the Java example, `Harness` intentionally preserves state across one test session and calls `events.clear()` after each assertion. In real test suites, split into separate fixtures to avoid test order dependencies, **except when explicitly testing a warm-cache-then-deny sequence**.

## 13. Concurrency and reentrancy correctness

Single-threaded unit tests of `AuditAdvice` do not prove behavior when requests interleave.

Issues to check:

### 13.1. Shared mutable advice state

A singleton-like aspect storing `startedAt` in a shared field can be overwritten by two invocations. For timing advice:

~~~java
long started = System.nanoTime();
try {
    return next.proceed();
} finally {
    metrics.observe(System.nanoTime() - started);
}
~~~

This is **non-standalone Java pseudocode** (`next` and `metrics` belong to test/app infrastructure). Local variable `started` isolates per invocation; no mutable singleton field is needed.

Test: two concurrent calls forced to interleave via a barrier, asserting each duration corresponds to its own invocation rather than merely asserting “a metric exists”.

### 13.2. Cache stampede

Two threads requesting an uncached key simultaneously may both see misses and call target twice. That may be acceptable behavior or violate a single-flight contract. If policy mandates one execution, tests must assert **maximum execution count**, not just final cached value.

### 13.3. Retry plus timeout

A timeout outside retry differs from a per-attempt timeout. Assert time/attempt limits against the real structure, avoiding brittle clock-sensitive tests. Use a fake clock or controlled scheduler if supported by the architecture.

### 13.4. Reentrancy and `ThreadLocal`

An advice can be entered nested on the same thread due to recursion or callbacks. Shared state must distinguish invocation depth. With `ThreadLocal`, restore/remove in `finally` so thread pools do not retain a prior request's context.

### 13.5. Races when toggling interceptors

When runtime configuration changes, an in-flight invocation may continue using the policy read at start. Tests must define the **linearization point** or expected consistency level rather than assuming all in-flight calls switch instantaneously.

## 14. Async: method completion is not task completion

A method:

~~~java
CompletableFuture<String> loadAsync() {
    return new CompletableFuture<>();
}
~~~

returns **a Future object** whose work may still be pending. After the method call returns, an after-returning advice may run even though the task has not finished.

If auditing cares about **task** outcome, hook completion/cancellation:

~~~java
CompletableFuture<String> future = startAsync();
future.whenComplete((value, error) -> {
    if (error == null) recordSuccess(value);
    else recordFailure(error);
});
~~~

Both snippets above are **illustrative, not standalone programs**, since `startAsync` and `record...` need definitions.

In integration tests:

1. Create an incomplete Future.
2. Call the API, assert the **method-return event** occurred while the **task-completion event** has not yet occurred.
3. Complete the Future with a value, assert completion succeeded per policy.
4. Create a new Future and complete exceptionally, assert the right error type.
5. Test cancellation, timeout, and callback errors if required by contract.
6. If context crosses threads, verify correlation IDs/permissions are not lost.

Never call `join()` directly inside after-returning to turn an async API synchronous merely for test convenience.

## 15. Side effects, transactions, and idempotency

When business operations have real side effects, return values alone are rarely sufficient evidence.

An around retry can execute DB writes twice. Wrapping retry differently relative to transaction advice can change transaction counts or rollback scope. Auditing inside retry can record events per attempt.

Checks to include:

- Actual number of rows or domain aggregates created.
- Zero double-commits when operations must be business-level exactly-once.
- On error, are side effects rolled back/compensated per contract?
- Do audit events represent committed domain events or uncommitted attempts?
- Are external calls duplicated during retries?
- Is cache invalidated properly after successful writes?
- Can an advice error block transaction completion?
- Are partial-success cases represented transparently?

**You cannot infer exactly-once business semantics simply because an advice ran once.** A message queue can redeliver, a network client can retry, or target itself can call external services multiple times. End-to-end tests must choose a sufficiently wide boundary per real requirements.

## 16. Metamorphic testing: vary one factor, preserve invariants

A useful technique is **metamorphic testing**: construct pairs or suites differing in one aspect and assert properties that must remain invariant.

### Example 1 — toggling an observer

If a metrics advice is observation-only, enabling or disabling it must leave `businessCalls`, return values, exceptions, and business side effects unchanged. Only metrics output may differ.

### Example 2 — with/without cache

Two valid calls to the same resource must return semantically identical results; with cache active, target execution counts may decrease. Authorization must remain right in both modes.

### Example 3 — intentionally changing precedence

With AUTH outside CACHE vs CACHE outside AUTH, a denial test after cache warm-up must yield different outcomes if the chain is wrong. This tests **ordering policy**.

### Example 4 — varying exception type

Throw `IllegalArgumentException` vs `IllegalStateException` from a fake target to verify retry advice retries only permitted errors and preserves non-retryable ones.

### Example 5 — varying join point

Call a matched method vs an unmatched overload to ensure no over-broad matching.

### Example 6 — varying thread/scheduler

A workflow running the same data under two interleavings must never mix contexts or return another user's data.

This technique catches interactions hard to specify with rigid expected stdout, yet **does not eliminate** testing exact outputs on core cases.

## 17. Testing real AOP architectures: proxies, weaving, and deployment

The Java example in Section 8 builds only a Java chain. With a real AOP technology, add deployment-structure tests:

| Model | What must be verified |
| --- | --- |
| **Interface proxy** | Caller receives proxy, never unintentionally holding raw target |
| **Subclass proxy** | Methods can be overridden; final/private are not misunderstood |
| **Compile-time weaving** | Final artifact is the woven artifact; tests run on that artifact |
| **Binary weaving** | Raw and woven outputs are not mixed; no unintended repeated weaving |
| **Load-time weaving** | Transformer/agent activates before target classes are defined |
| **Retransformation** | Supported by runtime/agent and changes stay within valid limits |
| **Multiple classloaders** | Tested class belongs to the right defining loader |
| **Multiple matching aspects** | Precedence and advice counts match contract |
| **Per-environment config** | Agent, JVM flags, policy version, and wiring match release |

A woven build artifact tested against raw classes yields results unrepresentative of production. A handler unit test calling `new Handler().invoke(...)` also fails to verify the real proxy handed to callers.

### 17.1. A “sentinel join point” test

Design a distinct, low-side-effect method matched by the real pointcut. In release integration tests, invoke via the real path and assert the advice marker runs once. Sentinel tests catch disabled agents, unregistered proxies, or missing policies.

However, one sentinel does not prove **all** join points are right. Add tests per pointcut group and negative coverage cases.

## 18. Observing failures and managing test diagnostics

When a test case fails, error messages should answer:

- **Which call?** Method/signature, mock principal, test resource ID.
- **What was expected?** Result/exception, events, and counters.
- **What actually happened?** Diff of event list, counts, and outcome.
- **Which aspects ran?** Identity and outer/inner positions.
- **Which join point?** Call/execution if distinguished by the tool.
- **Which artifact/config?** Build hash, policy version, agent/proxy settings.
- **Any async/concurrency?** Non-sensitive invocation ID, thread/task ID.

Never log real tokens, passwords, payment details, or full customer payloads to debug AOP. For logs/metrics, bound label sets to prevent unbounded cardinality growth.

### 18.1. Recording events reliably

A synchronous event list in a single-threaded test is very helpful. In production, however, logging can be async, batched, or shipped through queues. If a test wants to verify **advice entry count**, measure at advice entry rather than merely counting sink log lines, avoiding confusion with retries/redeliveries.

### 18.2. Diagnosing flaky ordering

If a test intermittently fails because event order shifts, there are two possibilities: order must be guaranteed yet the implementation has a race, or the test is enforcing an order not belonging to the contract. Verify before “fixing” by increasing timeouts or disabling parallel runs.

## 19. An applicable multi-aspect testing workflow

**Step 1 — Draw the real chain diagram:** explicitly show outer→inner, where short-circuiting, retries, or result transforms can occur.

**Step 2 — Write caller-level invariants:** who gets access, valid results, exceptions, side-effect counts, and final state.

**Step 3 — Distinguish event units:** per-request, per-attempt, per-execution, per-task-completion.

**Step 4 — Choose the test subject:** controllable fake target while invocations pass through the exact AOP mechanism under test.

**Step 5 — Create normal-path cases:** target returns successfully; assert precedence, result, and counts.

**Step 6 — Create exceptional-path cases:** target throws, advice throws, fallback, cleanup/`finally` if applicable.

**Step 7 — Create short-circuit cases:** cache hit, deny, circuit breaker; assert whether inner layers run per contract.

**Step 8 — Create repeated-execution cases:** retry, nested calls, recursion; count target and advice entries separately.

**Step 9 — Negative pointcut/coverage tests:** non-matching methods, raw target calls, self-invocation, overloads, classloaders.

**Step 10 — Concurrency/async tests as needed:** state isolation, lifecycle, timeouts, cancellation, and context propagation.

**Step 11 — Test the final artifact:** same code, policy, weaver/proxy registration, and JVM flags as release.

**Step 12 — Produce readable failure reports:** expected/actual event list, caller outcome, counters, and config.

**Step 13 — Maintain a regression suite:** any change to precedence, pointcuts, or engine version must re-run overall invariants.

This workflow combines **unit-test precision** with **integration-test bug detection for interactions**.

## 20. Common mistakes when testing only individual advices

1. **Testing `AUTH` alone without testing cache hits by a denied actor:** can miss authorization bypass.
2. **Testing `CACHE` by right result without counting target executions:** cache might not work or unintended retry might occur.
3. **Testing `AUDIT` by log line count:** easily confuses duplicate sink emission with duplicate advice runs.
4. **Not asserting order:** right event set yet wrong precedence.
5. **Not testing exception paths:** happy path passes while advice swallows/alters original errors.
6. **Not testing short-circuiting:** inner layers may be skipped legitimately or erroneously.
7. **Not checking caller result:** audit succeeds while a transformer unintentionally mutated return value.
8. **Not checking side effects:** target runs twice even though caller receives one result.
9. **Not distinguishing call and execution join points:** can miscount when both match.
10. **Not testing direct calls bypassing proxy:** pointcut is right yet AOP is inactive on real paths.
11. **Assuming all final/private/static methods are instrumented alike:** coverage depends on technology.
12. **Mocking the proxy/weaver in integration tests:** omits the very thing needing verification.
13. **Reusing cache state from a previous test:** standalone tests fail or depend on execution order.
14. **Treating Future return as task success:** misses exceptional completion and cancellation branches.
15. **Using a shared `ArrayList` in concurrency tests:** corrupts event collection and creates false failures.
16. **Catching generic `Exception`:** can accept wrong error types, hiding regressions.
17. **Counting advice entries as business requests:** wrong under retry, recursion, cache, and short-circuiting.
18. **Testing only the happy path:** misses denials, timeouts, or error cleanup.
19. **Changing policy without updating expected invariants:** passing tests may reflect the old contract.
20. **Ignoring real artifacts/config:** testing raw code fails to prove woven/proxy production behavior.
21. **Assuming two identical logs mean double weaving:** could be two join points or delivery duplicates.
22. **Trying to pack all assertions into one long test:** hard to isolate root causes and reproduce failures.
23. **Skipping negative coverage:** advice accidentally intercepts methods it should not.
24. **Failing to separate business success from normal method return:** a `Result.failure` still returns normally.
25. **Overlooking classloader/agent startup:** LTW may fail to run despite valid pointcut config.

## 21. Self-check questions

**Question 1.** Unit tests for `AUTH` and `CACHE` both PASS. Why might an unauthorized user still receive data?  
**Answer:** If cache sits outside auth, a cache hit can short-circuit before the permission check. Test the overall chain after warming the cache.

**Question 2.** In `AUTH→CACHE→AUDIT→BUSINESS`, on a cache hit, does audit run?  
**Answer:** In the example, no. Audit sits inside cache and cache hits do not call `proceed`.

**Question 3.** Calling `bad` twice throws twice and increments business count by two; is retry advice definitely involved?  
**Answer:** No. Those can be two independent calls, as in the example. Check invocation/attempt IDs.

**Question 4.** Why do tests assert both return value and business count?  
**Answer:** Correct return value does not guarantee target ran the right number of times; side effects can repeat.

**Question 5.** Target throws an error yet an inner fallback returns a result; can outer after-returning run?  
**Answer:** Yes. Outer sees a normal return at its boundary even though target failed earlier.

**Question 6.** Does a unit test calling `audit.afterReturning()` directly prove weaving works?  
**Answer:** No. You need an integration test calling through the real proxy/woven join point.

**Question 7.** Why is “audit exactly once” an insufficiently clear requirement?  
**Answer:** You must specify once per request, attempt, target execution, or task completion.

**Question 8.** Will a test running only with an empty cache catch auth bypass on cache hit?  
**Answer:** Unlikely. Explicitly create a cache-hit state using an actor with different permissions.

**Question 9.** Why is a single `after-returning` point insufficient to prove an async task succeeded?  
**Answer:** The method may only return a pending Future; task completion occurs later.

**Question 10.** If callers bypass the proxy, will testing the handler directly detect it?  
**Answer:** No; tests must use the real object graph / caller path.

**Question 11.** When two advices both work alone yet swapping order causes a data leak, where does the bug live?  
**Answer:** In **composition/precedence** and missing end-to-end workflow invariants.

**Question 12.** What is needed beyond an event list when testing an action with side effects?  
**Answer:** Result/exception observed by caller, actual target execution count, and domain/external side-effect state after the call.

## 22. Summary

**Testing multiple aspects must evaluate overall behavior, not merely sum unit-test results of individual advices.** Outer/inner order, `proceed()`, cache hits, retries, fallbacks, exceptions, async completion, and proxy/weaving boundaries can all alter **what callers observe, what target executes, and what the system records**.

Start with workflow-level invariants, build tests verifying **outcome, event order, business execution counts, side effects, and negative coverage**, and exercise normal, exceptional, short-circuit, and multi-attempt branches. Use fakes to trigger edge cases easily, while still invoking through **the real AOP mechanism** in integration tests. Finally, run tests with configuration and artifacts matching production releases to catch discrepancies from precedence, classloaders, agents, proxy wiring, or bytecode weaving. The goal is not having lots of isolated tests per aspect, but **proving collaborating aspects preserve business and safety contracts when interacting**.
