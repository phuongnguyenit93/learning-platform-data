# Shared Aspects with Concurrent Invocations

An **aspect** in **Aspect-Oriented Programming (AOP)** can be applied to many join points and many invocations. If the **same aspect instance** is shared, its advice may execute **concurrently on multiple threads**. This commonly happens with concerns such as logging, tracing, metrics, authorization, caching, retry, transaction observation, and auditing.

**The problem is not that "sharing" is inherently dangerous**, but rather that multiple invocations access the **mutable state** of the aspect or its dependencies without an appropriate concurrency contract. A shared aspect that does not hold mutable state across invocations can easily be safe. Conversely, just a single field such as `currentUser`, `startedAt`, `lastRequest`, or `int count` can cause **data overwrites, inaccurate timing measurements, lost updates, or data leaks between users**.

Goals of this lesson:
- Understand the difference between **aspect instance scope** and **invocation scope**.
- Identify which fields/dependency paths are actually shared.
- Distinguish **race condition**, **visibility**, **atomicity**, **ordering**, and **reentrancy**.
- Choose **local variables**, **immutable objects**, **atomics**, **locks**, **state stores**, or **context propagation** according to the requirements.
- Preserve return values, exceptions, side effects, and security requirements when an aspect runs concurrently.
- Verify with a **standalone Java 17** example for two concurrent invocations on the same aspect instance: an unsafe counter loses an update, while an `AtomicInteger` counter produces the right result.

This lesson focuses on **AOP in general, both basic and advanced**. The examples use Java wrappers to express advice/continuation; not every AOP platform uses the same proxy mechanism, pointcut syntax, or instance lifecycle.

## 1. When is an aspect actually "shared"?

In AOP:
- An **Aspect** groups one or more pointcuts/advice for a concern.
- A **Join point** is a point in a program that can be intercepted.
- A **Pointcut** selects matching join points.
- **Advice** is the before, after, around, or other supported behavior.
- **Aspect instance scope/lifecycle** determines **which instance** runs advice for an invocation.
- An **Invocation** is a single execution through a specific interception point.

An aspect may be given a single shared instance for all matching calls, one instance per target, per executing object, per control flow, or another policy if the model supports it.

~~~text
Thread T1 ── invocation A ──┐
                            │
Thread T2 ── invocation B ──┼──> same SharedAspect instance
                            │        |
Thread T3 ── invocation C ──┘        +--> advice(...)
                                     +--> shared fields?
                                     +--> dependencies?
~~~

**One instance does not mean only one thread enters at a time.** Without locking or serialization, advice executions inside a shared object can interleave.

Nor should you assume that **an instance created per target will only see one thread**: a shared target can still receive many concurrent calls. Conversely, an aspect shared across many targets does not necessarily contain shared mutable state.

### 1.1 Instance scope differs from data scope

There are at least four scopes to separate:
1. **Per-invocation:** local variables, parameters, and context that live only for a single advice execution.
2. **Per-aspect-instance:** fields and dependencies stored on the instance; they outlive individual calls using that instance.
3. **Per-target/per-flow/per-principal:** state partitioned by object or business context, which may be stored inside or outside the aspect.
4. **External/global/distributed:** caches, metrics aggregators, databases, or stores shared across multiple instances/processes.

A concurrency problem is solved only when you identify **who actually reads/writes the same state**. A `private final Repository repository` may point to a shared mutable repository; `final` only makes the field reference unreassignable, not the target object immutable.

### 1.2 Shared aspect and singleton do not mean stateless

A shared instance can be:
- **Stateless:** the advice only reads args/current context, uses local variables, and emits events through a thread-safe sink.
- **Controlled stateful:** holds an `AtomicInteger`, an immutable policy snapshot, or a locked state machine.
- **Unsafe stateful:** stores `currentRequest` in a field to use after `proceed`, updates a mutable `HashMap` concurrently without protection, or increments an unsynchronized `int`.

How concerns are organized is not just about the number of objects created. If aspect A is stateless but calls service B, which has mutable state and is not thread-safe, the overall call path still faces race hazards.

## 2. Why can multiple invocations overlap?

Consider a shared around advice:

~~~text
around invocation:
    before()
    result = proceed()
    after(result)
    return result
~~~

While T1 is waiting on I/O inside `proceed()`, T2 can enter the **same advice instance** and execute another invocation. If `before` of both calls modifies the same field, the later invocation can alter data that the earlier invocation still needs.

A valid execution order:

~~~text
T1: before(A) ------ proceed(A) -------- after(A)
T2:       before(B) ------ proceed(B) ------ after(B)
                   ^ two invocations overlap
~~~

There is no guarantee that advice runs sequentially merely because it is a method on the same object. Interleaved log lines across threads do not prove a bug by themselves either. You must check **data invariants** and **per-invocation ordering**, rather than forcing every thread into an artificial total order.

