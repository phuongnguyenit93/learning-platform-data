# Checking for Memory Leaks, Long-Held Locks, and Leaked Resources in Aspects (AOP)

## Learning Objectives

When using Aspect-Oriented Programming (AOP), an **aspect** can inject logging, timing, tracing, resource protection, or synchronization across many points in a program. If advice retains references, locks, or resources after an operation finishes, a small bug can be amplified across thousands of calls and persist unnoticed.

This lesson explains how to **detect, classify, investigate, and prevent** three classes of issues:

1. **Memory leaks:** objects no longer needed that remain strongly reachable from GC roots and therefore cannot be collected.
2. **Locks held too long or never released:** blocked threads, degraded throughput, and potential deadlock or starvation.
3. **Resources held beyond their required lifetime:** files, sockets, connections, streams, buffers, handles, semaphore permits, or thread-bound contexts not released promptly.

Examples use Java 17+, yet the principles of advice lifetimes, ownership, and failure execution paths apply to AOP in general. Different AOP technologies support different join point kinds and weaving strategies; when applying them, verify capabilities and advice ordering in the technology you use.

## 1. What Additional Lifetimes Does AOP Introduce?

Recap of concepts:

- **Join point:** a point where additional behavior can be inserted, such as a method call or execution.
- **Pointcut:** an expression selecting a set of join points.
- **Advice:** logic executing before, after, on failure, or around a join point.
- **Aspect:** component grouping pointcuts, advice, and potentially supporting state.
- **Weaving:** integrating aspect behavior into the execution path, according to each system's mechanism.

In an **around advice**, auxiliary code may initialize resources, execute the original operation (typically via a continue/proceed mechanism), and then clean up:

```text
Call enters join point
         |
         v
     Around advice
         |
         +--> Acquire context / allocate / possibly acquire lock
         |
         +--> Execute original business logic
         |       |
         |       +--> Return result
         |       +--> Or throw exception
         |
         +--> Release resources along every exit path
         |
         v
   Return result / propagate error
```

Bugs often arise when advice assumes only the success path exists. If cleanup code sits after a call that can throw an exception without `finally` or auto-closing constructs, cleanup may be skipped.

Four distinct lifetimes must be identified separately: **single-invocation lifetime**, **thread/task lifetime**, **intercepted-object lifetime**, and **aspect instance/classloader lifetime**. A reference needed only during one call can become a leak if stored in state outliving that call.

## 2. Distinguishing Memory Leaks from Normal Memory Growth

In garbage-collected environments, a *memory leak* is rarely caused by forgetting manual deallocation. The GC only reclaims objects **no longer reachable from GC roots**. If an aspect keeps holding a strong reference, objects can live until the application shuts down even after business logic completes.

Example of an unbounded cache:

```java
// Illustrative snippet, not a standalone program.
private static final Map<String, Object[]> SAVED_ARGS =
        new ConcurrentHashMap<>();

void beforeInvocation(String invocationId, Object[] arguments) {
    SAVED_ARGS.put(invocationId, arguments);
}
```

Each `arguments` array can lead to a large object graph. If `invocationId` is always unique and there is never an eviction policy, the map grows with call count. `ConcurrentHashMap` itself is safe for concurrent access, yet **does not automatically bound size or lifetime**.

Not all heap growth is a leak:

| Symptom | Interpretation |
| --- | --- |
| Heap grows and stabilizes after warm-up | Possibly due to JIT, bounded caches, pools, or legitimate demand |
| Heap grows between GC cycles then drops after GC | Likely normal allocation churn |
| **Live set** after comparable GC cycles climbs steadily with load, never stabilizing | Worth investigating for retained objects |
| Cache grows up to a configured limit and plateaus | Likely intended design, still review capacity sizing |
| Process memory grows while Java heap remains stable | Check native memory, thread stacks, direct buffers, native libraries, or off-heap resources |

**Live set** refers to objects remaining alive after collection; measurements must share identical load conditions and execution phases. Do not trigger repeated full GCs in production just to get clean graphs: doing so can introduce severe latency spikes and distort the phenomenon under investigation.

### 2.1. Common Reference-Retention Sources in Aspects

**Long-lived aspect state:** instance or `static` fields may hold requests, arguments, results, exceptions, contexts, or listener lists. Specific instance lifecycles depend on how aspects are instantiated and bound to objects/pointcuts. Never assume every aspect is a singleton, nor assume each is instantiated per call.

