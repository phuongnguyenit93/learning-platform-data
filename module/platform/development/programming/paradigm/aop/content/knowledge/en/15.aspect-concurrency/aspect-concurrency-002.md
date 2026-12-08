# Mutable Variables, Data Races, and Visibility in AOP

## 1. An aspect can serve multiple threads

In **Aspect-Oriented Programming (AOP)**, an aspect describes a cross-cutting concern through **pointcuts** (rules selecting join points) and **advice** (applied logic). Logging, tracing, authorization, metrics, caching, retry, or auditing can be triggered by many concurrent invocations. If the same **aspect/interceptor instance** holds **mutable fields**, calls arriving from multiple threads can read and write the same state.

~~~text
Thread A -> Target.method -> Shared aspect object
                                  |
                                  +-- mutable counter
                                  +-- mutable cache
                                  +-- current request field
                                  |
Thread B -> Target.method --------+
~~~

Four distinct questions must be understood:

1. **Mutability:** can state change after initialization?
2. **Data race:** do conflicting memory accesses lack an appropriate synchronization relationship?
3. **Visibility/ordering:** are other threads guaranteed to see writes that already occurred under the **Java Memory Model (JMM)**?
4. **Atomicity:** is an operation such as incrementing a counter or checking-then-updating performed as a logically uninterruptible step?

Beyond data races, there are **business-level race conditions**, where individual operations are thread-safe yet a check-then-act sequence is not protected as a unit.

**Key point:** AOP does not make advice thread-safe on its own. Having bytecode woven, proxies created, or pointcuts matched accurately does not eliminate Java's concurrency rules.

This lesson presents AOP in general and does not assume every runtime uses a singleton aspect instance. Java 17 is used for standalone demos without requiring a specific AOP compiler.

## 2. Classifying state in an AOP invocation

| Where state is kept | Example | Consequence |
|---|---|---|
| Local inside an advice invocation | `startNanos`, local attempt index | Each invocation has its own locals; referenced objects may still be shared |
| Field on aspect/interceptor | `calls`, `currentActor`, `Map` | If aspect instance is shared, multiple threads share it |
| Field on target | `balance`, mutable list | May be manipulated by multiple threads regardless of weaving style |
| Collaborator of aspect | logger buffer, cache service | May be mutable even if the field reference is `final` |
| Static/global state | static counter, registry | May be shared across multiple instances |
| `ThreadLocal` | per-thread request context | Has its own lifecycle and propagation; does not automatically follow async tasks |

A **`final` reference** pointing to a mutable object still does not guarantee the object is immutable:

~~~java
final List<String> events = new ArrayList<>();
~~~

This is an illustrative snippet requiring imports and class context. `final` prevents reassigning the field reference after valid initialization, yet `ArrayList` can still be mutated by multiple threads and is not thread-safe under concurrent use without synchronization.

### 2.1. Local variables do not make a shared object local

~~~java
List<String> localRef = sharedList;
localRef.add("event");
~~~

The variable `localRef` is per-invocation, yet threads can still mutate **`sharedList`** simultaneously. You must inspect the **object graph**, not just where the reference variable is declared.

### 2.2. Stateless advice is a useful default

If an advice only accepts arguments, measures duration with local variables, invokes `proceed`, and writes to a properly designed thread-safe logger, concurrency review is much simpler than dealing with mutable fields like `lastUser`, `lastStartTime`, or `currentRequest`.

However, an advice with no mutable fields can still use a **shared target** or an unsafe **mutable collaborator**.

## 3. Data race vs. race condition

Example of a **data race**:

~~~java
int calls;

void before() {
    calls++;
}
~~~

Multiple threads increment a field without synchronization; conflicting read/write memory accesses may lack a happens-before relationship. The result can lose updates.

Example of a **logical race condition**:

~~~text
Thread A: account.hasFunds(100) -> true
Thread B: account.hasFunds(100) -> true
Thread A: account.withdraw(100)
Thread B: account.withdraw(100)
~~~

Even if `hasFunds` and `withdraw` are **individually** `synchronized`, that does not atomically protect the entire check-then-withdraw sequence. If the invariant is "never overdraw the balance", a proper operation or transaction is required at the layer owning that invariant.