## 3. Classic mistake: a field holding per-invocation state

Suppose a timing aspect looks like this:

~~~java
// BUGGY ILLUSTRATIVE SNIPPET: not a standalone runnable program.
class UnsafeTimingAspect {
    private long startedAtNanos;

    String around(java.util.function.Supplier<String> next) {
        startedAtNanos = System.nanoTime();
        try {
            return next.get();
        } finally {
            long elapsed = System.nanoTime() - startedAtNanos;
            record(elapsed);
        }
    }

    void record(long nanos) {
        // forward to metrics sink
    }
}
~~~

If T1 starts A and writes `startedAtNanos=t1`, and then T2 starts B and writes `startedAtNanos=t2`, when T1 finishes it will use **t2** as the baseline for A. This is wrong even though `System.nanoTime()` itself works properly.

**Fix using a per-invocation local variable**:

~~~java
// ILLUSTRATIVE SNIPPET: each stack frame has its own startedAtNanos.
class SafeTimingAspect {
    String around(java.util.function.Supplier<String> next) {
        long startedAtNanos = System.nanoTime();
        try {
            return next.get();
        } finally {
            long elapsed = System.nanoTime() - startedAtNanos;
            record(elapsed);
        }
    }

    void record(long nanos) {
        // the metrics sink is responsible for thread safety
    }
}
~~~

The variable `startedAtNanos` belongs to **each invocation** and cannot be overwritten in T1's frame by T2. For nested calls, each frame also has its own local variable. If `record` writes to a shared mutable sink, the sink still needs its own concurrency contract.

### 3.1 The same principle applies to identity and sensitive data

An even more dangerous mistake:

~~~text
aspect.currentUser = callerUser
proceed()
authorizeUsing(aspect.currentUser)
~~~

Invocation B can overwrite `currentUser` while invocation A is running, causing A's authorization check to use B's identity. **Never use a shared field to hold the current call's temporary principal/tenant/request payload.**

You must obtain the identity from the authenticated context of that specific invocation and carry it through the processing path via a reliable mechanism. If you need to cache policy per user, the key must include the appropriate **principal, action, resource, and version/expiry**; avoid mixing data across users/tenants.

## 4. Race condition, atomicity, visibility, and ordering

These four concepts are often lumped together as "thread safety", yet they address different problems.

### 4.1 Race condition

The outcome depends on the interleaving order of operations across multiple threads. For example, `calls++` on a shared field can lose updates because two threads both read the old value, both add one, and both write back.

~~~text
Initially calls = 0

T1 reads 0         T2 reads 0
T1 computes 1      T2 computes 1
T1 writes 1        T2 writes 1

Expected 2, actual may be only 1.
~~~

This is a **lost update**. Seeing 2 once in a test run does not mean the code is safe; a race may appear only under a different execution schedule.

### 4.2 Atomicity

An operation or group of operations must be observed as **indivisible** under its contract.

- `AtomicInteger.incrementAndGet()` is an increment operation with an atomicity guarantee for a single variable.
- `counter++` on a plain `int` does not perform an atomic read-modify-write.
- `volatile int counter` also **does not** make `counter++` atomic.
- For **multi-field** invariants, protecting each field with separate atomics does not necessarily guarantee that they change **together**.

For instance, if `successes + failures == attempts` must always hold in a published snapshot, three independent counters can be read at different interleaved instants. You must choose an appropriate snapshot/locking/immutable-state contract.

### 4.3 Visibility

A thread writing a new value does not mean other threads **immediately see it** without proper synchronization relationships under the **Java Memory Model (JMM)**. Mechanisms such as `synchronized`, atomics/volatiles under proper conditions, `Future.get()`, and concurrent library operations establish **happens-before** relationships according to their contracts.

**Do not fix races with `Thread.sleep(...)` or extra logging.** They may alter timing, but they are not a provably correct synchronization design.

### 4.4 Ordering

The compiler/JVM/CPU may perform optimizations and reordering within JMM boundaries. What must be established is the **observable order** across threads via synchronization primitives, rather than assuming source code across all threads is read as a single absolute global sequence.

An aspect reading a mutable policy with multiple fields needs a consistent snapshot to avoid:
- Reading a new `limit` with an old `policyVersion`.
- Reading `enabled` as true in before and false in after from two different configurations.
- Applying invocation A's tenant to B's data.

### 4.5 Deadlock and contention

Adding locks to prevent races can still introduce bugs:
- **Deadlock:** aspect A holds L1 then calls B which needs L2; another thread holds L2 then calls A which needs L1.
- **Lock convoy/contention:** a global lock around `proceed()` serializes all requests; this is especially severe when the target performs I/O.
- **Reentrancy:** advice on the same thread re-enters another chain; locks or state machines must account for this.
- **Starvation:** a group of threads is repeatedly prevented from executing a critical section.

Do not lock an entire invocation just to increment a counter. When sufficient, protect only a **small state update**, and let `proceed` run outside the lock.