**Uncleaned ThreadLocals:** thread pools reuse threads. If advice calls `set(...)` yet forgets `remove()` or restoring previous values, data from an earlier request can remain on the thread and surface in subsequent requests. Internal weak references on `ThreadLocal` keys do not immediately collect large values and do not replace explicit cleanup duties.

**Caches lacking lifecycle policies:** caching reflective method metadata can be helpful, whereas caching by argument or request ID easily becomes unbounded. Know what each key and value retains. `WeakHashMap` is not a universal cure: values can reference keys indirectly, keeping keys alive through values.

**Callbacks and listeners:** registering listeners at every join point without deregistering leaves event emitters holding callbacks; callbacks can retain business objects via closures.

**Storing invocations/contexts in queues or long-lived tasks:** lambdas/futures/tracing events can capture `this`, `args`, requests, or large objects. Unbounded logging/tracing queues or slow consumers also cause references to pile up rapidly.

**Recursion from overly broad pointcuts:** advice intercepting formatters, loggers, or monitoring APIs themselves can trigger call loops, excess objects, or unexpected tasks. Exclude internal infrastructure regions.

**Replaced classloaders/modules:** process-wide registries or caches holding `Class`, `Method`, aspect instances, or callbacks from an old classloader can prevent that classloader from being reclaimed. Watch closely for this in applications with dynamic module reloading.

## 3. Locks Held Too Long: Symptoms and Causes

Locks protect shared state, yet harm systems when the locked scope exceeds the state needing protection or when failure paths skip unlocking.

Distinguish:

- **Contention:** multiple threads wait on a lock, even though they eventually acquire it.
- **Long hold time:** one thread holds a lock too long, often due to I/O, heavy serialization, sleep, callbacks, or business calls inside the critical section.
- **Deadlock:** threads form a circular wait on resources and cannot proceed without external intervention or appropriate timeouts.
- **Starvation:** certain threads repeatedly fail to get execution time or resources even while the system overall makes progress.
- **Lock leak / unreleased permit:** code forgets to unlock or return a semaphore permit along a path. With some lock types, a thread terminating without unlocking can leave other work stuck.

Unsafe example:

```java
// Illustrative snippet, not a standalone program.
lock.lock();
Object result = proceed();  // May throw an exception.
lock.unlock();              // May never run!
return result;
```

Replace with:

```java
// Illustrative snippet, not a standalone program.
lock.lock();
try {
    return proceed();
} finally {
    lock.unlock();
}
```

Yet `finally` only guarantees unlocking is *attempted*: the author must still ensure the owning thread, lock instance, reentrant acquisition count, and acquisition success match properly. Never unlock a lock that was never acquired.

### 3.1. Unlocking Properly Can Still Be Slow

```java
// Illustrative snippet, not a standalone program.
lock.lock();
try {
    serializeEntireRequest();
    sendToRemoteLogSink();    // Can block on network.
    return proceed();
} finally {
    lock.unlock();
}
```

Here the lock is released on exit, yet held throughout payload construction, network I/O, and business logic. Even one slow sink can cause a queue of calls to pile up waiting on the lock.

A better design locks **only the section actually updating shared state**, builds safe records, and emits logs outside the critical section if correctness permits. When consistency requires it, take a small snapshot under the lock and process it after releasing the lock. Never arbitrarily move operations that rely on atomicity outside the lock.

### 3.2. Lock Ordering and Reentrancy

AOP complicates lock ordering when multiple advices nest:

```text
Thread A: Advice X acquires lock L1 → business logic → waits for L2
Thread B: Advice Y acquires lock L2 → callback → waits for L1
=> Can form a circular wait L1 ↔ L2.
```

Countermeasures:

1. Establish a consistent **global lock acquisition order** when multiple locks exist.
2. Avoid invoking arbitrary business code, callbacks, or I/O while holding locks.
3. For locks supporting timeouts, use `tryLock(timeout, unit)` with proper timeout handling; do not assume timeouts automatically prevent deadlock bugs.
4. Use reentrant locks only when genuinely appropriate; not every lock mechanism supports re-acquisition by the same thread.
5. Track lock wait time, hold time, and timeout counts. Avoid verbose logging right inside a suspected lock.
6. Verify which order advices execute in. Outcomes depend on wrapping order and AOP implementation; never infer order solely from advice names.

With Java monitors using `synchronized`, the JVM automatically releases the monitor on block exit, even on exceptions. Even so, code can hold a monitor too long; that is an issue of **scope and duration**, not necessarily "forgetting to unlock". By contrast, `ReentrantLock` requires explicit, exact `unlock()` calls.

