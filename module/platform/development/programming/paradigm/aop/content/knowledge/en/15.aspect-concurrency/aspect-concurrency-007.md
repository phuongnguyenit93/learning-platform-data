# Locks in Advice and the Risk of Deadlock or Increased Contention

## 1. When a cross-cutting concern accidentally becomes a bottleneck

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects *join points* where the tool permits interception; **advice** adds behavior at those points, such as logging, auditing, metrics, authorization, retry, caching, or resource management. One aspect can apply to many target methods and many concurrent threads. Consequently, even a seemingly small lock inside advice can become a **bottleneck for the entire application**.

Consider an around advice measuring duration while holding **a shared lock**:

~~~text
Request A ----> [LOCK global] ---> advice.before
                                   |
                                   +-- proceed() ----> Target A
                                   |                   (calls DB/HTTP, takes 500 ms)
                                   |
                                   +-- advice.after ---> [UNLOCK]

Request B ----> [WAIT global] ------------------------> enters only after A
Request C ----> [WAIT global] ------------------------> waits behind B ...
~~~

If the lock is held **across the `proceed()` call**, all target work—including I/O or calls to other aspects—becomes **part of the critical section**. Lock hold time is no longer just the time to update a counter; it depends on the duration of the entire business operation.

Two major consequences:

1. **Contention:** multiple requests need the same lock and must wait, lowering throughput and inflating tail latency.
2. **Deadlock:** two or more threads hold different locks/resources and wait in a cycle; without corresponding timeout/interrupt/recovery mechanisms, processing can hang indefinitely.

There are also **starvation**, **priority inversion**, lock convoys, and failure modes involving shutdown/async work. This lesson analyzes them in the context of **locks used inside advice or interceptors**, without tying to a single AOP technology.

**Important principle:** advice design should treat `proceed()` as **code outside the advice's direct control**. Holding a lock across `proceed()` means holding it while invoking a component that may call back, wait on I/O, acquire other locks, throw exceptions, or offload work to another thread.

## 2. Terms and distinctions

| Concept | Core meaning | Symptom/indicator |
| --- | --- | --- |
| **Lock / mutex** | Coordinates entry to a resource's critical section | One thread holds it; others wait or are rejected |
| **Critical section** | Code region requiring protection because it accesses shared state | Read–modify–write on mutable structures |
| **Lock scope** | Time span from acquire to release | Wider scope increases contention risk |
| **Lock ownership** | Thread/context responsible for releasing | Must be clear who acquires and who unlocks |
| **Contention** | Multiple parties competing for the same lock | `BLOCKED`/`WAITING`, queuing, rising p95/p99 |
| **Deadlock** | Parties stuck in a cyclic resource-wait graph | No progress despite remaining work |
| **Starvation** | One party waits excessively due to scheduling or competition | Certain requests suffer abnormal delays |
| **Priority inversion** | High-priority party stuck behind low-priority holder | Responsiveness violates expectations |
| **Reentrancy** | Same thread can re-acquire the same reentrant lock | Avoids single-lock self-deadlock, not lock inversion |
| **Lock ordering** | Consistent ordering rule when multiple locks are needed | Always acquire A before B |
| **Try-lock / timed acquire** | Does not wait forever; fails/times out if lock unavailable | Helps avoid unbounded blocking |
| **Lock convoy** | Multiple threads queuing behind a slow holder | Cascading latency spikes |
| **Happens-before** | Memory ordering relation under the Java Memory Model | Ensures write visibility, not deadlock freedom |

### 2.1. Contention is not deadlock

If A holds a lock for 50 ms and B waits 50 ms then proceeds, that is normal contention. If A holds X waiting for Y while B holds Y waiting for X, neither can ever make progress: that is a true deadlock.

A **timeout** can release or error out one side, yet it does not make the algorithm correct by itself: immediate retries can cause livelock or amplify load. You need a clear contract for when acquisition fails.

### 2.2. Starvation also differs from deadlock

A thread may wait indefinitely because other threads repeatedly win the lock even though the application keeps making progress. That is **starvation**, not necessarily a cyclic deadlock. `ReentrantLock` offers a fairness option, though fair locks trade off throughput; `tryLock()` does not participate in all fairness policies the same way as blocking acquisition.

### 2.3. Lock scope differs from aspect scope

An aspect instance may be global/shared, per-target, or per-invocation; yet **a specific lock object** determines who contends with whom. Two different aspects can share one lock; two instances of the same aspect can hold separate locks. Conversely, a static lock can span many targets within the same classloader/runtime scope.

Never infer from "there is one aspect definition" that "there is only one system-wide mutex."

## 3. The riskiest advice structure: holding a lock across `proceed()`

The following is **Java pseudocode**, not a standalone program:

~~~java
Object around(Proceed next) throws Throwable {
    globalLock.lock();
    try {
        auditBefore();
        Object result = next.proceed();
        auditAfter(result);
        return result;
    } finally {
        globalLock.unlock();
    }
}
~~~

It looks careful because `unlock()` sits in `finally`. It solves **leaking the lock when the method throws normally**, yet does **not** solve **holding the lock too long**.

While holding `globalLock`:

- `auditBefore()` may invoke a slow logging client.
- `next.proceed()` may call a DB, network, or wait on another lock.
- An inner advice may retry and call the target multiple times.
- The target may call back into code requiring `globalLock` from **another thread**.
- An async callback may wait on `globalLock` before waking the thread holding it.
- `auditAfter()` may transmit data externally, prolonging lock hold time.

Therefore, **using `finally` is necessary for proper release, not proof that the critical section is well-designed**.

### 3.1. Lock scope should be just small enough to protect the invariant

A better pattern for simple metrics:

