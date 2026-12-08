# Designing Aspects That Are Safe Under Concurrent Execution

## 1. Why do aspects easily become concurrency failure points?

In **Aspect-Oriented Programming (AOP)**, a single aspect can intercept many join points and many business objects. An advice often looks short: measure duration, write a trace, increment a counter, attach request metadata, check policy, and proceed to the target. Yet the **same aspect instance** can be called **concurrently** by many threads, especially when scoped as shared or attached to a concurrently invoked target.

If the aspect stores per-call data in a **shared field**, invocations overwrite one another. If advice uses `ThreadLocal` without cleanup, a thread pool carries one request's data into the next. If a broad lock wraps `proceed()`, the aspect can turn a parallel target into sequential execution, inflating tail latency or causing deadlocks. If advice updates metrics after `proceed()` without `finally`, exceptions can leave an in-flight counter permanently elevated.

A safe design must answer all of these questions simultaneously:

1. **With whom is the aspect instance shared?** A module, multiple targets, one target, one invocation, or a control-flow scope?
2. **Which state may be shared?** Immutable configuration, aggregate metrics, controlled caches, or per-request data?
3. **How long does per-invocation state live?** Until method return, async task completion, or logical operation end?
4. **What consistency is required?** Atomic updates on one counter, multi-field invariants, consistent snapshots, or business-meaningful ordering?
5. **Does advice alter target behavior?** Lock serialization, retries, caching, timeouts, exception transformation, callbacks, or context propagation?
6. **How do we test real overlap and verify proper cleanup?** Without relying on `Thread.sleep()` or accidental log lines.

**Core point:** AOP concurrency safety is not just "swap `int` for `AtomicInteger`." It is the coordination of **state ownership**, **memory visibility**, **synchronization**, **lifetimes**, **reentrancy**, **async boundaries**, **error semantics**, and **interception coverage**.

### Learning objectives

After this lesson, you will be able to:
- Distinguish **stateless advice**, **shared aspect state**, **per-target state**, and **per-invocation state**.
- Spot races on `lastStartNanos`, `currentUser`, counters, caches, shared builders, and mutable collections.
- Apply local variables, immutable config, `AtomicInteger`, `LongAdder`, concurrent collections, and locks appropriately.
- Explain why **atomicity** differs from **visibility**, **thread safety** differs from **data semantics**, and **per-target** differs from **per-thread**.
- Write around advice with cleanup on success/failure that never turns exceptions into false successes.
- Use `ThreadLocal` with `try/finally`, understanding nested scopes, thread pools, and async context propagation issues.
- Recognize the hazards of holding locks across `proceed()`, retries/recursion, and proxy self-invocation bypass.
- Read and run **Java 17** with two invocations synchronized via `CountDownLatch`, proving exact outcomes and counters.
- Design tests for concurrent invocations, visibility, exceptions, cancellation, shutdown, and memory bounds.

The content examines general basic and advanced AOP mechanisms. Specific tool scoping and concurrency guarantees should always be verified against that tool's documentation and tests.

## 2. Understanding the objects present during an interception

A system can simultaneously involve:

| Component | Example | Dedicated per invocation? |
| --- | --- | --- |
| **Aspect definition** | Pointcut rules and advice code. | Does not necessarily have a runtime instance. |
| **Aspect instance** | Object holding config and counters. | Can be shared across threads/targets. |
| **Target** | A service executing work. | May be a singleton or created per request. |
| **Proxy/interceptor chain** | Wrapper forwarding to target. | May be shared; depends on model. |
| **Advice invocation** | One execution of advice at a join point. | A specific runtime execution. |
| **Invocation-local state** | `startNanos`, `correlationId`, `attemptId`. | Isolatable per call via local variables. |
| **Logical task state** | Trace context active until async completion. | Can outlive the method invocation. |
| **Shared aggregate** | Total calls/failures, histograms. | Updated concurrently. |

**One aspect instance does not mean one call.** A shared aspect can serve thousands of interleaved invocations across many threads. Nor can you assume a per-target aspect is safe: the same target can be called concurrently by multiple threads.

### 2.1. "No mutable fields" is a strong starting point

An advice can accept arguments, read `long started=System.nanoTime()`, invoke the continuation, and compute duration with **local variables**. Each invocation gets its own call frame, preventing two calls from overwriting each other's `started`. Sharing the aspect instance does not turn a local variable into a shared field.

However, a local variable can reference a **shared mutable object** like a global `ArrayList`. Safety still depends on the **referenced object**, not merely the local variable name.

### 2.2. Aspect state and target state are independent problems

A thread-safe aspect does not make the target thread-safe. If the target holds `int balance` and two threads mutate it without synchronization, bugs still happen after `proceed()`. Conversely, a completely safe target can still have its results/exceptions corrupted or suffer logging/counter races caused by advice.

When reviewing, state invariants explicitly for **both target and aspect** and their interactions.

## 3. Proposed architecture: two state layers, three lifecycles

Having understood race conditions and the Java Memory Model, let us build a production-ready observation aspect under contract. Suppose a system processes thousands of independent operations, and a shared aspect must count active invocations, track durations, and record outcomes safely.

Separate **decision data** from **observation data**:

```text
Shared Aspect instance
   |
   +-- Immutable policy snapshot   (read-only; versioned)
   +-- Shared concurrent aggregates (inFlight / failures / throughput)
   +-- Bounded telemetry sink       (bounded queue with error policy)
   |
Each advice invocation
   +-- local startNanos
   +-- local operation identity (filtered)
   +-- policy snapshot at entry
   +-- result/error of this exact invocation
   |
Async continuation, if any
   +-- minimal immutable captured context
   +-- ownership/deadline/cleanup per logical task
```