The same happens in advice:

- Rate limiting checks a counter and then increments it.
- Caching checks for a miss, calls target, and puts the result.
- Deduplication reads state and then writes a marker.
- Security checks resource state and then proceeds to update.
- Retry logic reads a shared attempt number and mutates it.
- Metrics update multiple fields that must stay consistent.

**Individually thread-safe operations do not automatically turn a multi-step workflow into an atomic one.**

## 4. Lost updates on counter increments

The expression:

~~~java
calls++;
~~~

means reading the old value, computing old plus one, and writing it back. Two threads can interleave:

~~~text
calls = 0
A reads calls = 0
B reads calls = 0
A computes 1
B computes 1
A writes 1
B writes 1
Result: calls = 1 despite two calls
~~~

If an aspect uses `calls` to count invocations, the metric will undercount. If it uses it to control retry limits or access quotas, the bug can corrupt business decisions.

### 4.1. Using volatile can still lose updates

~~~java
volatile int calls;

void before() {
    calls++;
}
~~~

`volatile` provides visibility and ordering guarantees, yet **does not merge read–modify–write into an atomic operation**. Two threads can still both read 0 and write 1.

This is the most important boundary of the topic: **visibility does not equal atomicity**.

## 5. Java Memory Model and happens-before

The **Java Memory Model** describes relationships between actions across threads, recognized synchronization actions, and what values reads can observe. The **happens-before** concept lets us reason about when a write is guaranteed to be visible to another read given the proper relationship.

Typical happens-before sources:

- Program order between actions in the same thread under JMM rules.
- Unlocking a monitor followed by a subsequent lock on the **same monitor**.
- A `volatile` write followed by a corresponding `volatile` read in synchronization order.
- `Thread.start` and `Thread.join` under JMM rules.
- Concurrent APIs with memory-consistency effects, such as `Future.get`, `CountDownLatch`, and concurrent collections per their contracts.
- Safe publication of objects via `synchronized`, `volatile`, or properly constructed `final` fields.

**Do not think of "happens-before" as a single wall-clock timeline.** It is a semantic relation in the memory model.

### 5.1. When happens-before is missing

A thread can read stale state or observe values the code never intended under unsynchronized execution. The compiler/JIT/CPU may optimize within JMM bounds; never assume writes will naturally show up in time just because a program runs long enough.

Nor should you misstate that "Java always keeps a permanent copy per thread." The accurate statement is that **required visibility guarantees are absent** when shared mutable state is misused.

### 5.2. Happens-before is not enough to protect compound invariants

One `volatile` field can safely publish an immutable config snapshot, yet three separate `volatile` fields can be read at different moments, failing to form a consistent snapshot.

A shared invariant involving `balance + pending + version` usually needs a lock or an atomic immutable state transition, not just fields marked `volatile`.

## 6. Using volatile in the right place

Stop flag example:

~~~java
private volatile boolean stopped;

void stop() {
    stopped = true;
}

void runLoop() {
    while (!stopped) {
        // Periodically check the stop condition.
    }
}
~~~

This is illustrative code, not a standalone program. `volatile` supports visibility/ordering for the flag, yet does not automatically abort blocking I/O or a task waiting on a lock; cancellation/interruption must be designed appropriately.

### 6.1. A volatile reference does not protect object contents

~~~java
volatile MutableConfig config;
~~~

If the `MutableConfig` object continues to be mutated from multiple threads without synchronization, `volatile` on the reference alone **does not make the whole object graph thread-safe**.

A better pattern is building an **immutable snapshot**, publishing the reference, and never mutating the snapshot afterward.

### 6.2. Config reload and in-flight invocations

If policy changes while an advice is processing a request, decide whether the invocation needs a **consistent config version** or may observe multiple versions. Capturing a local reference from a `volatile Policy` at the start of an invocation usually keeps a single snapshot in use.

## 7. AtomicInteger and AtomicLong

When an exact counter per instance is needed:

~~~java
private final AtomicInteger calls = new AtomicInteger();

void before() {
    calls.incrementAndGet();
}
~~~