~~~java
long startNanos = System.nanoTime();
try {
    return next.proceed();
} finally {
    durationCounter.add(System.nanoTime() - startNanos);
}
~~~

This is **illustrative code**: `next` and `durationCounter` must be provided; `durationCounter` is assumed to be an appropriate concurrent update structure (such as `LongAdder`). The start time is a **per-invocation local variable**, requiring no lock across the target.

If complex shared state truly must be updated, **lock only while reading–modifying–writing that state**, then release **before** calling `proceed()` if the business contract allows. Never release early if doing so breaks the protected invariant; when scope cannot be narrowed, rethink architecture or ownership instead of merely deleting the lock.

## 4. Lock-order inversion: how deadlock emerges across multiple aspects

Suppose two concerns have separate locks:

- `Lock A` protects the audit registry.
- `Lock B` protects cache metadata.

Two call paths can produce opposite acquisition orders:

~~~text
Thread T1 (call path X)        Thread T2 (call path Y)
----------------------         ----------------------
acquire A                      acquire B
proceed -> ask for B           proceed -> ask for A
WAIT for B                     WAIT for A
(holding A)                    (holding B)
~~~

This is a **circular wait**. It does not matter whether the locks sit in two separate aspects or the target; the overall call path determines the real acquisition order.

### 4.1. Four conditions commonly used to identify deadlock

The Coffman conditions state that a resource deadlock can occur when all four hold simultaneously:

1. **Mutual exclusion**: a resource cannot be shared concurrently.
2. **Hold and wait**: holding one resource while waiting for another.
3. **No preemption**: resources cannot be safely forcibly reclaimed.
4. **Circular wait**: a closed cycle of holders waiting on one another.

Breaking one condition is a prevention strategy; in Java applications, common strategies are **enforcing consistent lock ordering** or **not holding locks while waiting on external calls/other locks**.

### 4.2. Consistent lock ordering

If every path needing both A and B does:

~~~text
acquire A
  acquire B
    critical operation
  release B
release A
~~~

then the A→B versus B→A cycle is eliminated **for those two locks and all paths obeying this rule**.

Note: a lock-ordering rule **does not automatically prevent deadlocks over other resources**, such as DB locks or thread pools, if wait paths still form cycles there. Inspect the system-wide dependency graph.

### 4.3. Advice ordering can create lock ordering

Suppose `AUDIT` wraps `CACHE`:

~~~text
AUDIT: lock A
   proceed() -> CACHE: lock B
   CACHE: unlock B
AUDIT: unlock A
~~~

This path has order A→B. If at another join point `CACHE` wraps outside `AUDIT`, the second path can request B→A and deadlock when run concurrently.

Thus **aspect precedence** does not just change log order; it can change the lock graph. Never assume source declaration order is always precedence; check the engine and actual ordering configuration.

## 5. Reentrancy: a reentrant lock does not mean safe everywhere

Java's intrinsic monitor (via `synchronized`) is **reentrant**. `ReentrantLock` also allows **the same thread** to re-acquire its own lock, tracking a hold count and releasing accordingly.

Illustrative example:

~~~java
synchronized void first() {
    second();
}
synchronized void second() {
    // Same monitor on this: same thread can re-enter.
}
~~~

This snippet sits within an instance class context to illustrate syntax, not as a standalone program. If `first()` and `second()` both lock on `this` of the **same object**, the same thread can enter `second` while still holding the monitor.

However:

- **Reentrant does not mean deadlock-free:** T1 holding A needing B and T2 holding B needing A can still stall.
- **Reentrant does not mean contention-free:** other threads still wait for the holder.
- **Reentrant does not automatically make per-invocation advice state safe:** a shared instance can have mutable fields overwritten by recursion.
- **Reentrant does not fix cross-thread callbacks:** if a thread holds a lock and waits on a `Future` whose completion needs that lock on another thread, the callback may never run.
- **Reentrancy does not guard against mismatched hold counts:** with `ReentrantLock`, every successful lock needs a matching unlock.

With recursion or nested join points, besides locks you must verify **per-invocation context and ordering** to avoid infinite advice re-entry.

## 6. Should advice use `synchronized` or `ReentrantLock`?

| Property | Intrinsic monitor (`synchronized`) | `ReentrantLock` |
| --- | --- | --- |
| Reentrant on same thread | Yes | Yes |
| Release on critical-section exit | JVM releases when exiting monitor block/method | Author must call `unlock` in `finally` |
| Timed lock acquisition | No direct timeout parameter on `synchronized` | Has `tryLock(timeout, unit)` |
| Interruptible locking | Does not support interrupting monitor wait like `lockInterruptibly` | Has `lockInterruptibly()` |
| Nonblocking attempt | No `tryMonitorEnter` in standard Java API | Has `tryLock()` |
| Fairness option | Cannot configure fairness via monitor parameter | `ReentrantLock(boolean fair)` |
| Condition variables | `wait/notify/notifyAll` on monitor | `newCondition()` with `await/signal` |
| Diagnostics/metrics | Monitor state shown in thread dumps | Ownable synchronizers observable by JVM tooling |
| Design hazards | Over-broad hold, lock-order inversion, deadlock | Same, plus forgetting `unlock` |

**Neither choice is universally superior.** If a counter only needs `LongAdder` or `AtomicLong`, a mutex may be unnecessary altogether. If a multi-field invariant is required, a mutex or immutable publication structure may fit better.

### 6.1. `tryLock()` does not automatically make things safe

~~~java
if (!lock.tryLock()) {
    throw new IllegalStateException("busy");
}
try {
    updateProtectedState();
} finally {
    lock.unlock();
}
~~~

