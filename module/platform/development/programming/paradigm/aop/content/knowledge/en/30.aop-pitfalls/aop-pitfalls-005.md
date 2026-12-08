# Storing Request State in a Shared Aspect: A Common Pitfall in AOP

## 1. Problem: one aspect used by multiple requests

In Aspect-Oriented Programming (AOP), an **aspect** centralizes behaviors applied across many places in a program, such as logging, timing, tracing, condition checks, or resource control. A **pointcut** selects **join points**; **advice** is the extra code executed at those points. With **around advice**, code can perform setup, continue to the original behavior, observe the outcome, and clean up.

A dangerous mistake is placing **per-request / per-invocation state** into a field of a **shared aspect instance**, such as:

- Request ID, trace ID, or current user.
- Processing start timestamp to measure latency.
- Arguments, return value, exception, or authorization info for the call.
- Flags indicating whether logging is active, a transaction is open, or advice is running.
- Lists of resources, buffers, spans, or objects tracking a single request.

When multiple threads or concurrent tasks pass through the same aspect instance, those fields can be **overwritten, misread, suffer data races, or retain objects beyond the request's lifetime**.

**Clarify right away:** AOP does not mandate that every aspect has only a single instance. Instantiation models can be application-wide, per target object, per invocation, per weaving configuration, or another mechanism. This pitfall occurs **when per-invocation state is stored on an instance that is actually shared across multiple calls**. Check the aspect lifecycle in your technology instead of assuming "aspects are always singletons."

### Lesson goals

You will learn how to distinguish **shareable configuration** from **per-invocation data**; explain why `volatile`, `synchronized`, and concurrent collections do not automatically fix ownership mistakes; choose between local variables, execution-scoped context, `ThreadLocal`, or explicit context passing; and write concurrency tests that catch cross-request data leaks.

## 2. How does shared state differ from per-request state?

An aspect instance can legitimately be reused. The problem is not reusing the aspect, but **which data kind is bound to its lifecycle**.

| Data kind | Examples | Appropriate lifecycle |
| --- | --- | --- |
| Constant configuration | Operation name, pointcut rules, threshold settings, safe field allowlist | Can live on a shared instance if immutable or properly synchronized |
| Aggregate counters | Total advice invocations, total error count | Can be shared via concurrent/atomic structures, holding no single request's identity |
| Per-invocation state | `startNanos`, `requestId`, arguments, result, exception | Belongs strictly to one advice execution |
| Thread-scoped context | Correlation context, recursion guard flag in synchronous execution | Use only when thread ownership and cleanup are guaranteed |
| Cross-thread context | Trace context, deadline, task metadata | Requires explicit propagation or an appropriately scoped abstraction |
| Per-request resources | Temp files, spans, buffers, permits, connections borrowed by advice | Must have an explicit owner and completion path |

A `final` field holding immutable configuration is generally safe to read from multiple threads. However, `final` on a reference pointing to a mutable `HashMap` **does not make the map immutable or thread-safe**. Likewise, properly using `ConcurrentHashMap` protects the map's structural operations, yet using a map to store every request unboundedly still risks memory leaks and data mixing.

## 3. Broken example: putting request ID in an aspect field

Below is pseudocode illustrating around advice in a shared aspect; `proceed()` represents continuing to the original logic in the corresponding AOP API:

```java
// Broken illustration, not a standalone Java program.
final class SharedRequestAdvice {
    private String currentRequestId;  // Field on a shared instance.

    Object around(String requestId) throws Throwable {
        currentRequestId = requestId;
        Object result = proceed();
        recordAudit(currentRequestId, result);
        return result;
    }
}
```

Suppose two requests A and B enter the same instance:

```text
Time         Thread A                         Thread B
----------------------------------------------------------------------
t1           currentRequestId = "A"
t2                                            currentRequestId = "B"
t3           proceed() completes
t4           recordAudit("B", resultOfA)       ← Wrong request!
t5                                            recordAudit("B", resultOfB)
```