## 4. Resources Held Too Long: Identify Who Owns and Who Releases

Off-heap resources carry finite quotas: file descriptors, sockets, DB connections, direct buffers, semaphore permits, threads, sessions, or OS handles. Advice mismanaging resource lifetimes can exhaust connections even when heap looks healthy.

Create an ownership table before implementing:

| Resource | Who Creates or Borrows? | Who May Close/Release? | Correct Lifetime |
| --- | --- | --- | --- |
| File or stream opened by advice | Advice | Advice | Single advice execution / one scope |
| Temporary context in `ThreadLocal` | Advice sets | Advice restores | Active execution scope |
| DB connection passed by business logic | Business logic/caller | Contract owner | Per caller's contract |
| Lock acquired by advice | Advice | Thread that acquired the lock | Critical section |
| Trace span started by advice | Advice | Advice | Must finish even on error paths |
| Shared executor/queue | Application lifecycle manager | Application lifecycle manager | Entire component lifetime |

Rule: **the resource owner must terminate the resource according to its contract**. Advice must never close streams, results, or connections owned by the caller merely "to tidy up". That alters application behavior and causes hard-to-diagnose failures.

For `AutoCloseable` resources owned by advice, use `try-with-resources`:

```java
// Illustrative snippet, not a standalone program.
try (ResourceScope resource = openAdviceResource()) {
    return proceed();
}
```

If `proceed()` throws and `close()` also throws, Java `try-with-resources` preserves the body's exception as primary and attaches the close error as a *suppressed exception*. Verify actual error-reporting behavior, avoiding masking business exceptions merely to report telemetry errors.

Other pitfalls: opening scopes early yet releasing late after response completion; borrowing connections and holding them inside async callbacks with unclear ownership; deferring close to finalizers/GC; creating threads/Executors per advice call without shutting them down; sizing queues so large that backpressure arrives too late.

## 5. ThreadLocal and Asynchronous Tasks

A classic context-leak scenario:

```java
// Illustrative snippet, not a standalone program.
static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

void before(RequestContext context) {
    CURRENT.set(context);
}

Object around() throws Throwable {
    return proceed();  // If uncleaned, thread pool may retain context.
}
```

Safer code must **restore the previous value**, not merely clear unconditionally when AOP calls can nest:

```java
// Illustrative snippet, not a standalone program.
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
```

When work moves to another thread, standard `ThreadLocal` does not automatically transfer context across threads. Manage context propagation explicitly per task/executor model, close scopes where they were opened, and avoid capturing full request graphs in long-lived tasks. Automatically copying entire contexts can leak data or extend lifetimes without clear policies.

## 6. Java 17+ Example: Cleaning Up Properly Even When Business Logic Fails

The example below uses `java.lang.reflect.Proxy` to simulate an around-advice interception layer. This proxy operates on interfaces and **does not represent all capabilities of a full AOP system**. Observe that the advice owns a resource, acquires a lock, and sets temporary context; whether the call succeeds or fails, all three are cleaned up according to their lifetimes.

Create file `AdviceLifetimeDemo.java`:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.ReentrantLock;

public class AdviceLifetimeDemo {
    private static final ThreadLocal<String> TRACE = new ThreadLocal<>();
    private static final AtomicInteger OPENED = new AtomicInteger();
    private static final AtomicInteger CLOSED = new AtomicInteger();

    public interface Operation {
        String execute(boolean fail);
    }

    static final class BusinessOperation implements Operation {
        @Override
        public String execute(boolean fail) {
            if (fail) {
                throw new IllegalStateException("boom");
            }
            return "ok";
        }
    }

    static final class AdviceResource implements AutoCloseable {
        AdviceResource() {
            OPENED.incrementAndGet();
        }

        @Override
        public void close() {
            CLOSED.incrementAndGet();
        }
    }

    static final class SafeAdvice implements InvocationHandler {
        private final Operation target;
        private final ReentrantLock gate = new ReentrantLock();