This is **non-standalone Java pseudocode** because `lock` and `updateProtectedState()` are undefined. It demonstrates nonblocking acquisition, yet **failing to acquire the lock** introduces a new functional branch. For monetary operations or access checks, you cannot fake success or skip updates just because `tryLock()` failed; you need an explicit policy: retry, queue, error/busy response, or a different design.

### 6.2. Timed lock acquisition

~~~java
boolean acquired = lock.tryLock(200, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new TimeoutException("lock acquisition timed out");
}
try {
    updateProtectedState();
} finally {
    lock.unlock();
}
~~~

This is **non-standalone illustrative code**, requiring imports, `lock`, and an enclosing method. `tryLock(timeout, unit)` can throw `InterruptedException`, so an API containing it must declare or handle it; `TimeoutException` in `java.util.concurrent` is also a checked exception.

A timeout **bounds wait time** in one code path yet **does not prove whether an operation committed** in other resources. Never time out and blindly retry an operation with side effects without knowing its state.

## 7. Four risks when locks are placed into cross-cutting concerns

### 7.1. Creating an unintended global lock

A metrics advice may be attached to every repository/service method. If all of them call the same `static synchronized` method to record samples, hundreds of independent call paths collapse into a queue behind one monitor.

**Consequence:** overall application throughput is capped by one critical section, even when business operations can execute in parallel.

Solutions include **`LongAdder`**, per-thread/per-core buffering, batch export, or a worker draining events via a queue. You must evaluate counter accuracy, backpressure, and memory rather than assuming queues are always better.

### 7.2. Holding locks during I/O

Inside advice, code may write logs to disk, send HTTP telemetry, or call a secrets provider. I/O has huge tail latency; holding a lock forces other requests to wait behind the slowest call.

Solution: snapshot minimal data under the lock, release, and then perform I/O if the contract allows. When ordering/atomicity between state updates and I/O is required, use dedicated queues/outboxes/sequences instead of stretching a Java mutex across the network.

### 7.3. Calling callbacks or `proceed()` inside a lock

Callbacks can execute arbitrary registered code, acquire other locks, or call back into the originating component. `proceed()` can also span an entire aspect chain.

Thus **locking before calling uncontrolled external code** is a major hazard. Do so only after analyzing the entire lock graph, establishing a concrete consistency requirement, and confirming no narrower design exists.

### 7.4. Locking to "fix" a race and throttling the whole system

A mutable `startedAt` field on a shared timing aspect can be overwritten by concurrent threads. Wrapping the **entire target** in a lock stops two calls from interleaving, yet destroys target concurrency.

The structurally right fix is **storing the timestamp in a per-invocation local variable**. Fix the state ownership model before adding coarse synchronization.

## 8. Complete Java 17 example: contention, lock inversion, and resolution

This example uses **plain JDK**, performs no bytecode modification, and does not claim to be an AOP engine. The `lockedAdvice` function acts as an around wrapper illustrating why holding a lock across `next.call()` is harmful.

Four tests:

1. **HELD_ACROSS_PROCEED:** thread A holds `gate` while `next.call()` waits on a signal; the main thread tries to acquire the same `gate` with `tryLock` and is refused. This is **controlled contention**.
2. **EXCEPTION:** `next.call()` throws `IllegalArgumentException`; `finally` still releases `gate`, and the caller receives the original error.
3. **INVERSION:** two threads hold two distinct locks, then each calls `tryLock` on the lock held by the other. Both attempts fail. Replacing `tryLock` with blocking `lock` at those exact two spots would create deadlock risk. The demo **does not actually deadlock the two threads**.
4. **ORDERED:** both threads acquire locks in left→right order; both finish without lock-order inversion in the test.

`CountDownLatch` forces concurrent points deterministically so output does not depend on `Thread.sleep()` happening to trigger a race. `join(5000)` and bounded latch waits keep the test from hanging forever under normal execution.

Create file `AdviceLockingDemo.java`:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;

public final class AdviceLockingDemo {
    @FunctionalInterface
    interface Proceed { String call() throws Exception; }