The bug does not require the JVM to "corrupt memory." It arises because two valid calls share one storage slot with the wrong lifetime. As a result, A's log carries B's correlation ID, metrics record the wrong tenant, or one user's response gets linked to another user's info.

If `currentRequestId` is a plain field, there are also **data race and visibility** issues under the Java Memory Model. Yet even if replaced with:

```java
// Still wrong on ownership if state belongs to each call.
private volatile String currentRequestId;
```

each call still writes to one shared state slot. `volatile` establishes certain visibility/happens-before guarantees for reads/writes; **it does not create a separate request ID variable per call**.

Similarly, replacing the field with `AtomicReference<String>` only makes reference updates atomic; it does not ensure call A still reads A's ID if B updates in between.

## 4. Classifying consequences

### 4.1. Corrupted or leaked data across requests

A shared field holding `requestId`, user identity, or authorization metadata can cause cross-request contamination. The risk is even more severe when advice relies on this field to **make decisions**, such as selecting a tenant, checking access limits, or looking up a user's data.

This is simultaneously a concurrency bug, a security bug, and a correctness bug. Never dismiss it merely as "slightly wrong logs."

### 4.2. Wrong latency measurements

Example:

```java
// Broken illustration, not a standalone Java program.
private long startNanos;

Object around() throws Throwable {
    startNanos = System.nanoTime();
    try {
        return proceed();
    } finally {
        long elapsed = System.nanoTime() - startNanos;
        emitLatency(elapsed);
    }
}
```

If A records the start time and B overwrites `startNanos` before A computes duration, A's measurement is wrong. Changing `long` to an atomic type or `volatile` still does not fix **sharing one variable across two distinct invocations**.

### 4.3. Before and after state no longer match

An aspect might capture `arguments` on method entry to compare with `result` on exit. Keeping these in shared fields lets subsequent advice pair request B's arguments with request A's result. In resource-management logic, mixing up resources across two calls can also close the wrong handle or release the wrong permit.

### 4.4. Memory leaks

If an aspect retains references to `request`, `response`, `args`, exceptions, or contexts after the call ends, the object graph can stay reachable via the long-lived aspect instance. Consequently, GC cannot reclaim it even after the request finishes.

A single field typically retains *one* object graph at a time, yet can still retain that graph far too long. An unbounded `Map<requestId, Context>` or accumulating list can even grow memory linearly with call count.

### 4.5. Deadlocks and performance degradation from fixing with overly broad locks

A common reaction is adding `synchronized` around the entire around advice. That stops two requests from overwriting each other at that point, **but serializes all calls sharing the lock**. If `proceed()` performs I/O, remote calls, or waits on other work, contention and latency can spike; there is also deadlock risk if nested calls hold other locks.

The right fix is usually **not sharing invocation state**, rather than locking the entire processing flow just to guard a variable that should have been local.

## 5. Preferred fix: local variables inside around advice

For synchronous calls, local variables are usually the simplest and clearest choice:

```java
// Pseudocode, depends on the AOP system's proceed mechanism.
Object around(String requestId) throws Throwable {
    long startNanos = System.nanoTime();
    String correlationId = requestId;

    try {
        Object result = proceed();
        recordSuccess(correlationId, result);
        return result;
    } catch (Throwable error) {
        recordFailure(correlationId, error);
        throw error;
    } finally {
        recordLatency(correlationId, System.nanoTime() - startNanos);
    }
}
```

Each invocation has its own set of local variables, even when many invocations run concurrently on the same aspect instance. There are no mutable fields to contend over for `correlationId` or `startNanos`.

Key points to remember:

1. A **local reference** can still point to a mutable object shared by other threads. Local variables do not magically make objects thread-safe; they only isolate the reference slot per invocation.
2. `requestId` must come from a trusted source and be validated appropriately; never assume every ID/user can be logged blindly.
3. If telemetry can fail, have a policy ensuring logging failures do not accidentally mask business exceptions. A `finally` containing a throwing statement can still replace the original result or exception.
4. If `proceed()` returns an asynchronous task, when **the result handle is returned** is not necessarily when **the work completes**. To measure task duration, attach cleanup to that task's lifecycle.