This snippet requires an `AtomicInteger` import and class context. `incrementAndGet` is an atomic update for the counter. `AtomicInteger`/`AtomicLong` also provide operations like `get`, `compareAndSet`, and `getAndIncrement`.

Yet **`AtomicInteger` does not automatically turn a workflow into a transaction**. For example:

~~~text
if (counter.get() < limit):
    counter.incrementAndGet()
    allow()
~~~

Two threads may both observe a count below `limit` and then both increment. A CAS loop or synchronization mechanism is needed so check-and-reserve becomes **one atomic logical decision**.

### 7.1. CAS and side effects

With compare-and-set, a thread may need to retry when the expected value has changed. Do not place non-idempotent side effects (charging, sending email) inside a computation that may re-run without a safe protocol.

### 7.2. Exact counters and lifecycle

The counter belongs to the **aspect instance**. If the runtime creates multiple aspect instances (per target, per caller, or another scope), reading one counter counts only invocations on that instance, not necessarily an application-wide total.

## 8. When to use LongAdder?

`LongAdder` is useful for metric counters updated frequently under high contention.

~~~java
private final LongAdder calls = new LongAdder();

void before() {
    calls.increment();
}
~~~

`LongAdder` is typically used to increase update throughput, yet **`sum` is not an atomic snapshot against concurrent updates**. Therefore it is not the default choice for per-request hard-limit decision logic.

Do not assert that `LongAdder` is always faster than `AtomicLong`; benchmark real workloads, read/write frequency, and consistency requirements.

## 9. Synchronized and monitor identity

When compound state must be protected, a critical section may require `synchronized`:

~~~java
private final Object lock = new Object();
private long total;
private long failures;

void record(boolean failed) {
    synchronized (lock) {
        total++;
        if (failed) {
            failures++;
        }
    }
}
~~~

This illustrative snippet requires class context. If a reader needs a consistent snapshot of `total`/`failures`, it also needs the same synchronization or an equivalently guaranteed snapshot mechanism.

### 9.1. Proxy and target can be two different locks

In a proxy wrapper model, proxy `P` and target `T` are two distinct objects:

~~~text
synchronized(P) locks monitor P
synchronized(T) locks monitor T
~~~

The two locks do not merge even if `P.equals(T)` is overridden to return true. If advice locks the proxy while the target locks itself, they may fail to protect the same invariant.

### 9.2. Holding a lock across proceed is a major decision

~~~text
synchronized(sharedLock):
    proceed()  // May involve I/O, other locks, or callbacks
~~~

This approach can serialize all requests, increase tail latency, or deadlock. If you are only counting calls, choose an atomic counter or a short `synchronized` block instead of holding a global lock across the entire operation.

### 9.3. Deadlock and lock order

~~~text
Thread A: holds L1 then waits for L2
Thread B: holds L2 then waits for L1
~~~

If an aspect and target acquire locks in opposite orders, deadlock can occur. Establish a consistent lock-ordering policy and avoid calling uncontrolled code inside critical sections.

## 10. ReentrantLock and ownership

With `ReentrantLock`:

~~~java
lock.lock();
try {
    return proceed();
} finally {
    lock.unlock();
}
~~~

This is an illustrative snippet requiring `lock` and `proceed` definitions. Only unlock after a successful acquire. With `tryLock` or `lockInterruptibly`, check the return value/`InterruptedException` and thread ownership.

`ReentrantLock` supports re-entry by the same thread per its contract, yet does not solve **AOP recursion** if a logging advice calls a logger matched by the pointcut again.

## 11. ConcurrentHashMap: structural safety is not business safety

A mutable `HashMap` is unsuitable for unsynchronized concurrent mutations. `ConcurrentHashMap` can be used:

~~~java
ConcurrentHashMap<String, AtomicInteger> perOperation =
    new ConcurrentHashMap<>();

void count(String operation) {
    perOperation
        .computeIfAbsent(operation, key -> new AtomicInteger())
        .incrementAndGet();
}
~~~

This snippet requires imports and class context. It fits per-key counting when per-atomic-counter consistency is acceptable.

However:

- Not every read–check–put sequence is atomic.
- There are no atomic transactions across multiple keys.
- Mutable values stored inside must still be properly protected.
- Iteration and count aggregation under concurrent mutations do not automatically yield a point-in-time snapshot.
- Mapping callbacks must obey the API and avoid recursive updates to the same map or long blocking I/O.