    static String lockedAdvice(ReentrantLock gate, Proceed next)
            throws Exception {
        gate.lock();
        try {
            return next.call();
        } finally {
            gate.unlock();
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void await(CountDownLatch latch) throws InterruptedException {
        if (!latch.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("latch timeout");
        }
    }

    static void inverseAttempt(ReentrantLock first, ReentrantLock second,
                               CountDownLatch firstHeld,
                               CountDownLatch bothAttempted,
                               AtomicInteger refused,
                               AtomicReference<Throwable> error) {
        first.lock();
        try {
            firstHeld.countDown();
            await(firstHeld);
            boolean acquired = second.tryLock();
            if (acquired) {
                second.unlock();
                throw new AssertionError("unexpected second lock acquisition");
            }
            refused.incrementAndGet();
            bothAttempted.countDown();
            await(bothAttempted);
        } catch (Throwable t) {
            error.compareAndSet(null, t);
        } finally {
            first.unlock();
        }
    }

    static void ordered(ReentrantLock first, ReentrantLock second,
                        AtomicInteger completed) {
        first.lock();
        try {
            second.lock();
            try {
                completed.incrementAndGet();
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    }

    public static void main(String[] args) throws Exception {
        ReentrantLock gate = new ReentrantLock();
        CountDownLatch inside = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>();
        AtomicReference<Throwable> workerError = new AtomicReference<>();
        Thread worker = new Thread(() -> {
            try {
                result.set(lockedAdvice(gate, () -> {
                    inside.countDown();
                    await(release);
                    return "done";
                }));
            } catch (Throwable t) {
                workerError.set(t);
            }
        }, "locked-advice");
        worker.start();
        await(inside);
        boolean competitorBlocked = !gate.tryLock();
        if (!competitorBlocked) gate.unlock();
        release.countDown();
        worker.join(5000);
        require(!worker.isAlive(), "worker did not stop");
        require(workerError.get() == null, "worker failed");
        require(competitorBlocked && "done".equals(result.get()),
                "lock was not held across proceed");
        System.out.println("HELD_ACROSS_PROCEED competitorBlocked=true");

        String errorMessage;
        try {
            lockedAdvice(gate, () -> {
                throw new IllegalArgumentException("invalid");
            });
            throw new AssertionError("expected business exception");
        } catch (IllegalArgumentException ex) {
            errorMessage = ex.getMessage();
        }
        require(!gate.isLocked(), "lock leaked after exception");
        System.out.println("EXCEPTION lockReleased=true error=" + errorMessage);

        ReentrantLock left = new ReentrantLock();
        ReentrantLock right = new ReentrantLock();
        CountDownLatch bothHeld = new CountDownLatch(2);
        CountDownLatch bothTried = new CountDownLatch(2);
        AtomicInteger refused = new AtomicInteger();
        AtomicReference<Throwable> inversionError = new AtomicReference<>();
        Thread a = new Thread(() -> inverseAttempt(left, right, bothHeld,
                bothTried, refused, inversionError), "left-then-right");
        Thread b = new Thread(() -> inverseAttempt(right, left, bothHeld,
                bothTried, refused, inversionError), "right-then-left");
        a.start();
        b.start();
        a.join(5000);
        b.join(5000);
        require(!a.isAlive() && !b.isAlive(), "inversion threads stuck");
        require(inversionError.get() == null, "inversion test failed");
        require(refused.get() == 2, "expected two refusals");
        System.out.println("INVERSION tryLockFailures=2");

        AtomicInteger completed = new AtomicInteger();
        Thread c = new Thread(() -> ordered(left, right, completed));
        Thread d = new Thread(() -> ordered(left, right, completed));
        c.start();
        d.start();
        c.join(5000);
        d.join(5000);
        require(!c.isAlive() && !d.isAlive(), "ordered threads stuck");
        require(completed.get() == 2, "expected two ordered completions");
        System.out.println("ORDERED completed=2");
        System.out.println("ALL ASSERTIONS PASSED");
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 AdviceLockingDemo.java
java AdviceLockingDemo
~~~

Output verified by actual compilation and execution:

~~~text
HELD_ACROSS_PROCEED competitorBlocked=true
EXCEPTION lockReleased=true error=invalid
INVERSION tryLockFailures=2
ORDERED completed=2
ALL ASSERTIONS PASSED
~~~

### 8.1. Why is `competitorBlocked=true`?

`lockedAdvice` holds `gate` and calls `next.call()`. The simulated target calls `inside.countDown()` and then awaits `release`. The main thread knows the worker is **inside `proceed`** when it tries `gate.tryLock()`.

Because the lock still belongs to the worker, the main thread cannot acquire it. This directly tests an advice holding a lock while the target blocks. You do not need a deadlock to observe contention: a single slow target is enough to stall other paths.

### 8.2. Why didn't the exception leak the lock?

`lockedAdvice` uses `try/finally`. When `next.call()` throws `IllegalArgumentException`, stack unwinding runs `finally { gate.unlock(); }`. The caller catches `"invalid"` and `gate.isLocked()` is false.

**Lesson:** `finally` is essential to avoid leaking locks, yet does not remove the risk of holding locks too broadly when the target runs long.

### 8.3. Why did both `tryLock` calls fail?

Thread A holds `left`; B holds `right`. `bothHeld` guarantees both have acquired their first lock. Then A tries `right` while B tries `left`, each held by the other thread.

`bothTried` keeps each thread **holding its first lock** until both have attempted the second lock; this eliminates any race where one thread releases early and the other unexpectedly acquires it.

`tryLock()` here does not wait. It returns false, allowing both threads to clean up and exit. Using unbounded blocking `second.lock()` at those exact locations could create a real wait cycle.

### 8.4. What does `ORDERED completed=2` mean?

Both threads call `ordered(left, right, completed)`, meaning they always acquire **`left` then `right`**. A thread may wait on `left`, yet no `right→left` edge exists between these two workers. Once each enters both critical sections, the counter increments; at the end it equals 2.

Do not generalize this result to "the whole system is deadlock-free": callbacks, other locks, DB locks, or asynchronous dependencies lie outside these two tested locks.

### 8.5. Limitations of the demo

- This is direct Java simulating an around wrapper, **not bytecode weaving** and without a pointcut engine.
- It intentionally **avoids creating an actual deadlock**. Using blocking `lock()` instead of `tryLock()` in the inversion experiment can hang the process; never do that in a normal test suite.
- The 5-second timeouts give the test an exit bound, not a production latency SLA.
- `AtomicReference` and `AtomicInteger` transfer status/counts across threads in the demo; they do not protect arbitrary business invariants.
- Output lines are printed by `main` after joins so they do not depend on thread scheduling order.
- The test does not measure real throughput. Performance must be benchmarked separately under representative load.
- On a failure leaving a thread alive past `join(5000)`, the test throws `AssertionError`; a production test harness should apply process-level timeouts/cleanup so buggy threads do not linger.

## 9. Shortening critical sections properly

Common mistake:

~~~java
globalLock.lock();
try {
    long start = System.nanoTime();
    Object value = next.proceed();
    metrics.add(System.nanoTime() - start);
    return value;
} finally {
    globalLock.unlock();
}
~~~

This is non-standalone pseudocode. The lock wraps `proceed`, making a slow DB/HTTP operation block every caller needing the same lock.

If metrics only need to update an independent counter:

~~~java
long start = System.nanoTime();
try {
    return next.proceed();
} finally {
    metrics.add(System.nanoTime() - start);
}
~~~

Here `metrics.add` is assumed to have an appropriate concurrency contract. No lock is held across the target; `start` belongs only to one invocation.

If updating requires reading–modifying–writing multiple fields:

~~~text
1. Gather needed input data
2. Acquire lock protecting shared state
3. Update invariant quickly, no I/O
4. Release lock in finally
5. Call external observer or proceed outside the lock, if contract permits
~~~

This order **is not always interchangeable**. If business rules require a lock protecting the whole operation, consider **state partitioning, transactional resources, message passing, or API redesign**. Never blindly "move `proceed` outside the lock" at the cost of breaking security or data atomicity.

### 9.1. Snapshot then emit event

An audit advice can copy an **immutable snapshot** of metadata under the lock, release, and then enqueue it. Enqueuing can fail: define backpressure/drop/retry policies and distinguish "queued" from "delivered."

### 9.2. Granularity: one global lock or per-key locks?

If invocations touch many independent targets, one global lock causes needless contention. Locking by `accountId`, `tenantId`, or target identity enables parallelism across keys.

Yet keyed locks carry risks:

- Never allocate unbounded locks in a registry without eviction.
- If an operation needs multiple keys, enforce a **stable ordering** across all keys.
- Evicting while a thread still uses a key can create **two distinct locks for the same key**, breaking mutual exclusion.
- Lock striping cuts lock object counts yet can cause **false contention** when two keys map to the same stripe.
- Keys must be normalized and never expose sensitive data in logs.
- Across multiple JVM nodes, in-memory per-key locks do not protect other nodes; DB constraints/transactions/distributed coordination may be needed.

### 9.3. Using concurrency structures instead of manual locks

Need | Suggestion to consider | Limits to remember
--- | --- | ---
Counting events | `LongAdder` or `AtomicLong` | `LongAdder` is not a strictly linearizable snapshot while updates run
Holding immutable config | `final`, immutable objects, safe publication | Runtime config changes need a versioning strategy
Concurrent map | `ConcurrentHashMap` | Updates across multiple keys/objects are not automatically atomic together
Serializing work per owner | Actor/single-thread queue | Queues introduce backlog/backpressure and add latency
Synchronized multi-field updates | Narrow-scope lock or immutable snapshot | All writers/readers must share the exact same contract
Cross-process uniqueness | Database unique constraint/transaction | Depends on isolation levels and failure recovery
Limiting concurrent tasks | Semaphore/bulkhead | Coordinates concurrency; does not create business atomicity on its own

Do not pick a technique solely because it is "lock-free." CAS/retry algorithms can also contend heavily, degrade under load, or fail to maintain required invariants.

## 10. Changing lock order via advice precedence

When two around advices match the same method:

~~~text
Order 1: AUDIT(lock A) -> CACHE(lock B) -> TARGET
Order 2: CACHE(lock B) -> AUDIT(lock A) -> TARGET
~~~

An AOP tool may apply precedence rules per aspect or per advice. Verify:

- Outer/inner order on every call.
- Whether different pointcuts yield different orders.
- Whether an advice short-circuits, sometimes **never entering inner layers**.
- Whether retry invokes `proceed` repeatedly while holding an outer lock.
- Which classes are woven versus which callers go through proxies.
- Whether an aspect at a call boundary calls another method and re-enters the pointcut.

Advice layering **is part of the lock acquisition graph** whenever advice acquires locks. Changing weaving versions/config or proxy chains requires re-running lock-order and integration tests.

## 11. Self-invocation, recursion, and self-reentering advice

A proxy observes only calls entering through the wrapper; `this.otherMethod()` inside the target can bypass an outer proxy in many models. Meanwhile, bytecode weaving at execution join points can trigger even on self-invocation when the class is properly instrumented.

This impacts locks:

- One entry into advice may acquire a lock once.
- Recursion or execution weaving can re-enter **the same advice** at a deeper level.
- With a reentrant lock, the same thread re-acquires it, incrementing the hold count; unlocks must match.
- With a custom non-reentrant mutex, self-acquisition can hang even on one thread.
- If advice calls a method that also matches its pointcut without exclusions, recursion can loop indefinitely.

**Do not fix this with a global `boolean inAdvice` flag** when multiple threads need independent interception. If using a guard, define its scope (thread, invocation, control flow), restore in `finally`, and consider async propagation.

## 12. Locks and asynchronous work

A dangerous design bug:

~~~text
Thread A:
  acquire LOCK
  submit asynchronous task
  wait Future.get()

Worker thread B:
  run task
  attempt acquire LOCK
  blocked

Thread A keeps waiting on Future -> cycle across lock + Future
~~~

Even without classic locks A and B, the **wait graph** forms a cycle through executors, callbacks, latches, or Futures. One thread holds a lock waiting on a callback, while the callback needs that exact lock.

An advice calling `proceed()` and then `join()` on a Future while holding a lock risks the exact same cycle. Therefore:

- Never hold a mutex across `Future.get()`/`join()` unless the dependency graph is proven acyclic.
- Never run user-registered callbacks inside a critical section casually.
- When returning `CompletableFuture`, "method return" is not task completion; manage completion state separately if advice needs it.
- Never `unlock()` a `ReentrantLock` from another thread: locks have **thread ownership**, making that invalid.
- `ThreadLocal` context does not automatically propagate across executors; use dedicated propagation if needed.
- When bounded concurrency is required, semaphores, queues, or executor limits often fit better than holding a mutex across an entire async workflow.

### 12.1. Watch out for `synchronized` and asynchronous callbacks

Although Java monitors are reentrant on the same thread, a callback running on a different thread **does not inherit the holder's reentrancy**. Bugs may stay hidden until a callback switches from synchronous to asynchronous execution.

## 13. Exceptions, timeouts, interrupts, and preserving contracts

### 13.1. Every successful acquire must have a matching release

Basic `ReentrantLock` pattern:

~~~java
lock.lock();
try {
    runProtectedOperation();
} finally {
    lock.unlock();
}
~~~

This is non-standalone pseudocode. If `runProtectedOperation()` returns, throws, or exits via a standard exception, `unlock()` still executes as Java unwinds the scope.

**Do not** write:

~~~java
lock.lock();
runProtectedOperation();
lock.unlock();
~~~

If the operation throws, the lock stays held and can stall future requests forever.

### 13.2. Never unlock when acquisition failed

With `tryLock()`:

~~~java
boolean acquired = lock.tryLock();
if (!acquired) {
    return failedToAcquireResult();
}
try {
    return runProtectedOperation();
} finally {
    lock.unlock();
}
~~~

This is pseudocode. Calling `unlock()` when `tryLock` returned false throws `IllegalMonitorStateException` or corrupts control flow. Always check the `acquired` branch.

### 13.3. Handling interrupts with accurate semantics

Blocking APIs like `lockInterruptibly()` and `tryLock(timeout, unit)` can throw `InterruptedException`. If advice catches and handles it without rethrowing, restore the interrupt flag when appropriate using `Thread.currentThread().interrupt()` so outer layers observe cancellation.

Never catch and swallow interrupts only to keep waiting forever; that can hang shutdown.

### 13.4. Having a timeout does not make retries safe

A lock acquisition timeout does not indicate whether the target already committed in an earlier attempt. When retry logic and lock coordination coexist, distinguish:

- **Timeout before entering the critical section:** target may not have run on the current attempt.
- **Timeout while waiting on another operation's result:** side effects may already have occurred.
- **Timeout after commit yet before ACK:** outcome may be uncertain.

Idempotency/reconciliation must be designed at the business boundary; `tryLock(100, MILLISECONDS)` alone cannot solve it.

## 14. Diagnosing deadlocks and contention in the JVM

When a system slows down, do not look only at CPU. A deadlocked program can show **low CPU** while requests make zero progress.

### 14.1. Thread dumps and lock owners

A thread dump can show:

- Threads in `BLOCKED` waiting on an intrinsic monitor.
- Threads in `WAITING` or `TIMED_WAITING` on conditions, parks, Futures, or synchronizers.
- Stack traces showing which advice/target holds or awaits resources.
- Ownable synchronizers/monitor ownership when JVM tooling provides it.
- Lock cycles when diagnostics support cycle detection.

**Never conclude every `WAITING` thread is deadlocked.** A worker may legitimately wait on an empty queue, or a Future may simply still be running. Combine ownership, stack traces, progress, and elapsed time.

### 14.2. `ThreadMXBean` and its limits

Java's `java.lang.management.ThreadMXBean` provides methods to detect certain deadlocks among monitors and ownable synchronizers, such as `findDeadlockedThreads()` on supporting JVMs. `findMonitorDeadlockedThreads()` focuses on monitor deadlocks.

However, a wait cycle passing through HTTP, DB, message queues, or callbacks **may not be detected as a JVM monitor deadlock**. Never treat a `null` result from a detector as proof that the system cannot deadlock.

### 14.3. Observing performance

Key signals:

- Thread blocked time and contention event counts.
- Lock wait time, hold time, and queue depth.
- Throughput in requests/second.
- P50, P95, and P99 latency at each API boundary.
- In-flight request counts, executor queue size, available workers.
- Timeout/acquisition failure rates and retry counts.
- Latency of metrics/audit sinks while advice holds a lock.
- Contended locks broken down by target/key and by pointcut/aspect.

Java Flight Recorder or a profiler can observe monitor/park events when configured. If enabling fine-grained lock tracing in production, assess overhead and avoid logging sensitive payloads.

### 14.4. Recording AOP context properly

When suspecting a lock inside advice, logs/traces should include:

- Aspect/advice or interceptor layer name.
- Join point signature/kind when provided by the framework.
- Non-sensitive invocation identifier.
- Non-secret lock identity/category.
- Acquire attempt, acquired, and released timestamps.
- `proceed` path or awaited callback.
- Timeout, interrupt, or exception status.

Logging only "method X slow" rarely shows whether time went into **lock wait**, **target**, or **sink I/O**.

## 15. Estimating why a global lock inflates latency

Suppose an advice uses a shared lock whose **average hold time** is `H` seconds. Even if the target can scale in parallel, the critical section can serve **at most roughly 1/H operations per second** in an ideal simple model before counting overhead and scheduling.

For example, if `H=0.05s` (50 ms), peak throughput of the **serialized lock** is around 20 calls/s. If one call holds the lock across a 500 ms HTTP request, trailing requests experience long queue delays even when CPU sits idle.

This is an **illustrative estimate**, not a guaranteed SLA: contention depends on arrivals, variance, core counts, lock implementation, and queuing. Tail latency spikes sharply as utilization nears capacity; p99 matters far more than averages alone.

**Right optimization:** shrink **lock hold time** and reduce **how many parties contend on the same lock**. Merely enlarging a thread pool causes more threads to queue behind a lock-limited bottleneck.

### 15.1. One shared lock creates global blast radius

If the same metrics aspect wraps thousands of methods, one slow node stalls completely unrelated methods. Operators sometimes mistake this for DB saturation because many request stack traces appear inside business methods. Inspect lock owners and advice ordering before increasing connection pools.

### 15.2. More locks are not always better

Sharding locks by key can increase parallelism, yet complicates ownership, eviction, and multi-lock operations. A sound concurrent data structure or stateless design is often simpler and safer.

## 16. Lock ordering and transaction/database locks

An advice that opens a database transaction and then invokes the target while holding a Java mutex can create a cross-layer resource order:

~~~text
Thread A: Java lock X -> DB row lock Y
Thread B: DB row lock Y -> callback needs Java lock X
~~~

The program can deadlock **across the JVM and database**. `ThreadMXBean` can see a thread waiting on the DB client yet cannot read DB lock owners to detect the full cycle.

You should:

- Define lock acquisition order across Java, DB, and external resources.
- Avoid external I/O while holding a Java mutex whenever possible.
- Keep transactions short with appropriate isolation levels.
- Enable DB deadlock detection/timeouts per database engine.
- Handle rollback/retry by error type and idempotency.
- Never retry an entire operation after timeout without knowing commit outcome.

**Placement of transaction advice** relative to `proceed` changes when resources are held. This must be tested in integration tests, not only single-aspect unit tests.

## 17. Test matrix for locks in advice

| Test case | What to prove |
| --- | --- |
| Advice records metrics, target runs slowly | Other threads are not blocked by an unneeded global lock |
| Advice holds lock across `proceed` | Competitor must wait or `tryLock` reports busy, as in demo |
| Target throws | Lock released in `finally`; original exception preserved |
| Before advice throws | Cleanup runs for resources acquired prior to throw |
| After advice throws | Lock still released; caller outcome matches contract |
| Paths A→B and B→A | Policy prevents lock inversion |
| Two threads acquire locks in same order | Both finish with no circular wait in test |
| Timeout acquiring lock | Failure branch does not `unlock` an unowned lock |
| Thread interrupted | Exits/cancels per contract without retaining lock |
| Same-thread recursion | Hold counts/reentrancy and state stay intact |
| Callback runs on another thread | No lock↔Future/condition cycle |
| Many concurrent requests | P95/p99, throughput, and wait times meet targets |
| One slow external sink | Does not stall unrelated business operations |
| Cache/short-circuit | Lock not held needlessly; target skipped when blocked |
| Multiple retry attempts | Lock hold time does not span all attempts unintentionally |
| Proxy bypass | Tests cover real caller paths rather than assuming advice always runs |
| Woven class | Verifies pointcut scope, advice precedence, and real join points |
| In-flight shutdown | Does not unlock on wrong thread or hang shutdown |

### 17.1. Real concurrency must be tested

A single-threaded unit test of advice can verify `finally` logic, yet **cannot prove** deadlock freedom when two threads acquire locks in opposite orders. Use latches, barriers, or controlled schedulers to force the interleavings under test.

Never rely on `Thread.sleep(10)` as proof of forcing contention. If a test intentionally constructs a real deadlock to test a detector, isolate it in a process with a watchdog/timeout and clear diagnostics so it never hangs the CI suite.

### 17.2. Assert outcomes, not just logs

A strong lock test verifies:

- Caller result/exception remains accurate.
- Target executes the expected number of times; retries do not duplicate side effects.
- Locks are released on both success and exceptional exits.
- Progress does not stall after timeout or cancellation.
- Unrelated callers are not unintentionally serialized.
- Shared state preserves invariants.
- No long-lived registries/`ThreadLocal` leak references after requests.

## 18. Review process for an aspect that uses locks

1. **Locate all acquisition points:** `synchronized`, `ReentrantLock.lock`, `tryLock`, condition waits, semaphores, or hidden locks inside clients.
2. **Identify lock identity:** global, per-classloader, per-target, per-key, or per-invocation?
3. **Map the critical section:** from acquire to release; mark `proceed()`, external calls, callbacks, `join/get`, and retries.
4. **List protected state/invariants:** if it is just a counter, consider atomic/concurrent primitives.
5. **Draw the lock-ordering graph:** locks across advice, target, DB, event buses, and callbacks.
6. **Check reentrancy:** can a pointcut-matched method re-enter the advice?
7. **Check exception paths:** does every successful acquire release in `finally`?
8. **Check interrupts/timeouts:** what does the lock-failure branch do? Does it alter security/consistency policy?
9. **Check async paths:** does another thread need the lock while the caller awaits a Future?
10. **Check actual AOP scope:** pointcut matches accurately, no proxy/weaver bypass, proper precedence.
11. **Measure under load:** contention, tail latency, throughput, and wait/hold times.
12. **Keep regression tests:** changing aspect ordering or upgrading agents/interceptors must re-run lock-inversion tests.
13. **Check shutdown:** no cross-thread unlock, no unbounded blocking while draining in-flight calls.
14. **Document the contract:** exactly which resource the lock guards, busy policy, retry limits, and failure semantics.

## 19. Common mistakes

1. **"Having `finally` makes holding a lock across the target completely safe."** False: contention and deadlocks from inner code still happen.
2. **"A global lock only slows down the metrics concern."** False: if the lock wraps `proceed`, every matched target can be serialized.
3. **"`ReentrantLock` cannot deadlock."** False: reentrancy handles only same-thread self-acquisition; lock inversion remains dangerous.
4. **"`synchronized` is bad and `ReentrantLock` is always faster."** There is no universal rule.
5. **"If `tryLock()` fails, just treat the request as succeeded."** Wrong if the business invariant was not satisfied.
6. **"A timeout guarantees the operation did not commit."** False when awaiting outcomes from other resources.
7. **"Replacing `lock()` with `tryLock()` solves everything."** No: busy and retry paths still require design.
8. **"`unlock()` can be called from a different callback thread."** `ReentrantLock` has thread ownership; cross-thread unlock is invalid.
9. **"Two different aspects cannot deadlock with each other."** False when they hold locks across a nested call graph.
10. **"Pointcut order does not affect locks."** False: precedence can flip A→B into B→A.
11. **"A `WAITING` thread always means deadlock."** No; it may be legitimately waiting for work.
12. **"A detector finding no deadlock means the system is safe."** False if wait cycles cross DB/network/Futures.
13. **"More threads always increase throughput."** Not when a global lock caps the critical section.
14. **"Per-key locks cannot leak."** Registries can grow unbounded or evict keys at the wrong moment.
15. **"Java locks protect across all processes."** They do not protect other JVMs.
16. **"Storing a lock holder in `ThreadLocal` carries it to async tasks."** No general guarantee exists.
17. **"A metrics aspect needs a shared `startedAt` field."** Per-invocation locals are usually the right choice.
18. **"Hold locks across I/O to preserve event ordering."** Can inflate latency drastically; use proper ordering/delivery mechanisms.
19. **"Lock timeouts and retries do not affect business side effects."** Can trigger duplicate executions or unknown outcomes.
20. **"Recursion happens only inside the target."** Advice itself can call a method matching the pointcut, causing reentrancy.
21. **"Lock hold time never needs measuring."** Measuring only target duration misses delays inside advice.
22. **"Fair locks are always better."** Fairness trades off throughput and scheduling.
23. **"Every AOP engine supports the same join point kinds."** Depends on proxy/weaver and instrumentation scope.
24. **"A single-threaded advice unit test proves deadlock freedom."** Concurrency integration tests are required.
25. **"Unlocking in `finally` makes an operation atomic."** Releasing a mutex is not rolling back a transaction.
26. **"Advice runs only once per logical request."** Retries, recursion, and nested join points can trigger multiple entries.
27. **"All lock contention can be solved with short timeouts."** Can cause cascading failures and retry storms.
28. **"Lock error logs should dump full payloads."** Risks leaking sensitive data and adds I/O right when the system is congested.

## 20. Self-check questions

**Question 1.** Why can `globalLock.lock(); try { proceed(); } finally { unlock(); }` slow down the entire application?  
**Answer:** Because the lock is held across the target and inner advice, including slow I/O or waiting on other locks.

**Question 2.** What does `finally` solve and what does it not solve?  
**Answer:** It ensures the lock is released on normal unwinding, yet neither shortens the critical section nor prevents circular waits.

**Question 3.** T1 holds A waiting for B; T2 holds B waiting for A. What kind of bug is this?  
**Answer:** Lock-order inversion creating a circular wait and deadlock risk.

**Question 4.** Why doesn't a reentrant lock guarantee deadlock freedom?  
**Answer:** Reentrancy only lets the same thread re-acquire a lock it already owns; it does not prevent multiple threads from cross-waiting on distinct locks.

**Question 5.** In the Java example, why did `INVERSION tryLockFailures=2` not hang the program?  
**Answer:** Both threads used nonblocking `tryLock()` for the second lock, got `false`, and released; latches kept state aligned during the attempt.

**Question 6.** Why `ORDERED completed=2`?  
**Answer:** Both workers acquired locks in the same left→right order, completing both calls without inversion in the test.

**Question 7.** A shared timer aspect has a `start` field. Must we lock the entire target to measure accurately?  
**Answer:** Usually no; using a per-invocation local start time avoids races without serializing business calls.

**Question 8.** Should you acquire a `ReentrantLock` and wait on `CompletableFuture.join()` when the callback needs the same lock?  
**Answer:** No; that can create a lock ↔ Future wait cycle across threads.

**Question 9.** `tryLock` returned `false`. Should `unlock` be called?  
**Answer:** No, unless the thread already owns the lock from an earlier acquisition under an explicit contract. Normally unlock only when this attempt succeeded.

**Question 10.** Does `ThreadMXBean.findDeadlockedThreads()` returning `null` prove there is no deadlock involving DB locks?  
**Answer:** No. It does not observe all resources outside the JVM.

**Question 11.** When two pointcuts change precedence order, what should be checked besides logs?  
**Answer:** Lock acquisition graph, critical sections, retry/short-circuit paths, contention, and business side effects.

**Question 12.** What two characteristic risks do per-key locks carry?  
**Answer:** Registry leaks or mis-timed eviction causing two separate locks for the same key; multi-key operations can also deadlock under inconsistent ordering.

**Question 13.** Why doesn't throughput necessarily rise when expanding the thread pool?  
**Answer:** If a global lock caps critical-section completions per second, extra threads mostly increase queue depth.

**Question 14.** What test detects lock inversion without hanging CI?  
**Answer:** Use latches/barriers so two locks are held concurrently, attempt the second lock via nonblocking `tryLock`, assert both fail and clean up; complement with monitoring and integration tests on real chains.

## 21. Summary

**A lock placed in advice has a far wider blast radius than it appears**, because an aspect can apply to many methods/targets and `proceed()` can run arbitrary business logic alongside other concerns. Holding locks too broadly increases contention, lowers throughput, inflates tail latency, and opens paths to deadlock via lock-order inversion, callbacks, Futures, or resources outside the JVM.

The safe approach is to **identify the exact state/invariant needing protection**, use the **shortest contractually valid lock scope**, avoid holding locks across I/O or uncontrolled calls, enforce consistent multi-lock ordering, release in `finally`, and handle timeouts/interrupts deliberately. Prefer per-invocation local state, concurrent counters, or clean ownership designs over slapping a global mutex around a shared field race.

Finally, **test along real AOP paths**: verify proxy/weaving coverage, precedence, concurrency interleavings, and failure paths. A single-threaded test can verify advice logic, yet cannot prove deadlock freedom or adequate throughput. Combine bounded, controlled concurrency tests with thread dumps, lock wait/hold metrics, and representative load benchmarks to keep cross-cutting concerns from becoming system bottlenecks.