Lifecycles must be explicit: **the aspect/module** owns shared aggregates and sinks; **each invocation** owns local state; **each async task** owns its context and completion path. Do not turn everything into fields just because the same aspect definition uses them.

## 4. Write invariants before picking synchronization tools

Instead of starting with "lock or atomic?", write down what must always hold within a defined boundary.

| Invariant | Owner | Test evidence |
| --- | --- | --- |
| Every invocation entering advice increments in-flight once | Advice scope | When two calls overlap, `inFlight` reaches 2 |
| Every entered scope decrements in-flight once | Advice scope | After success and throw, `inFlight` returns to 0 |
| Every observed outcome maps to the right invocation | Per-invocation context | A never gets B's trace ID or result |
| Caller results/exceptions obey contract | Advice wrapper | Returns exact value or rethrows original exception |
| Policy snapshot inside an invocation stays consistent | Local immutable snapshot | Mid-call reload never mixes old and new versions |
| Full sink obeys explicit policy | Infrastructure owner | Drop/backpressure/error measurable; no instrumentation loops |
| Shutdown finishes only after active work is handled per policy | Module owner | Never closes shared sink just because one request ends |

Many invariants sit at **different boundaries**. For instance, `inFlight` counting synchronous advice scopes drops to 0 when a method returns a pending `CompletionStage`; if you need active logical task counts, bind increments/decrements to task completion instead of reusing and relabeling the synchronous scope metric.

## 5. Aggregate metrics: choose semantics before atomic granularity

From the invariant table, each metric must specify **counting unit, increment/decrement timing, and read consistency**:

- `invocationsStarted`: times a selected join point actually enters advice; one request crossing multiple join points can trigger several.
- `inFlight`: scopes opened yet not completed at the defined boundary.
- `failures`: scopes ending with an exception from the observer's viewpoint; errors handled at an inner layer may not count at an outer layer.
- `duration`: elapsed time across the exact scope; for end-to-end async duration, the end timestamp must track task completion.

`AtomicInteger` suits state transitions needing exact reads and CAS on **a single variable**; `LongAdder` fits high-throughput aggregate updates when `sum()` need not be a linearizable snapshot during active writes. Even when each counter is updated safely, **reading three counters sequentially does not form a transactional snapshot**. If reports require cross-field invariants at one instant, add an appropriate snapshot/quiescence mechanism.

Never attach user IDs, request IDs, or unbounded-cardinality values as metric labels; they cause series explosion and extend sensitive data lifetimes.

## 6. An invocation follows a contract across four boundaries

Consider the chain `Observe(Policy(Business))`. Applying invariants to a call, ask these questions in order:

1. **Admission:** do pointcuts/proxies/weaving select the right join points? Proxy bypass or matching the logger itself causes missing metrics or recursion.
2. **Entry:** were policy revision and needed metadata captured once? Was `inFlight` incremented only after ensuring the scope opened?
3. **Continuation:** how many times does the original method run? Do retries, cache hits, short-circuits, or nested advice change the counting unit?
4. **Exit:** do return, exception, timeout/cancel, callback failure, and cleanup share the right owner across the exact lifetime?

```text
on selected call:
  snapshot minimal policy + invocation identity
  mark entry / update inFlight
  try:
      invoke next according to contract
  catch original:
      observe failure best effort, preserve original
      rethrow original
  finally:
      close owned scope and update aggregate
```

This is **synchronous pseudocode**. No general AOP engine guarantees `proceed` runs once if around advice deliberately short-circuits or retries. If a telemetry failure must abort the operation, state that in the contract; for optional logging, isolate secondary errors so the original exception is preserved.

## 7. Shared maps, caches, and registries need dedicated owners

`ConcurrentHashMap` ensures thread safety for certain concurrent operations on the **map structure**, yet does not make mutable values thread-safe or multi-step sequences transactional.

A cache inside an aspect must clarify:

| Decision | Example question |
| --- | --- |
| Identity | Key by method, target identity, tenant, config revision, or full arguments? |
| Isolation | Could tenant A's cached data be served to B? |
| Consistency | Invalidation triggers when policy or target changes? |
| Size | Are TTL, capacity, and eviction bounded? |
| Duplication | On concurrent cache misses, run in parallel or enforce single-flight? |
| Ownership | If values hold targets/classloaders, who removes entries when owners expire? |

`computeIfAbsent` resolves certain entry-creation races, yet its mapping function must not perform blocking I/O or recurse back into the same map when forbidden by the API or internal locking rules. For "exactly one computation per key," build explicit single-flight coordination with timeout/exception paths rather than inferring it from the name `ConcurrentHashMap`.

## 8. Small scopes, proper cleanup, and telemetry that does not stall business logic

Good observation/recording advice stays concise: collect minimal fields, update counters, forward business calls, and release scopes cleanly. If aggregates require synchronization, lock only **the minimal update truly needing protection**—never hold a shared mutex across `proceed()` or a network log write.

For optional logging/tracing:

- Select allowed fields instead of serializing full requests/results.
- Do not emit events while holding business locks unless invariants demand it.
- Use bounded queues and explicit backpressure/drop policies for async export.
- Exclude loggers/exporters from pointcuts to avoid self-interception.
- Restore scopes/contexts in `finally`; never retain `ThreadLocal` across requests.
- Handle formatter/sink errors per contract so business outcomes are never altered unintentionally.