        SafeAdvice(Operation target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String previous = TRACE.get();
            TRACE.set("trace-demo");
            boolean acquired = false;
            try {
                acquired = gate.tryLock(200, TimeUnit.MILLISECONDS);
                if (!acquired) {
                    throw new IllegalStateException("lock timeout");
                }

                try (AdviceResource resource = new AdviceResource()) {
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException ex) {
                        // Preserve original exception from business logic.
                        throw ex.getCause();
                    }
                }
            } finally {
                if (acquired) {
                    gate.unlock();
                }
                if (previous == null) {
                    TRACE.remove();
                } else {
                    TRACE.set(previous);
                }
            }
        }
    }

    public static void main(String[] args) {
        SafeAdvice advice = new SafeAdvice(new BusinessOperation());
        Operation operation = (Operation) Proxy.newProxyInstance(
                Operation.class.getClassLoader(),
                new Class<?>[] {Operation.class},
                advice
        );

        System.out.println("result=" + operation.execute(false));

        try {
            operation.execute(true);
        } catch (IllegalStateException ex) {
            System.out.println("failure=" + ex.getMessage());
        }

        System.out.println("resourceClosed="
                + CLOSED.get() + "/" + OPENED.get());
        System.out.println("lockReleased=" + !advice.gate.isLocked());
        System.out.println("contextRestored=" + (TRACE.get() == null));
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AdviceLifetimeDemo.java
java AdviceLifetimeDemo
```

Output:

```text
result=ok
failure=boom
resourceClosed=2/2
lockReleased=true
contextRestored=true
```

Explanation:

- `tryLock(200, TimeUnit.MILLISECONDS)` sets a bounded wait instead of waiting forever. The `acquired` flag ensures unlocking happens only if acquisition succeeded.
- `try-with-resources` invokes `close()` on `AdviceResource` on both completion paths. Mock counters prove two opens and two closes, though they **do not prove every real resource was released**.
- `finally` guarantees lock and `ThreadLocal` cleanup run even when the target throws.
- `InvocationTargetException` is the reflection-call wrapper; `getCause()` is forwarded so the caller receives the real business error.
- `TRACE` is restored to its prior value; in the demo it started as `null`, so after every call the check prints `true`.

The example intentionally includes a lock to demonstrate cleanup, **not to recommend wrapping business logic inside locks in every aspect**. In real applications, lock scopes must be narrow and match ownership and correctness needs. If resource cleanup itself can throw, establish an explicit policy to preserve diagnosability and avoid masking the primary error; the demo uses a non-throwing `close()` to keep lifetime rules clear.

## 7. Systematic Memory Leak Investigation

Never infer root causes solely from a rising heap chart. Investigate step-by-step to avoid wrong conclusions:

### Step 1 — Confirm Symptoms and Onset Milestones

Record start time, load, build version, request volume, newly added pointcuts, uptime, allocated heap, and GC activity. Compare identical traffic before and after enabling advice if possible. Watch changes in payload types, worker thread counts, and cache/queue settings.

### Step 2 — Identify Which Memory Region Is Growing

Distinguish:

- Java heap: argument objects, contexts, maps, buffers, tasks.
- Native/off-heap: direct buffers, thread stacks, native allocations.
- Kernel and pool resources: file descriptors, sockets, DB connections, threads.

Checking only `Runtime.totalMemory()` or OS-level RAM usage is insufficient to blame a Java heap memory leak.

### Step 3 — Inspect Live-Object Trends

Use appropriate JDK tools and JVM observers:

```bash
# Identify the relevant Java process.
jcmd -l

# Inspect class histogram of live objects (impact depends on options/JDK).
jcmd <PID> GC.class_histogram

# Capture a heap dump for heap analysis tooling.
jcmd <PID> GC.heap_dump /path/to/aspect-heap.hprof

# Inspect thread states if locks or retained tasks are suspected.
jcmd <PID> Thread.print
```

These illustrative commands use placeholders `<PID>` and file paths; replace with real values. Operations like heap dumps and live-object inspections can pause the application, consume heavy resources, and produce files containing sensitive data. Run under control, preferring staging or safe maintenance windows. Flag names and support depend on JDK version.

For deep analysis, examine **GC roots**, **retained size**, and the **dominator tree** in a heap analyzer. An object with tiny *shallow size* like a map entry can indirectly retain a huge object graph; retained size shows how much memory could be freed if that retention path is broken.

### Step 4 — Trace Object Retention Paths

Reference chains worth checking:

```text
GC root
  → static field of AspectRegistry
  → Map<invocationId, Object[]>
  → arguments
  → large request payload

GC root
  → thread pool worker
  → ThreadLocalMap
  → RequestContext
  → object graph of old request

GC root
  → task/logging queue
  → callback or event
  → captured request / target
```

If old classloaders are not reclaimed, check whether caches, callbacks, or registries outliving the classloader hold old `Class`/`Method` references or instances.

### Step 5 — Verify Hypotheses with Targeted Changes

For instance, add cache size/eviction policies, ensure `ThreadLocal` cleanup, or stop advice from capturing large objects. Under identical load, re-measure live set, object counts, allocation rate, and CPU. Declare the bug fixed only once the retention path is gone and metrics stabilize; merely increasing heap size can just mask the leak.

## 8. Investigating Long-Held Locks or Deadlocks

**Thread dumps** and **Java Flight Recorder (JFR)** help when many threads stall waiting. Capture multiple snapshots over time because a single snapshot may not represent the whole timeline.

Example diagnostic commands:

```bash
jcmd <PID> Thread.print

# Start a JFR recording on a running JVM, when appropriate.
jcmd <PID> JFR.start name=aspect-diagnostics settings=profile duration=60s filename=/path/to/aspect.jfr
```

Analyze outputs for:

- Threads in `BLOCKED` on monitor contention, or `WAITING`/`TIMED_WAITING` on corresponding waiting mechanisms; **a single thread state alone does not prove deadlock**.
- Stack traces showing aspect/advice frames right before I/O, serialization, or business execution.
- Lock identities, owner threads, acquisition sites, and wait cycles; owner-data availability depends on lock type and tooling.
- Blocked durations, contention rates, timeout counts, and time spent inside critical sections.
- Impact on throughput, `p95/p99`, and queued task counts.

Java offers `ThreadMXBean.findDeadlockedThreads()` to detect deadlocks involving monitors and supported ownable synchronizers. A `null` result **does not guarantee no deadlock** across all resource kinds, such as network waits, DB locks, or custom wait cycles. Moreover, heavy contention or long waits without cycles can still stall business operations.

### 8.1. Identifying Locks from Thread States

A practical approach:

1. Capture thread dumps/JFR during slowdowns, recording timestamp and load.
2. Group threads waiting on the same lock/condition; find the holding thread if available.
3. Inspect the owner's stack frames: is it doing logging, serialization, I/O, or callbacks inside advice?
4. Check advice ordering and which locks each component holds.
5. Shrink locked regions, move I/O outside locks, or add timeouts where contracts allow.
6. Re-measure wait time, hold time, throughput, and latency percentiles.

Caution: because thread pools continuously run new tasks, a thread dump at a slightly different moment may show a different task. Correlate via timestamps, trace IDs, and recording data rather than blaming a randomly sampled frame.

## 9. Investigating Off-Heap or OS-Level Resources

For long-held files/sockets/connections, heap dumps may show only Java wrappers without directly reflecting OS handle counts. Track additional metrics:

| Symptom | Data to Measure | Possible AOP Cause |
| --- | --- | --- |
| File descriptors climb steadily | FD count over time, open files/sockets | Advice opens sinks/streams per call without closing |
| Connection pool exhaustion | Active, idle, waiters, acquisition timeouts | Borrowing connections too long or missing return paths |
| Task/event queues bloat | Queue depth, enqueue rate, consumer rate | Advice produces events faster than sink drains |
| Abnormal thread count growth | Live threads, thread states, executor lifecycle | Advice spawns new executors/threads per call |
| Direct/native memory climbs | Native memory tracking, direct buffer stats | Buffers or native handles retained too long |
| Semaphore permits never recover | Available permits, waiters, error paths | An advice branch fails to release permits |

**Ownership** is the decisive fact. Match acquire/open points with release/close points across every path: success, failure, cancellation, timeout, and interruption. Some async tasks finish after around advice returns; transfer ownership explicitly instead of closing resources prematurely or leaving nobody responsible for closing them.

## 10. Diagnosing AOP Without Creating Additional Bugs

Adding advice to "observe everything" can itself introduce memory leaks, contention, or overhead. Minimum safeguards:

- Keep pointcuts narrow enough; avoid intercepting internal loggers, serializers, heap samplers, metric recorders, or diagnostic code itself.
- Prefer counting events, sizes, statuses, and durations. Do not retain raw request/result objects in long-lived collections "for later inspection".
- When logging errors, pick safe fields; avoid calling `toString()` or serializing whole objects while already running out of memory.
- Enforce hard bounds on buffers/caches/queues; expose metrics for drops/backpressure.
- Keep observers decoupled from directly mutating or retaining observed objects when possible, and manage listener lifecycles.
- Never throw new exceptions that mask business errors simply because telemetry failed.
- Evaluate logging under locks: observation calls can lengthen lock hold times and skew measurements.
- When cross-thread correlation is needed, create compact contexts, propagate explicitly per task, and clean up at exact scope boundaries.

## 11. Testing Protocol for Stateful/Resource-Managing Aspects

To avoid testing only the "happy path", build a test matrix:

| Case | Must Verify |
| --- | --- |
| Successful call | Correct result returned, released/closed exactly once |
| Business logic throws exception | Original error propagated, resources still cleaned up |
| Lock acquisition fails | No bogus unlock; context restored |
| Thread interrupted or task cancelled | Cleanup not skipped for already-acquired parts |
| Nested calls | Prior context restored without wiping outer scope |
| Concurrent threads | No corrupt shared state, races, or unnecessary contention |
| Logger/sink/serializer fails | No leaked locks or resources; auxiliary errors handled per policy |
| Sustained load over long duration | Live heap, FD count, threads, queues, and pools stay stable at expected load |
| Advice detached or object expires | No stale listeners/caches/registries holding expired instances or classloaders |

In Java, unit tests can simulate success, failures, and timeouts; sustained soak tests under steady load provide stronger evidence against suspected leaks. Use proper metrics to prove resource cleanup actually succeeded, rather than trusting a "closed" log message emitted before closing failed.

## 12. Common Mistakes and Fixes

**Mistake 1: saving all parameters for debugging.** Retains references to entire request graphs. Fix: record small, filtered, bounded snapshots; never hold raw objects without necessary ownership/lifecycle.

**Mistake 2: calling `remove()` after `proceed()`.** If `proceed()` throws, cleanup is skipped. Fix: place cleanup in `finally`, restoring prior context values on nested calls.

**Mistake 3: wrapping an entire advice in one lock.** Serializes even independent calls. Fix: identify exact shared state needing protection, lock the smallest correct critical section, and measure contention.

**Mistake 4: handling timeouts by retrying endlessly inside advice.** One request can tie up threads and extend resource hold times. Fix: apply deadlines, retry caps, and explicit failure policies.

**Mistake 5: closing everything when advice finishes.** Caller resources or lazy results may need to outlive the advice. Fix: clarify ownership and lifecycle contracts; close only resources owned by or explicitly delegated to the advice.

**Mistake 6: treating every heap increase as a memory leak.** JIT, bounded caches, and traffic shifts cause legitimate growth. Fix: compare live sets, GC roots, retained sizes, and load trends.

**Mistake 7: thinking `finally` removes all risk.** `finally` neither shortens lock hold times, prevents lock-order deadlocks, nor closes resources owned by other scopes. Fix: verify **ownership, ordering, duration, cancellation, and concurrency**.

**Mistake 8: enabling heavy profiling and concluding from those distorted numbers.** Frequent heap dumps and verbose logging can slow the app or alter the bug. Fix: gather low-overhead metrics first, pick safe times for deep inspection, and validate against realistic load.

## 13. Practical Checklist Before Shipping an Aspect

- [ ] Pointcuts match only intended sites without self-intercepting diagnostic code.
- [ ] Every reference stored in state has a bounded lifetime and eviction policy.
- [ ] Caches/queues are bounded and expose fullness/drop visibility.
- [ ] `ThreadLocal` is cleaned or restored in `finally`, including across nested calls.
- [ ] Locks protect only true critical sections; every acquire/unlock branch balances.
- [ ] Lock and advice ordering avoids circular waits; timeouts have explicit handling.
- [ ] Every file/socket/connection/span/permit has an owner responsible for closing it.
- [ ] Business errors and cleanup errors follow contracts without silently losing info.
- [ ] Tests cover success, exceptions, timeouts, interrupts, nested calls, and concurrency.
- [ ] After load tests, live heap, threads, FDs, queues, wait/hold times, and latency are tracked.

## Conclusion

In AOP, resource bugs typically lie in the **lifetime and scope** of injected behavior: retaining references longer than the call, holding locks across I/O, or forgetting context/resource cleanup on exception paths. Effective investigation starts by separating memory retention, contention, deadlocks, and resource exhaustion; next, finding the GC root or lock/resource owner; and finally matching acquisition paths against release paths.

A safe aspect requires clear pointcut scope, bounded state, reliable cleanup mechanisms, and empirical load-test evidence. When those are in place, AOP observability or protection can operate without silently exhausting resources or altering business semantics.