If a cache uses a map to deduplicate a non-idempotent side effect, you also need a **single-flight/idempotency** policy, not just a concurrent collection.

## 12. Java 17 example: deterministic lost update and fix with AtomicInteger

The program **`AspectConcurrencyDemo.java`** uses a `RacyAdvice` object with **`volatile int calls`**, an `AtomicAdvice`, and a `ContextAdvice`. It simulates around invocations without weaving bytecode.

To produce a stable result, **`CyclicBarrier`** forces both threads to read `calls` before writing back. It does not use `sleep` or rely on scheduler luck to trigger a race.

~~~java
import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class AspectConcurrencyDemo {
    @FunctionalInterface
    interface Work {
        int execute();
    }

    static final class RacyAdvice {
        volatile int calls;
        final CyclicBarrier barrier = new CyclicBarrier(2);

        int around(Work work) {
            int before = calls;
            try {
                barrier.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            } catch (BrokenBarrierException e) {
                throw new IllegalStateException(e);
            }
            calls = before + 1;
            return work.execute();
        }
    }

    static final class AtomicAdvice {
        final AtomicInteger calls = new AtomicInteger();

        int around(Work work) {
            calls.incrementAndGet();
            return work.execute();
        }
    }

    static final class ContextAdvice {
        final ThreadLocal<String> context = new ThreadLocal<>();

        void within(String label, Runnable body) {
            String previous = context.get();
            context.set(label);
            try {
                body.run();
            } finally {
                if (previous == null) {
                    context.remove();
                } else {
                    context.set(previous);
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            RacyAdvice racy = new RacyAdvice();
            Future<Integer> r1 = pool.submit(() -> racy.around(() -> 7));
            Future<Integer> r2 = pool.submit(() -> racy.around(() -> 7));
            int sum1 = r1.get() + r2.get();
            System.out.println("racy-results=" + sum1);
            System.out.println("racy-calls=" + racy.calls);

            AtomicAdvice safe = new AtomicAdvice();
            Future<Integer> a1 = pool.submit(() -> safe.around(() -> 7));
            Future<Integer> a2 = pool.submit(() -> safe.around(() -> 7));
            int sum2 = a1.get() + a2.get();
            System.out.println("atomic-results=" + sum2);
            System.out.println("atomic-calls=" + safe.calls.get());
        } finally {
            pool.shutdown();
        }

        ContextAdvice scope = new ContextAdvice();
        scope.within("outer", () -> {
            System.out.println("context-outer=" + scope.context.get());
            scope.within("inner", () ->
                System.out.println("context-inner=" + scope.context.get())
            );
            System.out.println("context-restored=" + scope.context.get());
        });
        System.out.println("context-after=" + scope.context.get());

        try {
            scope.within("failure", () -> {
                throw new IllegalStateException("boom");
            });
        } catch (IllegalStateException e) {
            System.out.println("caught=" + e.getMessage());
        }
        System.out.println("context-after-failure=" + scope.context.get());
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 AspectConcurrencyDemo.java
java AspectConcurrencyDemo
~~~

**Verified stdout:**

~~~text
racy-results=14
racy-calls=1
atomic-results=14
atomic-calls=2
context-outer=outer
context-inner=inner
context-restored=outer
context-after=null
caught=boom
context-after-failure=null
~~~

### 12.1. Why is racy-calls = 1?

Both invocations share the **same `RacyAdvice` instance**. Each thread reads `calls = 0` into local `before`. The barrier ensures both reach that point before either proceeds to write. Both then execute `calls = 0 + 1`, resulting in 1.

**The barrier is purely a test tool** to force an interleaving; never put a barrier waiting for exactly two threads inside real advice. It also does not make increments atomic.

### 12.2. Why is atomic-calls = 2?

`AtomicInteger.incrementAndGet` performs an atomic update on the counter. Two invocations contribute two increments; `Future.get` awaits completion and provides memory consistency effects per the API.

**Do not interpret this as making the entire advice thread-safe** if other fields still use a mutable `HashMap` or unsafe state.

### 12.3. Why context-inner then context-restored?

`ContextAdvice` uses `ThreadLocal`:

- Outer saves `previous = null` and sets `outer`.
- Inner saves `previous = outer` and sets `inner`.
- Inner `finally` restores `outer`.
- Outer `finally` calls `remove` because previous was `null`.

This avoids losing the outer context when advice is nested.

### 12.4. Why is context-after-failure null?

The body throws `IllegalStateException`, yet `finally` inside `within` still executes. Context is removed before the caller catches the error. This prevents leaking request/user/tracing context when worker threads are reused.

### 12.5. Limitations of the demo

It proves a lost update in a specific interleaving, not that a race will always occur if the barrier is removed. It does not measure performance. Nested context runs on one thread and does not prove `ThreadLocal` automatically propagates to tasks on an executor. It is an illustrative Java wrapper, not a specific AOP engine.

## 13. ThreadLocal: per-thread state, not immutable per-request state

A buggy advice:

~~~java
class UnsafeTrace {
    String currentUser;

    void before(String user) {
        currentUser = user;
    }

    void after() {
        System.out.println(currentUser);
    }
}
~~~

If one `UnsafeTrace` instance serves two threads, request A can set user A, request B can set user B, and then request A logs user B by mistake. With security context, the bug can be far more severe than wrong tracing.

### 13.1. Prefer local state

If an around advice needs a start timestamp and an operation ID to emit a metric, storing them in **local variables of the invocation itself** is simplest. It avoids having a shared `currentStartTime` field across requests.

### 13.2. When ThreadLocal is needed

`ThreadLocal` can fit when deep helpers on the **same thread** need context access without receiving parameters directly. However, you must:

- Set upon entering scope.
- Save the previous value if an outer scope exists.
- Restore/remove in `finally`.
- Prevent new requests from seeing stale context on a thread pool.
- Avoid placing a shared mutable object into `ThreadLocal` and assuming it is protected.

### 13.3. InheritableThreadLocal does not fix thread pool propagation

`InheritableThreadLocal` has semantics tied to child thread creation. Pool threads are created ahead of time or reused, so the context when a task runs does not necessarily match the context when the thread was created. Do not rely on it as safe automatic propagation for `ExecutorService`.

## 14. Async: context must cross another boundary

~~~text
Caller Thread:
    set traceId = A
    submit task
    restore old traceId

Worker Thread:
    run task on a different thread
~~~

`ThreadLocal` does not automatically attach `traceId` A to the worker. You must capture an **immutable context snapshot** or pass parameters, then install the valid context on the worker in a `try/finally` scope, and restore the worker's previous value.

Do not pass an un-thread-safe mutable `Map` to a worker and let two threads mutate it together. If code returns a `CompletableFuture` immediately, after-returning logging on the method creating the future only records **submission/handle return**, not that the async task has finished.

### 14.1. Thread-bound resources

Do not clean up a `ReentrantLock`, transaction context, or thread-affine resource on another thread if its contract forbids it. Context propagation differs from resource ownership and requires its own design.

### 14.2. Cancellation/exception

Canceling a future does not guarantee the worker stopped using resources immediately. You must handle completion/error/cancellation and clean up in the right scope. Do not swallow `InterruptedException` or leak `ThreadLocal` when a task throws.

## 15. Aspect instance lifecycle does not mean thread confinement

Some AOP models support instance scoping such as global/singleton-like, **per-this**, **per-target**, or **per-control-flow**. These scopes depend on the language/engine and join point semantics.

For example, a **per-target** aspect must not automatically be assumed thread-safe:

~~~text
Thread A ----+
             +----> Shared target T ----> Aspect instance X
Thread B ----+
~~~

The same target `T` can be called by two threads concurrently, so mutable fields of `X` are still shared. Per-this binds to the `this` role of the join point and also does not automatically mean "one aspect per thread."

A per-invocation aspect instance may avoid shared instance fields yet does not protect **global collaborators, static caches, or target state**. You must identify which objects are actually shared.

## 16. Immutable snapshots and safe publication

If a policy has three fields `version`, `limit`, and `enabled`, do not update each mutable field individually and expect readers to see a consistent state.

Example of an immutable record holding primitives:

~~~java
record Policy(int version, int limit, boolean enabled) {}
~~~

Publish the new object via a `volatile` reference:

~~~java
private volatile Policy policy = new Policy(1, 10, true);

void reload() {
    policy = new Policy(2, 20, true);
}

void handle() {
    Policy snapshot = policy;
    // Use snapshot for the duration of this invocation.
}
~~~

These are snippets requiring class context, not a standalone program. `volatile` publication ensures readers observe a fully prepared `Policy` object; capturing `snapshot` once prevents a single request from reading mixed versions.

If `Policy` holds a reference to a mutable `List`, copy or protect the `List`; a `record` does not automatically make an entire object graph deeply immutable.

### 16.1. Avoid `this` escape

Do not publish a reference to a partially constructed object to a shared registry or another thread before the constructor completes without a proper protocol. Final-field semantics are conditional; unsafe publication breaks the guarantees readers rely on.

## 17. Caching, deduplication, and atomicity of side effects

A caching advice typically does:

~~~text
if cache contains key:
    return cached
value = proceed()
cache[key] = value
return value
~~~

Two threads can both miss and both call `proceed()`. If the target creates side effects, duplicates can occur. Switching `HashMap` to `ConcurrentHashMap` protects map operations per its API but **does not make the entire workflow execute-once**.

You must determine:

- Is duplicate computation acceptable?
- Is per-key single-flight required?
- Does the loader/mapping function have side effects or reentrancy?
- Is the cached value immutable/thread-safe?
- Is there a transaction version/invalidation policy?
- Does the cache key use business identity or a proxy object reference?

If caching can short-circuit the target, an advice counter **outside the cache** will differ from an advice counter **inside the cache**. Name metrics according to the exact boundary.

## 18. Metrics must match pointcut and precedence

A request can pass through `RetryAround` and execute the target for multiple attempts:

~~~text
Caller -> RetryAround -> Target
                | 
                +-- proceed #1 fails
                +-- proceed #2 succeeds
~~~

If a counter sits outside Retry, it increments once; if inside, it increments per attempt. Both can be valid depending on metric intent, yet they do not mean the same thing.

Separate:

- Logical request count.
- Advice invocation count.
- Target execution count.
- Retry attempt count.
- Transaction committed count.
- Failure count per boundary.

Atomic increments do not fix **the wrong observation point**. When reading multiple counters to check an invariant, individual reads do not necessarily form an atomic snapshot of the whole set.

## 19. Lock scope, deadlock, and reentrancy

An aspect can accidentally serialize the entire system if it uses a shared lock around `proceed`:

~~~text
synchronized(globalLock):
    log
    proceed()  // May perform I/O or need another lock
~~~

When `proceed` is slow, all requests contend on the lock. When the target calls back into an advice method needing another lock, deadlock can occur.

A solution is keeping critical sections short around just the shared invariant; storing timestamps and attempt numbers in local state; and using locks only for operations truly requiring coordination.

If a logging helper also matches the pointcut, advice can re-enter itself and cause recursion. A reentrancy guard needs its own scope and restoration in `finally`, rather than an unsynchronized global boolean.

## 20. Testing concurrency and visibility

A test passing once does not prove code is race-free.

Combine:

1. **Deterministic interleavings** using `CyclicBarrier`/`CountDownLatch` to reproduce broken read-modify-write.
2. **Load/stress tests** with multiple threads and traffic patterns.
3. **Invariant assertions** (e.g., reservations never exceed limits, counters never lose increments).
4. **Negative tests** for pointcuts that should not match.
5. **Nested `ThreadLocal` tests** for previous context restoration.
6. **Thread pool reuse** to detect context leaks into subsequent requests.
7. **Async propagation tests** between caller and `Executor` worker.
8. **Config reload tests** while multiple invocations are reading.
9. **Concurrent cache tests** on the same key and multiple keys.
10. **Lock order/deadlock tests** if nested locks exist.
11. **Retry/exception fault injection** to verify `finally` cleanup.
12. **Metrics semantics tests** when cache hits, short-circuits, or retries make target call counts differ from advice event counts.

### 20.1. Stress tests do not replace JMM reasoning

A race may fail to manifest in a given JVM run due to scheduling. You must prove the algorithm correct under permitted interleavings and use memory consistency primitives with explicit contracts.

### 20.2. Benchmarks differ from correctness tests

To compare overhead of `volatile`, `AtomicLong`, `LongAdder`, and `synchronized`, measure with JMH or an equivalent benchmark using proper warmup, forks, and representative workloads. Ad-hoc `println` statements or a single `main` loop do not yield reliable overhead conclusions.

## 21. Decision table

| Need | Tool/design | Warning |
|---|---|---|
| Per-invocation timestamp/attempt | Local variable | Referenced object can still be shared |
| Exact single-variable counter | `AtomicInteger`/`AtomicLong` | Compound invariants still need protection |
| High-contention stats counter | `LongAdder` | `sum` is not an atomic snapshot during updates |
| Multiple fields with shared invariant | `synchronized`/`Lock` | Same lock for both reads and writes |
| Per-key cache/counters | `ConcurrentHashMap` + atomic values | Compound workflows are not automatically atomic |
| Config reload | Immutable snapshot + `volatile` reference | Never mutate a snapshot after publication |
| Same-thread context | `ThreadLocal` + save/restore in `finally` | Thread pool cleanup is mandatory |
| Async context | Explicit immutable context handoff | `ThreadLocal` does not carry over automatically |
| Per-target aspect state | Analyze target sharing | A single target can see multiple threads |
| Security context | Per-request immutable object | Never store `currentUser` in a shared field |
| Global circuit breaker | Atomic state machine/lock | Multiple conditions require an invariant |
| Deduplicating side effects | Idempotency/single-flight protocol | `ConcurrentMap` alone is not enough |

## 22. Common mistakes

**Mistake 1:** Assuming an aspect always runs on one thread and shared fields act as local state.

**Mistake 2:** Using `volatile int` with `++` and believing increments are atomic.

**Mistake 3:** Assuming one `AtomicInteger` makes all advice state thread-safe.

**Mistake 4:** Assuming a `final` reference makes a mutable object immutable.

**Mistake 5:** Putting an un-thread-safe `HashMap` inside a shared aspect and updating it concurrently.

**Mistake 6:** Assuming `ConcurrentHashMap` makes all multi-key operations atomic.

**Mistake 7:** Treating a per-target aspect instance like a per-thread instance.

**Mistake 8:** Copying a shared object reference into a local variable and believing it is thread-confined.

**Mistake 9:** Believing `ThreadLocal` propagates automatically across `Executor`/`CompletableFuture`.

**Mistake 10:** Calling `remove` on `ThreadLocal` in a nested scope and wiping the outer scope's context.

**Mistake 11:** Putting a shared mutable `List` inside `ThreadLocal` and considering the `List` thread-safe.

**Mistake 12:** Treating `synchronized(proxy)` and `synchronized(target)` as the same monitor.

**Mistake 13:** Counting outer advice calls while naming the metric `target executions`.

**Mistake 14:** Doing an atomic get followed by an atomic increment and treating check-then-act as atomic.

**Mistake 15:** Checking for races using `Thread.sleep` and concluding there is no bug.

**Mistake 16:** Using a `volatile` reference while mutating fields inside the object without synchronization.

**Mistake 17:** Holding a global lock across a network call and causing contention/deadlock.

**Mistake 18:** Forgetting context cleanup when advice/target throws.

**Mistake 19:** Assuming a thread-safe aspect means the target is also thread-safe.

**Mistake 20:** Treating a passing stress test as sufficient proof that no data race exists.

## 23. Safe aspect design workflow

1. Identify scopes of the aspect/interceptor, target, proxy handler, and collaborators.
2. List mutable fields, maps, counters, globals, and context objects.
3. Identify reader/writer threads for each piece of state.
4. Define **invariants**: exact counter, approximate metric, hard limit, config version, per-request context.
5. Prefer stateless advice and local variables for per-invocation state.
6. Use `volatile` for publication with proper semantics, not as a lock.
7. Use `Atomic*` for single-variable atomic updates per their contract.
8. Use `synchronized`/`Lock` or a proper state machine for multi-step invariants.
9. Use concurrent containers together with a proper compound operation protocol.
10. Use immutable context/snapshots when data must be shared.
11. Restore/remove `ThreadLocal` in `finally`; test nested scopes and thread pool reuse.
12. Design context propagation across async boundaries.
13. Avoid holding locks long across `proceed` or uncontrolled I/O.
14. Test interleavings, retries, cancellation, and failure paths.
15. Measure performance after correctness is verified.

## 24. Review questions

**Question 1.** Can `volatile calls++` lose updates?

**Answer:** Yes. Read–modify–write is not an atomic operation.

**Question 2.** Why is `racy-calls` equal to 1 in the demo?

**Answer:** The barrier forces both threads to read 0 before either writes 1.

**Question 3.** Why is `atomic-calls` equal to 2 in the demo?

**Answer:** `AtomicInteger.incrementAndGet` is used for both increments.

**Question 4.** Does one `AtomicInteger` make the whole advice thread-safe?

**Answer:** Not if shared mutable collaborators or multi-field invariants remain.

**Question 5.** Is a `final ArrayList` immutable?

**Answer:** No. A `final` reference and an immutable collection are two different things.

**Question 6.** Can a per-target aspect be used by multiple threads concurrently?

**Answer:** Yes, when the target is called by multiple threads.

**Question 7.** Does a local variable pointing to a shared `Map` eliminate races on the `Map`?

**Answer:** No, the `Map` object is still shared.

**Question 8.** Why must an inner `ThreadLocal` restore the previous value?

**Answer:** So it does not erase the outer scope's context.

**Question 9.** Does `CompletableFuture` automatically carry `ThreadLocal` from caller to worker?

**Answer:** Not by default; explicit context propagation is needed.

**Question 10.** Do an atomic read followed by an atomic increment enforce a rate limit safely?

**Answer:** No if the check and increment are not a single atomic logical decision.

**Question 11.** Is `LongAdder.sum` an atomic snapshot during active updates?

**Answer:** An atomic snapshot is not guaranteed.

**Question 12.** Does `ConcurrentHashMap` make every compound workflow safe?

**Answer:** No, only those operations covered by its thread-safety contract.

**Question 13.** Do `synchronized(P)` and `synchronized(T)` share the same monitor if `P` differs from `T`?

**Answer:** No.

**Question 14.** Does an outer advice count always equal target method executions?

**Answer:** No, due to retries, caching, short-circuiting, or nested points.

**Question 15.** Is testing races with `sleep` sufficient?

**Answer:** No. Use deterministic scheduling/synchronization and invariant reasoning.

**Question 16.** Does a `volatile` policy reference make mutable fields inside it safe?

**Answer:** No. You need an immutable snapshot or proper synchronization.

## 25. Memory diagram

~~~text
                Multiple threads
                       |
                       v
             Shared aspect instance
                       |
            +----------+----------+
            |          |          |
            v          v          v
         Local      Mutable     ThreadLocal
         per call   shared      per thread
            |          |          |
            |       +--+------+   +-- restore scope
            |       |         |
            v       v         v
          Simple  volatile   Atomic / Lock
                  visibility state consistency
                  != atomic
                       |
                       v
              Test pointcut semantics
             Retry, async, exception,
              publication, happens-before
~~~

**Conclusion:** an aspect can share mutable state across multiple threads, causing lost updates, visibility bugs, context mixing, and business-level races. You must distinguish `volatile` visibility from atomic read–modify–write, use `AtomicInteger`/`LongAdder`/`synchronized`/`Lock` according to their semantics, manage `ThreadLocal` by scope, and actively propagate immutable context across async boundaries. Thread safety of the advice, target, and collaborators are separate conditions; testing must cover both concurrency interleavings and the actual counts of advice and target executions.

## References

- [Java Language Specification 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html): JMM, happens-before, synchronization, volatile.
- [Java SE 17 — AtomicInteger](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations.
- [Java SE 17 — LongAdder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): counters under contention.
- [Java SE 17 — ThreadLocal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html): thread-bound context.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent keyed state.
- [Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): completion and memory effects.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): aspect instantiation, pointcuts, and advice in a concrete AOP language.