## 5. Table for choosing state storage techniques

| Need | Approach | Limits to remember |
| --- | --- | --- |
| Start time of an invocation | Local variable | Does not span async completion unless context is properly carried |
| Read-only configuration | Shared immutable object | Referenced inner objects must also be immutable by contract |
| Dynamic feature toggles | `AtomicReference<Policy>` or appropriate volatile value | Snapshot must be consistent; do not mutate individual fields separately |
| Exact attempt count on one JVM | `AtomicInteger` / `AtomicLong` | Instance-scoped; not automatically a cluster-wide total |
| High-contention metric totals | `LongAdder` | `sum()` under contention is not an atomic global snapshot |
| Key-to-state mapping | `ConcurrentHashMap` with appropriate atomic operations | A sequence of multiple operations/map entries is not automatically a transaction |
| Multi-field state machine | `synchronized`, lock, or immutable CAS state | Must preserve invariants across the entire group of fields |
| Logical request context | Explicit context, immutable snapshot | Thread-local does not automatically follow async or remote requests |
| Cluster-wide cache/rate limit | Dedicated store/distributed coordination | Must choose consistency, TTL, partitioning, and failure modes |
| Per-target state | Per-target instance or domain-keyed registry | A single target can still be called by multiple threads concurrently |
| Logging/metrics channel | Sink with a thread-safe contract | Do not assume every logger/exporter automatically provides the same guarantees |

There is no single "best concurrency choice" for every aspect. The option depends on **the invariants to preserve**, speed, contention, lifecycle, and operational explainability.

## 6. Java 17 example: two concurrent invocations, one aspect instance, deterministic results

The example below has **two concurrent invocations** passing through the **same aspect instance**. One aspect stores an `int` counter and intentionally synchronizes both threads' reads using a `CyclicBarrier` to demonstrate a **lost update** deterministically. Another aspect uses `AtomicInteger` to count attempts accurately. A stateless aspect uses only a per-invocation local `label`.

**Important:** `CyclicBarrier` inside `UnsafeCounterAspect` is a **test harness device to force interleaving**, never a technique to use in production advice; if only one call arrives, a two-party barrier will block forever. Using the barrier ensures **both tasks have read the same stale value before either writes**, allowing the incorrect result to be observed deterministically.