For mandatory auditing or policy enforcement, "best effort" may be inadequate; design durability, consistency levels, and failure policies explicitly. Next, we use a Java 17 example to **verify the `inFlight` invariant and outputs of two overlapping calls**, then expand testing to errors, concurrency, shutdown, and async.

## 9. Runnable Java 17 example: two truly overlapping calls and safe stats

The program **`ConcurrentAspectDemo.java`** simulates an observation aspect using a JDK dynamic proxy:

- There is **one target** and **one shared aspect state**.
- Two worker threads call `proxy.execute("A")` and `proxy.execute("B")`.
- The target uses `CountDownLatch(2)` to ensure **both invocations enter the target concurrently before either is allowed to return**.
- Advice uses `LongAdder` for total counts and `AtomicInteger` for active `inFlight` count and peak overlap.
- Reflective exceptions are unwrapped from `InvocationTargetException` so callers receive the original error.
- A `"BAD"` call after the two successful calls demonstrates cleanup on failure.
- Threads **do not print logs while running concurrently**; `main` prints results only after `Future.get()`, making output independent of A/B scheduling.

**Important:** JDK dynamic proxy here is interception at an interface boundary, **not bytecode weaving**. It observes only calls passing through the proxy.

Create file **`ConcurrentAspectDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public class ConcurrentAspectDemo {
    interface Service {
        String execute(String id);
    }

    static final class Target implements Service {
        private final CountDownLatch bothEntered = new CountDownLatch(2);

        @Override
        public String execute(String id) {
            bothEntered.countDown();
            try {
                bothEntered.await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("interrupted", interrupted);
            }

            if ("BAD".equals(id)) {
                throw new IllegalArgumentException("bad id");
            }
            return "OK:" + id;
        }
    }

    static final class MetricsAspect {
        final LongAdder calls = new LongAdder();
        final LongAdder successes = new LongAdder();
        final LongAdder failures = new LongAdder();
        final AtomicInteger inFlight = new AtomicInteger();
        final AtomicInteger maxInFlight = new AtomicInteger();
    }

    static Service observed(Service target, MetricsAspect aspect) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, args) -> {
                    String invocationId = (String) args[0]; // per-call local
                    if (invocationId == null) {
                        throw new IllegalArgumentException("null id");
                    }

                    aspect.calls.increment();
                    int concurrent = aspect.inFlight.incrementAndGet();
                    aspect.maxInFlight.accumulateAndGet(concurrent, Math::max);

                    try {
                        Object value = method.invoke(target, args);
                        aspect.successes.increment();
                        return value;
                    } catch (InvocationTargetException wrapped) {
                        aspect.failures.increment();
                        throw wrapped.getCause();
                    } finally {
                        aspect.inFlight.decrementAndGet();
                    }
                }
        );
    }

    public static void main(String[] args) throws Exception {
        MetricsAspect aspect = new MetricsAspect();
        Target target = new Target();
        Service proxy = observed(target, aspect);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<String> first = pool.submit(() -> proxy.execute("A"));
            Future<String> second = pool.submit(() -> proxy.execute("B"));

            // Both targets must reach the latch before returning.
            // Future.get() also guarantees reading results after completion.
            System.out.println("RESULT A=" + first.get());
            System.out.println("RESULT B=" + second.get());

            try {
                proxy.execute("BAD");
            } catch (IllegalArgumentException ex) {
                System.out.println("RESULT ERROR=" + ex.getMessage());
            }

            System.out.println("STATS calls=" + aspect.calls.sum()
                    + " success=" + aspect.successes.sum()
                    + " failure=" + aspect.failures.sum()
                    + " inFlight=" + aspect.inFlight.get()
                    + " maxInFlight=" + aspect.maxInFlight.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Compile and run with Java 17 or higher:

~~~bash
javac ConcurrentAspectDemo.java
java ConcurrentAspectDemo
~~~

**Expected stdout, in exact order:**

~~~text
RESULT A=OK:A
RESULT B=OK:B
RESULT ERROR=bad id
STATS calls=3 success=2 failure=1 inFlight=0 maxInFlight=2
~~~

### 9.1. Why are the two calls guaranteed to overlap?

`Target` holds `CountDownLatch(2)`. The first invocation calls `countDown()` and waits on `await()`. Only when the second invocation also calls `countDown()` does the latch reach 0 so both can continue. Both handlers incremented `inFlight` before the target waited, and the first cannot decrement `inFlight` before the second has incremented.

Therefore `maxInFlight` **is guaranteed to reach at least 2**. With exactly 2 worker threads and no other calls before both futures complete, the max is **2**. This proves concurrency far more strongly than `Thread.sleep` or observing random log ordering.

### 9.2. Why is `RESULT A` always printed before `RESULT B`?

`main` calls `first.get()` and prints A, then calls `second.get()` and prints B. Regardless of which thread finished first, **printing order in `main`** is always A then B. Do not interpret this output as "worker A finished before B."

`Future.get()` waits for task completion and supplies the memory-visibility guarantees `main` needs to read task results.

### 9.3. Why 3 calls, 2 successes, 1 failure?

Calls A and B go through the proxy; the target returns `OK:A` and `OK:B`, so `successes` increments by 2. Call `BAD` runs afterward through the proxy; the target throws `IllegalArgumentException`. `Method.invoke` wraps it in `InvocationTargetException`; the handler unwraps `getCause()`, increments `failures`, and rethrows. The caller catches the exact `IllegalArgumentException` type.

`calls` increments once per invocation entering the handler, totaling 3. This figure is read **after all three invocations finished**, not as a snapshot racing concurrent updates.

### 9.4. Why is `inFlight=0` after an error?

`inFlight.decrementAndGet()` is inside `finally`. It runs both when the target returns normally and when `Method.invoke` throws `InvocationTargetException`. After three calls, active count returns to 0.

This is a critical habit: any "currently active" state must have **a guaranteed cleanup point** on exiting the synchronous advice scope. If advice can return early or throw during setup before `try`, align cleanup boundaries with every path that actually incremented the counter.

### 9.5. Why does `LongAdder` fit the demo?

`calls/successes/failures` only need aggregate totals after tasks finish; individual increments are not used as IDs, nor do we require a consistent snapshot at every microsecond. `LongAdder` suits these metrics.

`inFlight`, by contrast, needs the newly incremented value on each invocation to compute **max overlap**; `AtomicInteger.incrementAndGet()` and `accumulateAndGet(Math::max)` fit that role.

### 9.6. Which state in the code is per-invocation?

`invocationId` is a **local variable** of the handler callback; invocations A and B each have their own. It is not stored in a shared aspect field, so there is no `aspect.currentId` for threads A and B to overwrite. `MetricsAspect` holds only aggregate counters synchronized via atomic/concurrent APIs.

### 9.7. Boundaries and assumptions of the demo

- The latch expecting **exactly two arrivals** is to prove overlap; sending only one call would wait forever. Never put this latch into a production service; it is a **test harness**.
- `ExecutorService` has two workers; `Future.get()` can block if a test breaks. Real integration tests should specify **timeouts** and clear failure messages to avoid hanging.
- `Service.execute` represents a single interface method; the handler does not special-case `equals/hashCode/toString` or complex pointcut matching. Real APIs need policies for `Object` methods, overloads, and reflection.
- Null input is rejected **before counting `calls`** as an illustrative policy; thus `calls` in the demo means **valid-id intercepted invocations**, not all API entries. To count rejected calls too, move the increment to another boundary and re-test.
- `MetricsAspect` writes no per-thread logs and attaches no metrics directly to the target. Direct calls to `target.execute` bypass the proxy handler.
- There is no async `CompletionStage` in the demo; `ExecutorService` merely drives two concurrent synchronous invocations so `main` keeps stdout deterministic.
- Does not claim `LongAdder.sum()` is a linearizable snapshot during active updates; here it is read **after completion**.
- This is proxy-based AOP, not a source/bytecode weaver; do not generalize self-call or class-identity results to every engine.

## 10. Why putting a lock around all of proceed can break things

A hasty "race fix":

~~~java
synchronized (aspect) {
    return proceed();
}
~~~

This is **illustrative code** only, assuming `aspect` and `proceed()` are declared in an advice. It turns a shared aspect instance into a **lock bottleneck** for every target invocation needing that lock.

Consequences can include:
- Worse throughput contention and higher p95/p99 latency.
- One slow I/O method blocking all other methods sharing the aspect.
- Blocking inside `proceed()` causing deadlock when a call awaits a callback that also needs the lock.
- Hard-to-manage reentrancy/lock ordering against target locks or other aspects.
- Masking aspect data races without fixing broken state ownership.

**Preferred solution:** move per-invocation state to locals, use atomic primitives for aggregates, and limit lock scope strictly to **shared invariants truly needing protection**. If a business contract mandates serial execution, broad locking can be justified, yet it is a **semantic decision** that must be documented and measured.

### 10.1. Lock scopes should be small

Never hold a lock just to log I/O or wait on the network. If protecting a map and value, lock only the minimal state transition, then release before calling external APIs.

### 10.2. Lock ordering across multiple aspects

If aspect A always locks L1 then L2 while aspect B locks L2 then L1, two threads can deadlock. When multiple advice layers wrap a join point, **precedence/ordering** affects lock acquisition order as well as log order. Enforce a system-wide lock order policy or avoid nested locks across continuations.

### 10.3. Reentrancy and callbacks

`synchronized` on a Java monitor is reentrant on the same thread, yet that **does not** make every callback pattern safe. A callback executing on another thread lacks the holder's reentrant ownership; holding a lock can block the callback required for the current task to finish.

## 11. ThreadLocal: proper usage and why it can still leak

A `ThreadLocal<TraceContext>` binds a value to the **current thread**, not naturally to a logical request or aspect instance. When a thread pool worker handles request A and then B, an uncleaned value can "leak" into B.

### 11.1. Scope with restore/remove in finally

Illustrative Java snippet:

~~~java
// Assumes TRACE, ctx, and proceed() already exist.
TraceContext previous = TRACE.get();
TRACE.set(ctx);
try {
    return proceed();
} finally {
    if (previous == null) {
        TRACE.remove();
    } else {
        TRACE.set(previous);
    }
}
~~~

Preserving `previous` supports **nested scopes**. Unconditionally calling `remove()` in inner advice can wipe out outer context still needed after inner returns.

In production, clarify semantics if an outer scope explicitly called `set(null)` meaning something distinct from "unset"; the snippet treats both as absent context.

### 11.2. Thread pools are not request-local

An `ExecutorService` reuses worker threads. If advice writes `TRACE.set(request)` yet calls `remove()` only on the success branch, request A throwing and B running on the same thread exposes A to B. This risks **private data exposure**, not just mislabeled logs.

### 11.3. ThreadLocal does not "automatically" cross async boundaries

`CompletableFuture.supplyAsync()` or callbacks can run on other threads. Caller `ThreadLocal` values do not appear on workers automatically. `InheritableThreadLocal` is also not a general solution for thread pools because inheritance happens at thread creation, not per logical task.

Snapshot **minimal data to carry** and install/restore within the task's scope on the new thread, or use a context-propagation abstraction with an explicit contract. Never leave caller context open on a pool thread awaiting task completion.

### 11.4. Per-logical-operation scope differs from per-thread scope

A logical operation can cross threads T1, T2, and T3. Conversely, thread T1 can execute many sequential operations. If the requirement is per-operation tracing, binding state permanently to T1 picks the wrong owner. This is the fundamental divide between **per-thread aspect state** and **per-control-flow/task state**.

## 12. Async and CompletionStage: aspects must know when measurement ends

Method:

~~~java
CompletionStage<String> fetchAsync(String key);
~~~

returns a **handle**; work may finish after the method returns. Synchronous around advice:

~~~text
started = now()
result = proceed()         # may return a pending CompletionStage
record(now() - started)     # measures invocation/dispatch latency
return result
~~~

does not automatically measure until stage completion. For end-to-end measurement, an observer can register a callback using a **per-task snapshot** of `started` and operation ID, then record the outcome when the task finishes.

### 12.1. Creating a dependent stage can alter semantics

In Java, `stage.whenComplete(observer)` returns **a dependent stage**; registering the callback itself does not mutate the original stage. If advice returns the dependent stage instead of the original, errors thrown by the observer can affect the dependent stage's outcome.

If the goal is pure observation while preserving the original handle's identity/lifecycle, register the callback and **return the original**. Still decide how observer errors are handled and avoid retaining unbounded callbacks on futures that never complete.

### 12.2. Do not block on join just to "easily grab the result"

An advice calling `join()` on a pending future blocks the caller thread, turns an async API into a synchronous wait, risks deadlock if the executor runs out of workers, and worsens tail latency. Handle async completion asynchronously rather than wrapping only method return in `try/catch`.

### 12.3. Cancellation and timeouts

Canceling a future does not guarantee in-flight I/O stops instantaneously; callback/metrics cleanup must follow valid task state and ownership. A timeout observer must not be mistaken for canceling an already-committed remote action. If an aspect tracks an in-flight task count, define exact decrement timing: on handle return, task completion, caller cancellation, or actual resource shutdown.

### 12.4. Bounded state

If an aspect keeps `Map<Id, TaskContext>` for every pending task, stalled tasks can retain memory indefinitely. Enforce quotas, timeouts/expiry, and cleanup on success/error/cancel, avoiding holding full arguments/targets when only an ID and timestamp are needed.

## 13. Reentrancy and recursion in aspects

An aspect can trigger itself indirectly:

~~~text
Service method
  -> Metrics advice
      -> MetricsExporter.record()
          -> Metrics advice
              -> MetricsExporter.record()
                  -> ...
~~~

If the pointcut also selects the metrics exporter's methods, instrumentation can recurse infinitely or duplicate metrics. Configure proper exclusions or use a lifecycle-safe **reentrancy guard**, according to engine capabilities.

### 13.1. ThreadLocal guards must clean up

A thread-scoped guard can store a `Boolean` indicating it is inside advice:

~~~text
if guard == true:
    proceedWithoutMetrics()
else:
    guard = true
    try:
        metrics(); proceed()
    finally:
        restorePreviousGuard()
~~~

This is pseudocode. Save previous state to support nesting and avoid leaving the guard stuck on errors. Across async tasks hopping threads, a thread-local guard no longer spans the logical operation. Direct bytecode-woven advice also has different semantics from proxy boundaries.

### 13.2. Guards can mask important nested operations

Never suppress metrics on all nested calls just to "avoid recursion." If nested service calls must be measured, exclude only the looping instrumentation paths or classify events clearly; an overly broad guard creates telemetry blind spots.

### 13.3. Advice running multiple times due to retry

An around advice implementing retry can call the continuation repeatedly if the engine permits. If nested metrics sit inside retry, they run per attempt; if outside, they measure the logical operation. Define clearly when `calls`, `attempts`, `failures`, and `inFlight` change, avoiding counting one error multiple times across catching/rethrowing advice layers.

## 14. Exception handling and advice safety

An observer must not turn business errors into successes or change error types merely because execution is concurrent.

### 14.1. Unwrapping reflection wrappers properly

With JDK dynamic proxies, `Method.invoke` wraps target exceptions in `InvocationTargetException`. Handlers typically extract `getCause()` and rethrow the original error when transparency is desired.

If an interface declares checked exceptions, obey the proxy's `throws` contract; never throw an undeclared checked type expecting callers to receive it directly.

### 14.2. Metrics differ if advice throws before target execution

Before-validation advice can throw prior to `proceed()`. Incrementing `calls` after validation excludes denied attempts. Incrementing before validation counts denied attempts too. This is a **measurement boundary definition**, not a universal default.

In the Java 17 example, the handler checks for null ID before incrementing. Hence `calls` means **valid-id intercepted invocations**, not every API entry.

### 14.3. Instrumentation errors should not mask target errors when best effort

A `finally` calling a log sink that throws can replace the target's exception or return value. When telemetry is best-effort, isolate/record logger errors without swallowing every `Throwable` and hiding critical faults.

For mandatory auditing, policy may be the opposite: audit failure rejects the operation. That is a **contract decision** that must be stated explicitly and tested under both single-threaded and concurrent loads.

### 14.4. Handlers and shared fields need explicit lifecycles

During aspect shutdown, if invocations remain active, closing exporters/buffers too early causes advice errors. An atomic `closed` flag helps reject new work or flush once active counts hit zero, yet a single flag does not enforce multi-step invariants on its own. Proper ownership and shutdown protocols are required.

## 15. Proxies, weaving, and concurrency coverage

An interface proxy intercepts calls **passing through the proxy**. A target calling `this.inner()` or a caller invoking the raw target directly can bypass the delegating proxy's handler. That causes missing metrics yet does not serialize or make the target safer.

A source/bytecode weaver can inject hooks directly into method execution, observing internal calls as well when join points are woven. However:
- Not all tools support the same join point kinds.
- Weaving scope can miss certain classes/loaders.
- Multi-aspect ordering can change lock acquisition.
- Woven bytecode hooks can still be executed concurrently by many threads.
- Direct weaving does not automatically make aspect mutable state thread-safe.

### 15.1. Never use synchronized wrappers as a casual "patch" for targets

A proxy synchronizing every call may reduce races on the target, yet direct-target calls or proxy-bypassing self-calls still skip that lock. If business invariants need serialization, protect them at an appropriate **trusted concurrency boundary** and test all entry paths instead of assuming "all callers go through the proxy" unproven.

### 15.2. Object identity and locks

`synchronized(proxy)` and `synchronized(target)` lock **two different monitors** when proxy and target are distinct objects. If some callers lock the target and others lock the proxy, they do not coordinate on the same critical section. This is a subtle substitutability/concurrency bug.

### 15.3. Advice can alter thread affinity

An around advice offloading target execution to a worker thread can violate APIs requiring caller-thread execution (UI, actors, thread-confined resources). Safety means preserving published thread-affinity, ordering, and cancellation semantics, not just avoiding state races.

## 16. Performance, contention, and accurate observation under high load

A thread-safe advice can still be a bottleneck.

### 16.1. Metrics worth measuring

- Concurrent invocations, in-flight high-water mark.
- Pre/post-target advice latency.
- CPU contention or lock wait times.
- Throughput, p50/p95/p99, and tail amplification.
- Logging queue depth/dropped events.
- Cache hits/misses/collisions/evictions.
- Pending task counts and context entries retained in registries.
- Time spent in metrics exporters/serializers.
- GC retention caused by aspects/handlers/callbacks.

A global lock prevents lost updates yet can serialize the application. A lock-free counter cuts contention yet can still flood logs or cardinality.

### 16.2. Do not use wall-clock time for monotonic duration

`System.currentTimeMillis()` is vulnerable to wall-clock adjustments. For elapsed time within one JVM, use `System.nanoTime()` differences; never store absolute `nanoTime` values as timestamps across processes.

### 16.3. LongAdder and snapshots

`LongAdder.sum()` while updates are running is not an atomic snapshot. If dashboards read `calls`, `success`, and `failure` at slightly different instants, totals may temporarily disagree. In the lesson's test, counts are read after workers finish to get deterministic numbers.

### 16.4. Sampling and data privacy

Recording args/results of every concurrent call risks leaking secrets and saturating bandwidth. Use sampling, bounded queues, and sanitization while separating **sampled traces** from **mandatory event counts**. Metric cardinality keyed by raw request IDs grows unbounded; never put per-request state into metric labels carelessly.

## 17. Testing concurrent aspects properly

### 17.1. Tests must force actual overlap

Running 1,000 tasks on a thread pool does not prove two advice executions ever ran simultaneously; they may run sequentially back-to-back. Use:
- `CountDownLatch` to hold multiple workers at a barrier.
- `CyclicBarrier` for multiple rounds, with timeouts.
- `Phaser` for complex participant/lifecycle coordination.
- Capturing `inFlight >= 2` inside a controlled critical region.

Avoid `Thread.sleep` as timing proof: slower/faster machines or different scheduling make tests flaky.

### 17.2. Test matrix

| Case | Expectation |
| --- | --- |
| Two calls enter target simultaneously | `maxInFlight >= 2` unless serialization is intentional |
| N successful calls | `successes=N`, total matches policy, `inFlight` returns to 0 |
| One target throws | Exception type/cause preserved, `failure +1`, `inFlight` returns to 0 |
| Before advice throws | No target invocation; counters match declared boundary |
| Around advice skips | No target execution; result/failure matches policy |
| Retry attempts | Distinguishes logical count from attempts |
| Internal target self-call | Proxy may miss inner; test matches mechanism |
| Reentrant advice | No infinite recursion; nested context restores cleanly |
| `ThreadLocal` cleanup | Request B never sees A's context on reused worker |
| Pending async stage | Does not count task completion at method return if end-to-end policy |
| Async error/cancel | Completion context released properly |
| Concurrent map/cache | No duplicate values outside contract; map bounded |
| Shared target state | Target invariants hold under concurrent calls |
| Shutdown with active calls | Does not close resources while advice still uses them if forbidden |
| High contention | Throughput/tail latency within budget |

### 17.3. Test exceptions with concrete error types

With JDK proxies, to assert the handler preserves `IllegalArgumentException`, have the target throw that exact error and verify the type/cause at the caller, rather than asserting "some exception occurred."

### 17.4. Test ThreadLocal on the same worker thread

To prove cleanup, use a **single-thread executor** for two sequential requests: A sets context and throws; B reads context at start and must see the clean default rather than A. With 2 uncontrolled threads, B can land on the other thread and pass even while A's thread leaks.

### 17.5. Concurrency tests should not rely on worker stdout order

Two threads can interleave prints; unless output order is a business requirement, assert designed **counts/outcomes** and happens-before relationships. In this lesson's runnable demo, `main` prints after `Future.get`, keeping stdout deterministic while confirming overlap via latch and `maxInFlight`.

### 17.6. Put timeouts on barriers in real tests

An untimed `CountDownLatch.await()` in a minimal demo would hang if the second worker failed to run. When turning demos into CI tests, use `await(timeout, unit)` and `Future.get(timeout, unit)`, failing clearly if participants stall; always shut down in `finally`.

## 18. Designing shutdown, lifecycles, and bounded state

### 18.1. Shared aspects usually outlive a single target

A shared exporter/registry may serve many targets. When target A finishes, never close the exporter while B still uses it. Establish module/service-level ownership and proper shutdown ordering.

### 18.2. Per-target state can also be invoked by many threads

If a singleton target serves 20 threads, per-target aspect state is **state shared across 20 concurrent calls**. Never equate "per-target" with "per-request." To track per-request state, use per-invocation context.

### 18.3. Memory retention

A global registry keeping `Map<Target, State>` with unremoved strong keys can keep targets alive forever. An aspect holding `lastThrowable` or `lastArgs` can retain object graphs containing secrets. Enforce cleanup, bounded cardinality, and clear ownership.

### 18.4. Do not rely on GC to close resources

If an aspect holds files, sockets, listeners, or callback registrations, release them via owner `close/unregister/cancel`, never waiting on unpredictable finalization/GC.

### 18.5. Shutdown concurrent with advice

If shutdown can run concurrently with invocations, define the policy:
- Reject new invocations before or after marking closing?
- Wait for `inFlight` to hit 0 or wait until a deadline?
- When are metrics buffers flushed/closed?
- Which error type must invocations arriving post-shutdown fail with?
- If `close` itself throws, may it mask an active target error?

Design a lifecycle state machine/contract rather than adding a lone `volatile boolean closed` and ignoring transitions.

## 19. Common mistakes in concurrent AOP

**"A shared aspect should store `startTime` in a field for convenience."** Wrong when calls overlap; use per-invocation local state.

**"Marking fields `volatile` fixes all races."** No. `volatile` does not make compound updates atomic or isolate per-invocation context.

**"A per-target aspect surely sees only one thread."** No. A singleton target can receive many workers concurrently.

**"`LongAdder` always provides an exact total at any moment."** No. `sum()` is not an atomic snapshot during concurrent updates.

**"Using `AtomicInteger` per field preserves invariants across all fields."** No. You need synchronized update/read protocols spanning the invariant.

**"`ConcurrentHashMap` makes check-then-put atomic."** No; independent operations can interleave.

**"Wrapping all of `proceed` in `synchronized` is optimal."** Not by default; it can cause contention/deadlock and alter throughput semantics.

**"A `ThreadLocal` is per-request state."** Not with thread pools/async; you must restore/remove.

**"`InheritableThreadLocal` always carries request context properly to executors."** No; pool reuse means inheritance does not track per-task state.

**"`finally` runs when an async future finishes."** Not if `finally` wraps a synchronous method invocation returning a stage.

**"A canceled Future means remote work surely stopped."** No; depends on task/resource contracts.

**"Advice catching any `Throwable` should return success to avoid errors."** Wrong; masks business failures and breaks invariants.

**"Logs across multiple before/after aspects always obey one global order."** Not under concurrent invocations; ordering holds within each flow per design.

**"Proxies intercept every call on a target."** Not direct target calls or self-invocations in delegating proxies.

**"Weaving method bodies directly makes aspect state thread-safe."** No. Hooks still run concurrently across threads.

**"A demo with two futures proves two methods ran simultaneously."** Not without barriers or overlap evidence.

**"A single happy-path test proves an aspect is safe."** No; test throws, timeouts, cancellation, overlap, reentrancy, and shutdown.

## 20. Applied exercises with answers

### Exercise 1 — Shared timer

Two threads A and B share an aspect with field `long started`. B overwrites after A writes; A computes the wrong duration. Does adding `volatile` fix it?

**Answer:** No. The visible value can still be B's; use a per-invocation local `start`.

### Exercise 2 — Counter

100 threads execute `int count++` concurrently in a shared aspect. Is `count` guaranteed to reach 100?

**Answer:** No. Use `AtomicInteger`, `LongAdder`, or synchronization matching semantics.

### Exercise 3 — Metrics snapshot

`calls` and `successes` are `LongAdder` instances. While tasks run, `calls.sum()` may differ from `successes.sum() + failures.sum()`. Is that necessarily a bug?

**Answer:** No. In-flight calls exist and reads are not an atomic snapshot; inspect boundaries before concluding a bug.

### Exercise 4 — Singleton target

A per-target aspect is attached to a singleton service. May it store mutable `currentUser` in an aspect field?

**Answer:** Unsafe if the service handles concurrent users; use invocation/task context, never a shared per-target field for per-request data.

### Exercise 5 — Thread pool

Advice calls `ThreadLocal.set(user)`, target throws, and cleanup runs only on the success branch. Can a later request see the old user?

**Answer:** Yes, if the worker thread is reused. Use `finally` to restore/remove.

### Exercise 6 — Broad lock

An aspect wraps a slow I/O method in `synchronized`. Why can throughput drop?

**Answer:** Invocations sharing the lock are serialized and wait on I/O; shorten the critical section or change ownership unless serialization is an intentional contract.

### Exercise 7 — Barrier

Two worker threads are started with no synchronization. Is the test guaranteed to observe `maxInFlight=2`?

**Answer:** No. The scheduler might finish A before starting B. Use latches/barriers as in the demo.

### Exercise 8 — Error cleanup

Around advice increments `inFlight` before `proceed`, and the target throws. What happens if decrement sits only on the return path?

**Answer:** `inFlight` stays artificially high; put cleanup in `finally` right after incrementing.

### Exercise 9 — Async

A method returns a pending future. Advice decrements `inFlight` in `finally` immediately after return. Is that right?

**Answer:** Right **if** the metric means in-flight synchronous invocations; wrong if it means pending logical tasks. Document the scope explicitly.

### Exercise 10 — Proxy bypass

A target calls `this.inner()`, with an aspect interceptor only on the `inner` proxy. Does `inner`'s counter increment?

**Answer:** No on that delegating proxy path. Test coverage or change boundaries/weaving rather than tweaking atomic counters.

### Exercise 11 — Using LongAdder for IDs

An aspect calls `adder.increment(); id=adder.sum()` to issue unique IDs under concurrent traffic. Is this correct?

**Answer:** Does not guarantee uniqueness or a linearizable sequence. Use atomic `incrementAndGet` or a proper ID allocator.

### Exercise 12 — Cache map

Two threads both see `containsKey` false, both load over the network, and both `put`. Does `ConcurrentHashMap` guarantee a single load?

**Answer:** No. You need a single-flight/compute policy with proper semantics, error handling, and cache bounds.

### Exercise 13 — Shared data leak

An aspect writes `lastArgs` to a field for debugging across 1 million requests. What are the risks?

**Answer:** Overwrites across concurrent invocations, retaining references to sensitive/large objects, and races. Keep minimal snapshots or sanitized, bounded logging buffers.

### Exercise 14 — Log ordering

Request B's log appears between two lines from request A. Does this prove wrong advice precedence?

**Answer:** No. Parallel invocations can interleave. Use correlation IDs and check ordering **within each invocation**.

### Exercise 15 — Lock monitors

One caller uses `synchronized(proxy)`, another uses `synchronized(target)` with a JDK delegating proxy. Do they share the same lock?

**Answer:** No if they are distinct objects. Synchronization boundaries must be clear.

## 21. Production aspect review checklist

1. **Ownership:** At what scope is the aspect instance shared: module, target, proxy, thread, or invocation?
2. **State classification:** Which fields are immutable, shared mutable, per-target, per-call, or per-task?
3. **Happens-before:** How is visibility guaranteed when publishing data across threads?
4. **Atomicity:** Do counters/CAS updates match requirements?
5. **Multi-field invariants:** Are locks, state machines, or consistent snapshots needed?
6. **Metric semantics:** Are we counting logical calls, attempts, target executions, or async tasks?
7. **Cleanup:** Do decrements/restores/closes run on normal return, exceptions, and cancellation?
8. **`ThreadLocal`:** Does it restore previous values, remove at outer scope, and avoid thread-pool leaks?
9. **Async:** Return-handle differs from task completion; how are context propagation and stage ownership handled?
10. **Reentrancy:** Can advice re-select itself through logging/exporters/callbacks?
11. **Locks:** Lock ordering, contention, deadlocks, and never holding locks across blocking `proceed`?
12. **Caches:** Complete/security-scoped keys, bounded eviction, thundering-herd policy?
13. **Memory:** Does the aspect retain target/args/`Throwable`/future references too long?
14. **Proxy coverage:** Can callers bypass proxies via raw targets or self-invocation?
15. **Weaving coverage:** Which classes/join points are truly woven, and do multiple transformers conflict?
16. **Error transparency:** Are original exceptions/results preserved per contract?
17. **Return types:** Are primitive/null/`Optional`/async stages left unaltered unintentionally?
18. **Target thread safety:** Is the target safe independently of the aspect?
19. **Load tests:** Is overlap verified via latches/barriers alongside p99, contention, and memory benchmarks?
20. **Bounded tests:** Do barriers/Futures have CI timeouts to prevent hangs?
21. **Lifecycle:** Close/shutdown while calls remain active, metrics flush, and registration cleanup?
22. **Privacy:** Can logs/contexts mix users or leak data under concurrent execution?
23. **Integration:** Tested with the real engine/runtime/config/classloader rather than assuming from a JDK proxy demo?
24. **Rollback:** Can the aspect be safely disabled/rolled back if concurrency regressions arise?

## Conclusion

Designing aspects that are safe under concurrent execution begins with **putting state in the right scope**. Keep per-invocation data in separate locals/contexts, share immutable configuration via safe publication, use atomic/concurrent primitives for aggregate state, and apply synchronization appropriately for multi-step invariants. In particular, **per-target does not mean per-thread**, `volatile` does not make compound operations atomic, `LongAdder.sum()` is not an atomic snapshot during active updates, and `ThreadLocal` is not equivalent to request context inside executors.

With around advice, preserve **results/exceptions** and clean up in `finally`; with async, separate method return from task completion; with proxies, verify call paths so metrics and enforcement cannot be bypassed. A trustworthy aspect is both **thread-safe** and faithful to **business contracts, performance, lifecycle, security, and observability** under concurrent invocations—proven with tests enforcing real overlap rather than scheduling luck.