Local variables fit when all logic needing the context resides within one dynamic call scope. If multiple methods need the same context without passing parameters everywhere, consider a context-propagation tool with an explicit scope.

## 6. Runnable example: reproducing state overwrites between two requests

The simulation below uses `java.lang.reflect.Proxy` to put an advice layer in front of a business interface. This is an **illustration of runtime interception**, not a complete definition of pointcuts or weaving across all AOP systems.

The program uses `CountDownLatch` to deterministically interleave two calls:

- A writes `currentRequestId = "A"` and pauses.
- B writes `currentRequestId = "B"` after A has written.
- A and B both read the field. Both see `"B"` even though A belongs to a different request.
- The fixed version stores each invocation's ID in a **local variable**.

Create file `SharedAspectStateDemo.java`:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class SharedAspectStateDemo {

    interface Operation {
        String handle(String requestId);
    }

    static final class BusinessOperation implements Operation {
        @Override
        public String handle(String requestId) {
            return "ok:" + requestId;
        }
    }

    // Wrong: invocation state is held on a single advice instance.
    static final class UnsafeAdvice implements InvocationHandler {
        private final Operation target;
        private volatile String currentRequestId;

        private final CountDownLatch aStored = new CountDownLatch(1);
        private final CountDownLatch bStored = new CountDownLatch(1);

        final Map<String, String> observed = new ConcurrentHashMap<>();

        UnsafeAdvice(Operation target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String requestId = (String) args[0];

            if ("A".equals(requestId)) {
                currentRequestId = requestId;
                aStored.countDown();
                bStored.await();
            } else if ("B".equals(requestId)) {
                aStored.await();
                currentRequestId = requestId;
                bStored.countDown();
            } else {
                throw new IllegalArgumentException("Unknown demo request");
            }

            // A reads "B": field was overwritten by B while A was waiting.
            observed.put(requestId, currentRequestId);
            return callOriginal(target, method, args);
        }
    }

    // Right: each invocation uses its own local requestId reference.
    static final class SafeAdvice implements InvocationHandler {
        private final Operation target;
        final Map<String, String> observed = new ConcurrentHashMap<>();

        SafeAdvice(Operation target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String requestId = (String) args[0];

            // Each call has its own requestId, writing to no shared field.
            observed.put(requestId, requestId);
            return callOriginal(target, method, args);
        }
    }

    private static Object callOriginal(
            Operation target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException failure) {
            throw failure.getCause();
        }
    }

    private static Operation wrap(
            Operation target, InvocationHandler advice) {
        return (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[]{Operation.class},
                advice
        );
    }

    private static String[] runTwoRequests(Operation operation)
            throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<String> a = executor.submit(() -> operation.handle("A"));
            Future<String> b = executor.submit(() -> operation.handle("B"));

            return new String[]{
                    a.get(5, TimeUnit.SECONDS),
                    b.get(5, TimeUnit.SECONDS)
            };
        } finally {
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        Operation target = new BusinessOperation();

        UnsafeAdvice unsafeAdvice = new UnsafeAdvice(target);
        Operation unsafe = wrap(target, unsafeAdvice);
        String[] businessResults = runTwoRequests(unsafe);

        SafeAdvice safeAdvice = new SafeAdvice(target);
        Operation safe = wrap(target, safeAdvice);
        runTwoRequests(safe);

        System.out.println("unsafe A observed="
                + unsafeAdvice.observed.get("A"));
        System.out.println("unsafe B observed="
                + unsafeAdvice.observed.get("B"));
        System.out.println("safe A observed="
                + safeAdvice.observed.get("A"));
        System.out.println("safe B observed="
                + safeAdvice.observed.get("B"));
        System.out.println("business results="
                + businessResults[0] + "," + businessResults[1]);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac SharedAspectStateDemo.java
java SharedAspectStateDemo
```

Expected output on a normal run:

```text
unsafe A observed=B
unsafe B observed=B
safe A observed=A
safe B observed=B
business results=ok:A,ok:B
```

**Why is the output deterministic?** `aStored` forces B to wait for A to store `"A"`; `bStored` forces A to wait for B to store `"B"` before A reads. Both then read the `volatile` field updated by B. This is an explicitly coordinated interleaving, not relying on "running many times hoping to hit a race." Both requests still return the right business results, yet A's recorded observation is already wrong; this is precisely the kind of bug that can stay hidden for a long time in real systems.

The `observed` map in the demo serves as a **test-result collector** with two fixed keys. It is not a recommendation to store every request forever in a real aspect's map: with continuously new request IDs, an un-evicted map can grow without bound.

**Limitations of the example:** `Proxy` applies only to calls passing through this proxy interface; a system weaving directly into bytecode may have different join points. The rule against shared request state holds regardless of interception kind whenever an advice instance is reused. The 5-second timeouts are demo guards, not performance guarantees in every environment.

## 7. Why do locks, `volatile`, and atomics not replace scope?

Four frequently confused techniques:

| Approach | What does it guarantee? | Why is it insufficient for request state? |
| --- | --- | --- |
| `volatile` | Visibility and certain ordering rules for reads/writes of a variable | A can still see the value B just wrote |
| `AtomicReference` | Atomic operations on **one** shared reference | The reference still belongs to one slot shared across many requests |
| `synchronized` or lock | Guards a critical section under the same lock mechanism | Keeping A's ID across all of `proceed()` may require locking the whole business call, causing contention and deadlock |
| Concurrent collection | Safety for tool-guaranteed operations on the data structure | Does not automatically enforce expiration, ownership, or record-to-invocation association |

A lock wrapping only the write to `currentRequestId` does not guarantee A reads A's ID after B updates it. Using a shared structure properly requires **precisely identifying each invocation, managing lifecycle, and retaining only needed data**; yet for an ID used only at entry/exit, a local variable is far simpler.

When aggregate state is genuinely allowed to be shared (such as total advice executions), atomic counters or suitable concurrent types are appropriate:

```java
// Illustration: this is an aggregate metric, not per-request state.
private final java.util.concurrent.atomic.LongAdder callCount =
        new java.util.concurrent.atomic.LongAdder();

void beforeInvocation() {
    callCount.increment();
}
```

`LongAdder` fits cumulative counters under high contention; reading `sum()` concurrently with updates produces a snapshot that is not necessarily atomic relative to all concurrent updates. It is unsuitable for storing correlation IDs or request identity.

## 8. When context is needed across multiple call layers: `ThreadLocal` has clear limits

Within a synchronous call stack, deep inner calls sometimes need to read the same correlation context without passing parameters through every function. `ThreadLocal` binds a value per thread and can avoid cross-thread sharing *when managed properly*.

**Broken code:**

```java
// Illustration, not a standalone Java program.
static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

Object around(RequestContext request) throws Throwable {
    CURRENT.set(request);
    return proceed(); // On error or thread-pool reuse, stale context remains.
}
```

With thread pools, the thread may handle another request afterward. Because cleanup is missing, stale context can linger, leak into later work, or keep object graphs from being collected by GC as expected.

**Better scope-management pattern:**

```java
// Illustration, not a standalone Java program.
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

Object around(RequestContext current) throws Throwable {
    RequestContext previous = CURRENT.get();
    CURRENT.set(current);
    try {
        return proceed();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
```

Why save `previous`? If advice can nest on the same thread, an inner scope must **restore the outer scope's context** rather than wiping it out. `finally` handles both return and exception paths.

Conditions for this approach to be appropriate:

1. Work executes within a thread with a clear lifecycle.
2. Setup and restoration are balanced on **every exit path**, including failure.
3. Context is small, holding no huge objects or unnecessary secrets.
4. A context is never used as authorization proof beyond the point or scope where it was verified.
5. If work hops threads, a dedicated context-propagation mechanism exists; plain `ThreadLocal` **does not automatically follow a logical request**.

**Avoid misusing `InheritableThreadLocal`:** it is not a reliable request-context propagation mechanism across executor pools; already-created pool threads may not pick up new values, and copy timing does not match task lifecycles. Some runtimes offer dedicated structured-context or scoped-context mechanisms; verify against your Java version and runtime characteristics instead of assuming they behave like `ThreadLocal`.

## 9. Asynchronous requests: logical lifecycle outlives the method call

This is easily missed once accustomed to synchronous advice.

Suppose `proceed()` returns `CompletionStage<T>`. The method can return immediately while computation runs on another thread. If around advice records start time and logs "completed" in `finally` right after `proceed()` returns the stage, the measurement is **stage creation time**, not necessarily when the work actually finished.

Timing model:

```text
Calling thread
  around advice starts
        |
        +--> proceed() returns CompletionStage [not finished]
        |
  around advice exits ---------------------------------+
                                                       |
Worker thread                                          |
  executes work ---------------------------------------+
  stage completes
        |
        +--> callback records outcome/cleanup
```

To track task *completion*, per-invocation context must attach to the async lifecycle properly. Conceptual example:

```java
// Illustration, not a standalone program.
// Function delegate() is assumed to return CompletionStage<Result>.
long startNanos = System.nanoTime();
String localRequestId = requestId;

CompletionStage<Result> stage = delegate();

return stage.whenComplete((result, failure) -> {
    long elapsed = System.nanoTime() - startNanos;
    recordOutcome(localRequestId, elapsed, failure);
});
```

**Important caveats of this illustration:**

- The `whenComplete` callback may run on the completing thread or another thread, depending on completion state and library. Never read the original thread's `ThreadLocal` inside the callback assuming it still represents the request.
- `whenComplete` returns a dependent stage. If the callback throws an exception, how the stage completes can be affected per the `CompletionStage` contract. Loggers/metric recorders must have a clear failure policy.
- If the call creating the stage fails **before returning a stage**, advice must handle the synchronous exception path.
- If an operation is cancelled, times out, or never completes, design a cleanup/deadline contract and avoid retaining state forever.
- A callback closure capturing a large request object retains it for the entire time the stage is pending. Capture only minimal, immutable, permitted information.
- Never assume `CompletableFuture.cancel(...)` automatically stops threads or closes all resources; cancellation handling depends on the actual task's contract.

When many requests run concurrently, **context per logical task** is a truer model than "per-thread" context in async systems. Passing context via parameters or an immutable context object is usually easier to audit for ownership.

## 10. Lifecycle, aspect scope, and placing state properly

Before choosing where to store state, distinguish:

**Per-invocation:** data meaningful solely during a single call, such as `startNanos` or `requestId`. Place in advice local variables or a dedicated context passed through the involved steps.

**Per-target / per-object:** data belonging to a specific business object. Place on that object's owner or in a per-object aspect model when supported by the technology. However, multiple threads can simultaneously use **the same target object**, so per-target does not automatically mean thread-safe.

**Per-thread:** valid only when semantics are truly thread-bound and cleanup is rigorous. A request hopping across two threads no longer shares one per-thread scope; two sequential requests on one thread must never share context.

**Per-application / per-aspect-instance:** suitable for immutable configuration, aggregate counters, policy-governed caches, and shared resources with clear owners. Unsuitable for `currentUser`, `currentTenant`, or `requestResult` fields acting as a "current variable."

**Per-transaction / per-operation:** sometimes a logical operation spans multiple nested calls. Use an independent context with an ID, lifecycle, and clear owner instead of a singleton field. If multiple operations can overlap, storage must separate each operation.

A centralized cache or registry is sometimes a genuine requirement. That requires a policy covering: collision-free identity keys, entry limits, TTL or completion signals for removal, cancel/failure handling, no raw secrets, and retained-memory monitoring. Never make an unbounded map the default fix for state sharing.

## 11. Reentrancy: nested calls even within the same thread

The same bug can happen **without two threads** if an aspect is entered nestedly and writes state to the same field:

```text
Outer advice: currentMethod = "outer"
  → proceed(outer)
      → calls inner
          → Inner advice: currentMethod = "inner"
          → proceed(inner), then returns
  → Outer advice reads currentMethod = "inner"  ← Wrong!
```

`synchronized` on the advice method may **not help**, because a reentrant lock allows the same thread to re-enter and overwrite the field. This reinforces the rule: **request state must belong to the invocation, not arbitrarily to a thread or instance**.

If thread-scoped context is unavoidable, a stack structure with balanced push/pop and `finally` can represent nested scopes; yet that adds complexity and still must address thread switches. If you only need to hold info for the currently executing advice block, local variables remain better.

## 12. Warnings when storing context in a shared map

Some systems store:

```java
// Illustrative code: requires lifecycle and capacity policies before real use.
private final Map<String, RequestContext> contexts =
        new ConcurrentHashMap<>();
```

This is **not inherently wrong** if looking up context by ID across components is genuinely needed, yet completely different from using `currentContext`. To stay safe:

1. Use keys guaranteed not to collide within the required scope and verify access rights before returning context.
2. Remove entries when the request completes, errors, cancels, or expires.
3. Enforce capacity limits and monitor entry count, TTL, evictions, and miss rate.
4. Do not store raw tokens, passwords, or request bodies unnecessarily.
5. Do not assume multi-step operations on a concurrent map form one atomic transaction; use appropriate atomic APIs or explicit state design.
6. Test scenarios with reused IDs, retries, and concurrent requests.
7. Distinguish synchronous call completion from actual async task completion.

A `WeakHashMap` is also no substitute for ownership: keys may stay strongly referenced elsewhere, values can back-reference keys, and concurrency/behavior may fail requirements. Lifecycle-driven release policies are clearer and more verifiable.

## 13. Security consequences of cross-request context mixing

Placing sensitive data in a shared aspect field makes authorization bugs easy to trigger:

- Request A belongs to tenant X, yet advice reads tenant Y from request B.
- User A's log or trace carries user B's ID.
- Rate limiters/throttles charge the wrong actor, letting one user affect another.
- A permission check receives an identity not belonging to the original call.
- A finished request leaves references to credentials, tokens, or payloads inside a long-lived instance.

When designing security-related aspects, **obtain identity from the authenticated source of that exact invocation** and never treat a shared mutable field as a source of truth. Immutable contexts or explicit passing make auditing easier, though immutability alone does not prove data is trustworthy: control source, scope, permissions, and validity window.

Also avoid logging the entire context "for easier debugging": that can accidentally leak sensitive values. Select only allowlisted safe fields and control retention duration.

## 14. Testing to detect concurrency bugs and state leaks

### 14.1. Creating controlled interleavings

A test running two uncoordinated threads may miss a race over thousands of runs. For known bugs, use `CountDownLatch`, barriers, or test hooks to deliberately force the schedule:

```text
A: writes A's state → waits
B: waits for A's write → writes B's state → releases A
A: reads state
Test: A must read A; reading B FAILS.
```

The earlier demo uses this exact strategy. In real tests, add timeouts when awaiting latches/futures so tests do not hang if code changes, and verify all tasks finish or cancel per test policy.

### 14.2. Testing isolation under concurrency

Run many independent calls with distinct IDs and verify:

- Every audit/metric/trace record carries **that exact invocation's** identity.
- No request A outcome gets paired with request B's arguments or exception.
- Results remain correct when completion order reverses start order.
- No errors occur when multiple threads invoke the same aspect instance or target object.
- Nested advice restores the outer scope's context accurately.
- Aspect never skips cleanup on exceptions, timeouts, or cancellations.

### 14.3. Testing thread pools and async flows

With an executor having a small pool of reused threads:

1. Task 1 sets context and terminates via both success and failure.
2. Task 2 runs on the same worker and must not see stale context.
3. If Task 2 sets a new context, it must see only its own new context.
4. If code hands work off to another thread, context must be propagated/bound at the exact boundary.
5. After the task chain finishes, verify no resources or large objects remain retained in `ThreadLocal`/queues.

Specifically test callbacks running **after synchronous around advice has exited**; that is where flawed lifecycle models usually surface.

### 14.4. Monitoring memory and performance

After longer load tests, observe live heap after GC, allocation rate, lingering tasks, thread pools, queue depth, and registry/context map size. If a leak is suspected, analyze heap dumps along GC roots and retained reference paths: inspect aspect instances, static fields, `ThreadLocalMap`, lambdas/callbacks, and maps holding `RequestContext`.

Taking heap dumps, profiling, or heavy logging on production-serving systems can incur substantial overhead and capture sensitive data. Pick appropriate procedures and never conclude a leak from a single memory snapshot alone.

### 14.5. Do not stop at testing return values

A logging aspect can record the wrong ID **without changing the return value**, just like `SharedAspectStateDemo`. Therefore tests must inspect **observable side effects** produced by advice, not solely that the business method still returns right data.

## 15. Common mistakes and alternatives

| Mistake | Why it is wrong | Remedy |
| --- | --- | --- |
| `currentRequest` field on shared aspect | Mixes state across invocations, retains references long | Local variables or per-invocation context |
| `startTime` field to time all calls | Overwritten by concurrent calls | Local `long startNanos` |
| Adding `volatile` or `AtomicReference` to request field | Visibility/atomicity does not fix ownership | Separate state per invocation |
| `synchronized` wrapping all of `proceed()` | Serializes work, high contention | Do not share request state; lock only genuinely shared aggregate state |
| Using `ThreadLocal` without cleanup | Thread pool leaks data to next request | `try/finally`, restore previous or `remove` |
| Treating `ThreadLocal` as async context | Logical requests can switch threads | Propagate context with task or use proper scope mechanism |
| Recording end-time in `finally` on `CompletionStage` | Measures only stage return time | Track completion/cancel per real lifecycle |
| Unbounded `requestId → Context` storage | Heap grows and retains expired data | Enforce limits, TTL, and removal on completion |
| Using aspect state as authorization basis | Data can leak across requests | Obtain authenticated identity of current invocation |
| Single-threaded testing only | Races or nesting never trigger | Deterministic concurrency tests and reentrancy tests |
| Logging full args/context for debug | Retains references, leaks secrets, costs resources | Safe summaries, never retain original objects |

## 16. Checklist when reviewing a shared aspect

- [ ] Verified the aspect instantiation model and whether multiple invocations share one instance?
- [ ] Does a field belong to one request/invocation or to shareable configuration/aggregates?
- [ ] If a request is aborted, does any aspect field still hold references to that request's objects?
- [ ] Are `requestId`, user/tenant identity, start time, result, and exception kept in locals or properly scoped context?
- [ ] Are there data races, reentrancy issues, or concurrent calls overwriting fields?
- [ ] Are `volatile`/atomics/locks being used to paper over state placed in the wrong lifecycle?
- [ ] If using `ThreadLocal`, do all success/failure/nested paths restore or clean up properly?
- [ ] If work is async, do context and cleanup follow actual logical completion?
- [ ] If using maps/queues, are capacity, TTL, cancellation cleanup, and retained references managed?
- [ ] Do observed events carry the exact invocation ID without mixing secrets across users?
- [ ] Do tests include multi-threading, nested advice, and reversed completion order?
- [ ] Do fixes preserve business return values and exceptions?

## Conclusion

**A shared aspect does not mean per-request state can be shared.** A field like `currentRequestId`, `currentUser`, or `startNanos` is the wrong storage location across concurrent invocations, even with `volatile` or atomic references. Bugs can also happen with nested calls on the very same thread.

For synchronous calls, **local variables in the advice** are the preferred option. When context must cross multiple layers or threads, use a mechanism with **clear identity, owner, lifetime, and cleanup**. Tests should deliberately force interleavings, inspect advice side effects, and verify finished requests are not kept alive in long-lived state.