Save the file `SharedAspectConcurrencyDemo.java`:

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class SharedAspectConcurrencyDemo {
    @FunctionalInterface
    interface Work {
        String execute(String id);
    }

    static final class Business implements Work {
        @Override
        public String execute(String id) {
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("bad request");
            }
            return "ok:" + id;
        }
    }

    // For 2-thread demo only: intentionally produces a lost update.
    static final class UnsafeCounterAspect {
        private int calls;
        private final CyclicBarrier bothHaveRead = new CyclicBarrier(2);

        void before() {
            int previouslySeen = calls;

            try {
                bothHaveRead.await();
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(error);
            } catch (BrokenBarrierException error) {
                throw new IllegalStateException(error);
            }

            calls = previouslySeen + 1;
        }

        int calls() {
            return calls;
        }
    }

    // One shared instance, but updates count atomically.
    static final class SafeCounterAspect {
        private final AtomicInteger attempts = new AtomicInteger();

        String around(Supplier<String> proceed) {
            attempts.incrementAndGet();
            return proceed.get();
        }

        int attempts() {
            return attempts.get();
        }
    }

    // Stateless: each invocation has its own local variable.
    static final class StatelessLabelAspect {
        String around(String id, Supplier<String> proceed) {
            String localLabel = "[" + id + "]";
            return localLabel + proceed.get();
        }
    }

    static Work withAll(
            Work target,
            UnsafeCounterAspect unsafe,
            SafeCounterAspect safe,
            StatelessLabelAspect labels) {
        return id -> {
            unsafe.before();
            return labels.around(
                    id, () -> safe.around(() -> target.execute(id)));
        };
    }

    static Work withoutUnsafe(
            Work target,
            SafeCounterAspect safe,
            StatelessLabelAspect labels) {
        return id -> labels.around(
                id, () -> safe.around(() -> target.execute(id)));
    }

    public static void main(String[] args) throws Exception {
        Work target = new Business();

        UnsafeCounterAspect unsafe = new UnsafeCounterAspect();
        SafeCounterAspect safe = new SafeCounterAspect();
        StatelessLabelAspect labels = new StatelessLabelAspect();

        Work shared = withAll(target, unsafe, safe, labels);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<String> first =
                    executor.submit(() -> shared.execute("A"));
            Future<String> second =
                    executor.submit(() -> shared.execute("B"));

            // Collect Futures in submission order, independent of thread scheduling.
            System.out.println("RESULT " + first.get());
            System.out.println("RESULT " + second.get());
        } finally {
            executor.shutdownNow();
        }

        System.out.println("UNSAFE calls=" + unsafe.calls());
        System.out.println("SAFE attempts=" + safe.attempts());

        // Error path uses the same safe/labels, without the demo barrier.
        Work safeOnly = withoutUnsafe(target, safe, labels);
        System.out.println("CASE error");
        try {
            safeOnly.execute("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        System.out.println("SAFE attempts=" + safe.attempts());
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac SharedAspectConcurrencyDemo.java
java SharedAspectConcurrencyDemo
~~~

Stdout is determined by the code and the two `Future.get()` calls:

~~~text
RESULT [A]ok:A
RESULT [B]ok:B
UNSAFE calls=1
SAFE attempts=2
CASE error
CALLER bad request
SAFE attempts=3
~~~

### 6.1 Why does the unsafe counter equal 1?

In `UnsafeCounterAspect.before()`:
1. T1 reads `calls=0` into `previouslySeen`.
2. T2 reads `calls=0` into `previouslySeen`.
3. The barrier lets both pass after **both have read**.
4. T1 writes `1`; T2 also writes `1`, yielding a final value of `1` regardless of order.
5. `Future.get()` completion lets the main thread observe the tasks' actions under the concurrent library contract.

In production without a barrier, `calls++` might sometimes yield 2 and sometimes lose an update. The scenario is constructed to **prove the schedule that causes a lost update**, not to predict that every real run always loses exactly one update.

### 6.2 Why does the safe counter equal 2 and then 3?

`SafeCounterAspect` holds **one** `AtomicInteger`. Both T1 and T2 call `incrementAndGet()`, the two increments are atomically synchronized, so after both finish, `attempts=2`.

Then `safeOnly.execute("bad")` also goes through the **same safe instance**, incrementing to 3 **before the target throws an exception**. Therefore this is an **attempts** counter, not a successes counter. If you want to count successes, increment after `proceed.get()` returns normally and name the metric appropriately.

### 6.3 Why are results A and B not mixed?

`StatelessLabelAspect` creates `localLabel` on the **invocation's stack frame**. T1 holds `[A]`, T2 holds `[B]`, and there is no mutable field like `lastId` for the two threads to contend over. A single `labels` instance is shared by both and the results remain correct.

`Future.get()` is called in the order `first`, `second` so stdout has an **intentional** order, without assuming task A finishes before task B.

### 6.4 This is simulated AOP, not global weaving

The program uses **wrappers** to assemble an advice chain onto `Work.execute`. It does not declare a weaver's pointcut or instrument `Business` bytecode. If code calls `target.execute(...)` directly, it **bypasses the wrappers**. In a model that weaves method execution directly, the set of join points may differ.

The safety of `AtomicInteger` does not depend on AOP syntax; it is a property of state updates in Java. It is the scope of advice application that determines **which calls get counted**.

## 7. Around advice, `proceed`, and per-invocation state

An around advice often needs to remember:
- Start timestamp.
- Retry count within this **logical call**.
- Tracing context.
- A status recorded upon completion.
- Information for cleanup in `finally`.

If all this data belongs to a single invocation, using locals/closures is usually simplest:

~~~java
// ILLUSTRATIVE SNIPPET, not a standalone runnable class.
String around(java.util.function.Supplier<String> proceed) {
    long start = System.nanoTime();
    try {
        return proceed.get();
    } finally {
        long duration = System.nanoTime() - start;
        emitLatency(duration);
    }
}
~~~

`finally` runs when `proceed` returns normally or throws a synchronous exception, making it suitable for cleanup around **synchronous** processing. If the method returns a `CompletionStage` immediately, `finally` may run **before the asynchronous work completes**. To measure end-to-end completion, you must attach handling to a completion hook or appropriate async API.

### 7.1 Do not use a shared field as a continuation

Wrong approach:

~~~text
aspect.currentProceed = thisInvocation.proceed
aspect.currentArgs = args
...
aspect.currentProceed()
~~~

T2 can overwrite `currentProceed` while T1 holds the aspect instance, causing T1 to resume T2's call or use the wrong args. This is a severe bug for both correctness and security.

Each invocation should keep its continuation/args/context in **parameters or local state**, unless a clearly designed state holder with proper keying/scoping and synchronization is used.

### 7.2 Multiple proceeds and retry

In some AOP models, an around advice can invoke the continuation multiple times. Each call may repeat business logic, side effects, transactions, or inner advice. If retry is needed:
- Attempt count state should belong to a defined **logical request** or workflow.
- Use deadlines and attempt limits.
- Classify transient errors; do not retry indefinitely.
- Distinguish `requestCount`, `attemptCount`, and `executionCount`.
- Require idempotency/deduplication if the operation has side effects.
- Check the ordering of `Retry(Transaction(Target))` versus `Transaction(Retry(Target))`.

A thread-safe shared counter can still **count the wrong unit** if placed at the wrong point in the advice chain.

## 8. Concurrency does not mean every advice runs at the exact same instant

An aspect may perform a blocking operation, yet you should not assume the entire system is serialized. Consider the boundaries:
- Advice uses shared state and locks around a small update.
- Advice calls `proceed` involving slow I/O.
- Another outer interceptor may short-circuit.
- A callback from the target may re-enter the advice on the same or a different thread.
- A logger/exporter has an internal queue and background thread.

Example chain:

~~~text
Authorization(Cache(Metrics(Target)))
~~~

If Cache returns a hit, the inner Metrics advice is never entered. Being **thread-safe** does not make Metrics automatically observe cache hits. If Auth uses an unpartitioned shared boolean `lastAllowed`, a cache hit might even reuse another caller's authorization.

Therefore testing must cover both **concurrency correctness** and **coverage correctness**: the right invocations enter, in the right order/branch, with state at the right scope.

## 9. Choosing AtomicInteger, LongAdder, locks, or immutable snapshots?

### 9.1 AtomicInteger for a single exact counter

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class AttemptCounter {
    private final AtomicInteger attempts = new AtomicInteger();

    int recordAttempt() {
        return attempts.incrementAndGet();
    }

    int snapshot() {
        return attempts.get();
    }
}
~~~

This is a **standalone declaration snippet**. `incrementAndGet` has a linearization point and returns the new value; it fits when an update order on a single variable is needed. Across multiple JVMs, each object counts **within its instance/JVM scope**, not as a distributed counter.

### 9.2 LongAdder for high-contention statistics

~~~java
import java.util.concurrent.atomic.LongAdder;

final class ThroughputCounter {
    private final LongAdder attempts = new LongAdder();

    void increment() {
        attempts.increment();
    }

    long approximateSnapshot() {
        return attempts.sum();
    }
}
~~~

This is a **separate snippet** and does not replace the class in the demo. `LongAdder` is optimized for heavily contended updates; `sum()` under concurrent writes **is not a strictly atomic snapshot**. Do not use it when allocating unique IDs or requiring exact counts at every interleaved instant.

### 9.3 Locks for multi-field invariants

A circuit breaker state machine may concurrently update `status`, `failures`, and `openedAt`. If fields must stay consistent like an in-memory transaction, you need locking or proper CAS transitions on immutable state. Simply adding `volatile` to individual fields does not guarantee the whole invariant.

**Avoid holding a lock while calling `proceed` or uncontrolled services**, as that can cause deadlocks, reentrancy issues, and extreme contention. Typically, perform short state updates inside the guarded region, then invoke business logic outside the lock.

### 9.4 Immutable dynamic configuration

If advice needs a policy that can change:

~~~java
record Policy(boolean traceEnabled, int limit) {}

java.util.concurrent.atomic.AtomicReference<Policy> current =
        new java.util.concurrent.atomic.AtomicReference<>(
                new Policy(false, 100));
~~~

This is a **declaration snippet** placed in the appropriate class or method context. An invocation can read `Policy policy = current.get()` **once**, then use that snapshot throughout processing. This avoids reading an old trace flag first and a new limit later when logic requires them to belong together.

New configuration must be validated before publishing; `AtomicReference` does not make a mutable object stored inside it thread-safe.

## 10. ThreadLocal, context, and security in thread pools

A familiar approach is using `ThreadLocal` to hold a correlation ID. However, `ThreadLocal` is **per Java thread**, not per logical request. Thread pools can reuse threads for different requests, and an async request can hop across multiple threads.

If cleanup is forgotten, user B can read user A's stale context. If tokens or secrets are stored, the consequences are far more severe than a wrong log line.

Context management pattern:

~~~java
// ILLUSTRATIVE SNIPPET: TRACE_ID is declared in the same class.
static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

static void withTrace(String id, Runnable action) {
    String previous = TRACE_ID.get();
    TRACE_ID.set(id);
    try {
        action.run();
    } finally {
        if (previous == null) {
            TRACE_ID.remove();
        } else {
            TRACE_ID.set(previous);
        }
    }
}
~~~

Restoring `previous` keeps nested scopes accurate when an advice re-enters. Do not just call `set(null)` and assume no resource remains; `remove()` expresses the intent to clear the thread's value when there is no outer scope.

**Important:** the code above does not automatically propagate context to tasks executed on another executor. For async execution, you must choose a supported context propagation mechanism and pass **minimal data**, without retaining full HTTP requests, user objects, or secrets beyond their needed lifetime.

### 10.1 ThreadLocal is not a general fix for shared-field races

Moving `currentUser` from an aspect field to a `ThreadLocal` may prevent two threads from overwriting each other **during a synchronous segment**, yet it does not solve:
- Async completion on another thread.
- A scheduler reusing the thread for another request.
- Nested invocations with different contexts.
- Context needing cleanup after cancellation.
- Data propagation across process/remote calls.

Whenever possible, **passing context as a parameter** or invocation snapshot remains easier to prove correct.

## 11. Reentrancy: one call can trigger the same advice again

A LoggingAspect with an overly broad pointcut might call `Logger.write()`, while `write()` is also matched by the pointcut:

~~~text
Business -> LoggingAdvice
              |
              v
           Logger.write()
              |
              v
           LoggingAdvice (again)
              |
              +--> ...
~~~

This can cause infinite recursion even on **one thread**. With multiple threads, events can multiply faster and overwhelm shared buffers/queues.

**Preferred solution:** exclude infrastructure helpers/sinks from general observation advice, or use a low-level sink that does not re-enter the same proxy/weaving path. Do not use a guard flag to skip mandatory authorization, validation, or auditing.

If using a reentrancy guard for a concern **that is allowed to shed**, restore context in `finally` and account for async/thread pools. A thread-based guard will not stop a cycle that passes through a queue/remote service and returns on another thread.

### 11.1 Reentrancy differs from concurrent invocation

- **Concurrency:** T1 and T2 enter the same aspect instance.
- **Reentrancy:** one invocation triggers a nested call back into the advice before the outer invocation finishes.
- **Recursion:** a call path returns to itself; it may have a valid base case or be infinite.

An aspect can be thread-safe for multiple threads yet **not reentrant-safe**. For example, `ReentrantLock` allows the same thread to re-acquire the lock, yet the advice's state machine can still be overwritten or branch into invalid logic.

## 12. Per-target stateful aspects can still be called concurrently

~~~text
Target A ----> Aspect instance A [counter A]
Target B ----> Aspect instance B [counter B]
~~~

Partitioning state by target prevents A and B from trampling each other's data. However, if target A is shared by multiple threads, counter A is still shared mutable state. Per-target **is not automatically per-invocation** and does not guarantee thread safety.

Questions to ask:
- Can multiple proxies point to one target? Should state be **per-proxy** or **per-target**?
- Should two objects representing the same logical account **share** a rate limit?
- Is state keyed by **object identity** or business ID?
- Can the target object be garbage collected, or does the registry retain strong references forever?
- When upgrading a target/aspect version, is old state migrated or reset?
- If cluster-wide state is needed, is one aspect instance inside a single JVM enough?

Do not use an unbounded `Map<Target, State>` without lifecycle/eviction. If the map holds strong references, it can keep targets alive and leak memory; even with weak keys, you must check whether values reference back to keys.

## 13. Mutable data outside the aspect

An advice may look stateless:

~~~text
around invocation:
    policy.check(args)
    metrics.increment()
    return proceed()
~~~

Yet `policy` and `metrics` are dependencies. If they use a `HashMap`, `ArrayList`, or unsynchronized mutable counter inside a shared object, the call path is still unsafe.

You must inspect the **entire chain**:
1. Aspect instance and fields.
2. Reused helpers.
3. Metrics/logging/cache stores.
4. Callbacks and event listeners.
5. Context/`ThreadLocal`.
6. Target and internal target state (if the advice calls into it).
7. Any global/static registry or class loader scope.

**Using `final` on references** helps keep the reference structure immutable, but does not automatically resolve mutable state inside the referenced object.

## 14. Metrics scope across multiple concurrent aspects

A system might have:

~~~text
Metrics(Retry(Transaction(Business)))
Retry(Transaction(Metrics(Business)))
~~~

In the first layout, Metrics can count **logical calls** and measure total duration across multiple attempts. In the second layout, Metrics can count **each attempt**, depending on the tool's continuation boundary.

Under concurrent requests, a thread-safe counter only guarantees **no lost updates**. It cannot automatically ensure **counting the right unit** if placed at the wrong spot.

Metric names should be explicit:
- `incoming_requests`: requests crossing the chosen boundary.
- `attempts`: total tries, possibly including retries.
- `successful_calls`: invocations returning normally as defined.
- `target_executions`: times the real target was entered.
- `cache_hits`: responses served from cache, possibly without running the target.
- `completed_operations`: business or async completion, not merely returning a future.

If an outer cache short-circuits, an inner metric will not run; if logging uses a thread-local trace ID left over from a prior request, attribution may be wrong despite atomic counters.

## 15. Concurrency, exceptions, and cleanup

A shared aspect may simultaneously handle T1's success path and T2's failure path. Therefore:
- Do not store a shared `lastException` as the error info of the current invocation.
- Do not store `success=true` in an aspect field and read it in `finally` if another invocation can overwrite it.
- Use `try/finally` for **per-invocation** cleanup.
- If advice throws an exception, do not accidentally mask the original exception, especially from optional logging/exporters.
- If checked exceptions or return types are transformed by advice, obey the method contract.
- Do not alter return values or exceptions just to "work around a race" if doing so violates business semantics.

For methods returning `CompletionStage`, the advice segment right after receiving the stage **is not necessarily the end of the work**. To record errors or latency of async work, attach handling properly to completion callbacks and propagation instead of parking temporary state in a shared field while awaiting the callback.

### 15.1 Difference between fail-open and fail-closed

An optional logging/metrics concern may have a policy to **ignore recording failures when the sink fails**, whereas an authorization or mandatory audit aspect has a different contract. Do not use the same `try/catch` swallowing all errors across all concerns.

If a security policy must fail-closed, a race on a shared mutable flag leading to "allow" when verification fails is a critical vulnerability. Security rules must be independent of accidental state from a prior invocation.

## 16. Testing strategy for concurrent advice

A single-threaded test can pass thousands of times without uncovering a race. You must test:

| Case | What to prove |
| --- | --- |
| Multiple threads sharing an aspect instance | Invocation-local state is not overwritten |
| Simple counter | Total attempts suffer no lost updates |
| Returning A/B values simultaneously | Args/results are not swapped between two callers |
| Target throws in one thread | Error state does not leak to other threads |
| Nested invocations | Local context is not overwritten by nested calls |
| Config snapshot mid-call | Each invocation uses a consistent policy |
| Same target, multiple callers | Per-target state is properly synchronized |
| Thread pool reuse | No leftover context/user from a prior request |
| Async completion on another thread | Tracing/cleanup occurs at the right time with right context |
| Multiple retries | No miscounting against metric definition |
| Cache hit/short-circuit | Coverage and security are not bypassed |
| Logging sink failure | No reentrancy loop or log storm |
| Different lock orders | No deadlock |
| Multiple JVMs | Local state and distributed aggregates are distinguished |
| New aspect rollout | Old state migrates/resets per policy without mixing versions |
| Sensitive input | Tokens/PII are not logged or retained outside contract |

### 16.1 Using synchronization points to reproduce races deterministically

`CountDownLatch`, `CyclicBarrier`, and `Future.get()` help write tests with explicit interleaving points rather than relying on scheduler luck. However, **never insert a mandatory two-party barrier into production advice**: an isolated request would block forever.

To test real code, use stress tests with many iterations, assertions over **final invariants**, appropriate race testing, and thread dump inspection when deadlocks are suspected. A test seeing logs in order does not replace checking the data.

### 16.2 Do not impose useless total ordering requirements

Two independent invocations may complete in the order B then A. What must hold is:
- A's result belongs to A, B's result belongs to B.
- **Per-invocation** advice ordering matches the contract.
- Shared counters/state satisfy invariants.
- No context or data leaks.
- Business-related operations (transactions/orders) are synchronized appropriately.

Unless the application **truly requires a global total order**, do not place a global lock around all advice just to make logs appear in neat rows.

## 17. Shared aspect design checklist

Before deploying a shared aspect:

- [ ] Determine whether the aspect is instantiated **once, per target, per flow, or another scope**.
- [ ] Identify **which threads** can enter the instance concurrently.
- [ ] List all instance/static fields and mutable dependencies.
- [ ] Move request-local data into parameters/locals/immutable context.
- [ ] Never store principal/tenant/current request in a temporary shared field.
- [ ] Choose atomics/locks/immutable snapshots for state that truly must be shared.
- [ ] Do not mistake `volatile` for guaranteeing `counter++` atomicity.
- [ ] For multiple fields, design invariants and consistent snapshot reads.
- [ ] Do not hold locks while calling `proceed` or uncontrolled external callbacks.
- [ ] Know whether metrics count requests, attempts, executions, or successes.
- [ ] If using `ThreadLocal`, restore/remove in `finally` and verify async behavior.
- [ ] Ensure pointcuts do not intercept loggers/metric sinks and cause recursion.
- [ ] Bound caches/registries and manage retention, eviction, and memory.
- [ ] Do not assume one `AtomicInteger` solves cluster-wide state.
- [ ] Test concurrency, reentrancy, exceptions, cancellation, and short-circuiting.
- [ ] Measure overhead/lock contention and observability infrastructure behavior.
- [ ] Verify security policies and auditing cannot be bypassed.
- [ ] Have error detection, rollback, and aspect version verification during deployment.

## 18. Common misconceptions

1. **"One aspect instance means advice automatically runs sequentially."** No: multiple threads can enter the same object.
2. **"A stateless aspect has no side effects."** No: it can emit logs/metrics while holding no mutable invocation state.
3. **"A `final` field means the dependency is thread-safe."** False if the referenced object is still mutable.
4. **"`volatile int x; x++` is atomic."** False: incrementing consists of multiple steps.
5. **"An `AtomicInteger` counter is a cluster-wide metric."** No if each JVM has its own instance.
6. **"`LongAdder` always gives an exact instantaneous snapshot."** Not while increments are actively running.
7. **"Per-target means single-threaded."** A shared target still receives concurrent calls.
8. **"Using `ThreadLocal` is per-request in every system."** Thread pools/async break that assumption.
9. **"Just wrapping `proceed` with `synchronized` solves everything."** It can cause contention and deadlock.
10. **"T1's later step will surely use T1's `startedAt`."** Not if the timestamp is stored in a shared field.
11. **"Only one after advice runs at a time."** Multiple invocations can enter after/error/finally concurrently.
12. **"Out-of-order concurrent logs mean corrupted data."** Check invariants rather than inferring from interleaved logs.
13. **"Retry only needs atomic attempt counting."** Idempotency and transaction boundaries also matter.
14. **"Async return means the work is complete."** Usually not; you need the proper completion hook.
15. **"A guard skipping re-entrant advice fits every concern."** It can skip mandatory security/auditing.
16. **"No race seen on the first test run means it is safe."** A race may require a rare interleaving.
17. **"Picking `ConcurrentHashMap` makes multi-step operations atomic."** No: use update/protection primitives matching the contract.
18. **"Fewer aspect instances is always faster."** Contention on shared mutable state can outweigh instance creation/storage cost.
19. **"Re-reading config multiple times in one request is always good."** It can produce a request with half-old, half-new policy.
20. **"Protecting a counter protects the entire business contract."** You also need proper coverage, results/exceptions, side effects, privacy, and scope.

## 19. Review questions

**Question 1.** A single aspect instance is shared by 100 threads; its advice only computes duration using a local variable and calls a thread-safe metrics sink. Is this a reasonable design?

**Answer:** It can be reasonable. Local variables are not overwritten by other invocations; the metrics sink must genuinely uphold its thread-safety contract, and the measurement boundary must fit sync/async behavior.

**Question 2.** Why doesn't incrementing `volatile int calls` with `calls++` solve lost updates?

**Answer:** `volatile` provides visibility/ordering under JMM rules, but read-modify-write does not become a single atomic operation. Use `AtomicInteger.incrementAndGet()` or proper synchronization.

**Question 3.** There is a per-target aspect with a counter on target A, and multiple threads call A concurrently. Does the counter need synchronization?

**Answer:** Yes, if accurate updates are required. Per-target only partitions state between A and B, not between threads calling the same target A.

**Question 4.** A stateless aspect calls a helper that writes to a shared mutable `HashMap` without locking. Is the whole program safe?

**Answer:** You cannot conclude it is safe. Statelessness in the aspect itself does not replace thread-safety in the called dependency.

**Question 5.** If advice uses `ThreadLocal` for a correlation ID and then processes async work via a thread pool, is the ID preserved automatically?

**Answer:** No. You must use an appropriate context propagation mechanism and clean up upon completion, including on cancellation/error.

**Question 6.** In the example, both concurrent calls finished yet `unsafe.calls() == 1`. What is proven?

**Answer:** A lost update caused by both invocations reading 0 and both writing 1. `Future.get()` does not make prior update steps atomic; it only waits for and observes task results.

**Question 7.** A `SafeCounterAspect` increments `attempts` before `proceed`, and the target throws an exception. Does the counter increment?

**Answer:** Yes. Because this is a counter for **attempts**, not successes; a call entering the aspect and then throwing is still an attempt.

**Question 8.** If Metrics is inside Cache and a cache hit returns early, will an `AtomicInteger` automatically count the cache hit?

**Answer:** No. The inner advice is not called on that branch. Thread-safety does not substitute for proper interception placement.

**Question 9.** A shared `AuthorizationAspect` keeps a `currentUser` field per invocation. What is the risk?

**Answer:** Another user can overwrite the field under concurrency, causing wrong authorization checks or data leaks. Identity must belong to the invocation context and be verified from a trusted source.

**Question 10.** When should you use `LongAdder` instead of `AtomicLong`?

**Answer:** When the goal is high-contention total statistics and `sum()` snapshot semantics are acceptable; do not use `LongAdder` if you need sequential IDs or per-return-value atomicity.

## 20. Conclusion

**Shared aspects under concurrent invocations** are a normal design in AOP, provided the call paths have clear state-sharing contracts:

1. **Keep per-invocation data in locals/immutable context**, never placing `currentRequest` or `startedAt` in shared fields.
2. **Share state deliberately**, choosing atomics, locks, state stores, or immutable snapshots based on the invariants to maintain.
3. **Distinguish scopes and measurement units**: per-instance, per-target, per-request, per-thread, and cluster-wide are not synonymous.
4. **Examine dependencies and lifecycles as well**: `ThreadLocal`, async execution, proxy bypass, reentrancy, caches, logging sinks, and generated advice can all alter concurrency assumptions.
5. **Test interleavings, outcomes, and security**: seeing a program return a result once is not enough.

Remember: **a shared aspect does not have to hold shared mutable state; when shared state is truly needed, prove concurrency correctness through data structures, invariants, and tests rather than relying on accidental execution schedules.**
