# Verifying VarHandle Atomic Updates and Cleaner Lifecycles (Java 9+, Java 17+ Practice)

## 1. Goals and Acceptance Criteria

Both **`VarHandle`** and **`Cleaner`** arrived in Java 9 and remain valuable in modern JDKs, yet they solve **two completely independent problems**:

- `java.lang.invoke.VarHandle`: accesses a variable under explicit guarantees for **atomicity** and **memory ordering**. It serves low-level counters, status flags, concurrent data structures, and performance-critical libraries.
- `java.lang.ref.Cleaner`: registers a **cleanup action** eligible to run when an object becomes **phantom-reachable** to GC, or **immediately upon calling `Cleanable.clean()`**. For resources needing timely closure, always prefer `AutoCloseable` and `try-with-resources`.

This practice **verifies behavior with measurable assertions**, rather than merely reading Javadoc:

1. Create a `VarHandle` targeting an `int` field and launch 4 concurrent threads. Perform exactly 10,000 increments using both a **CAS loop** and **`getAndAdd`** with zero lost updates.
2. Issue a CAS with a stale `expected` value to confirm it returns `false` without overwriting the current value.
3. Use `setRelease`/`getAcquire` as a cross-thread publication signal, verifying payload visibility in order.
4. Register a simulated resource with `Cleaner`, call `close()` repeatedly, and verify the cleanup action executes **exactly once**.
5. Wrap a second resource in `try-with-resources` to verify deterministic closure. **Tests must not rely on GC running**, because GC timing and cleaner threads carry no execution-time guarantees.

Examples use **Java 17+** standard APIs with zero external dependencies and no real OS files or sockets. When adapting to real native/OS resources, replace the counter action with actual resource release obeying that resource's contract.

## 2. Two Lifecycles: Shared Variables vs. Releasable Resources

```text
        VarHandle / multiple threads             Cleaner / resource lifecycle
        ────────────────────────────             ────────────────────────────
        Thread 1 ──CAS─────────┐                 new TrackedResource()
        Thread 2 ──getAndAdd───┼──> int value       |
        Thread 3 ──CAS─────────┤                   +── cleaner.register(referent, action)
        Thread 4 ──getAndAdd───┘                   |
                    |                             +── close()/clean() called?
             getVolatile()                        |         |
             reads exact 10,000?                  |         +── Yes → action at most once
                    |                             |
             assertion PASS                       +── No  → if GC sees phantom-reachable,
                                                         Cleaner *may* run action later,
                                                         with no deadline guarantee
```

**Never conflate the two mechanisms:**

- Atomic updates guarantee **memory operations on variables** across threads; they do not manage file descriptors, native memory, or OS locks.
- GC already reclaims **Java heap memory**; `Cleaner` is not a way to "free heap faster". It assists cleanup only for **off-heap resources or custom release hooks** explicitly registered by the application.
- Our cleanup action uses `AtomicInteger` to count invocations, yet `AtomicInteger` here is purely a **verification instrument**, not proof of GC execution.

## 3. VarHandle: Variable Access and Access Modes

### 3.1. Obtaining a handle via MethodHandles.Lookup

A `VarHandle` is a strongly typed reference to a variable or family of variables: instance fields, static fields, array elements, or structured off-heap segments. Typical setup for an instance field:

```java
private int value;

private static final VarHandle VALUE;
static {
    try {
        VALUE = MethodHandles.lookup()
                .findVarHandle(Counter.class, "value", int.class);
    } catch (ReflectiveOperationException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

This is a **snippet inside class `Counter`** (full example in Section 6). `MethodHandles.lookup()` checks access rights from the **lookup context**. Inside `Counter`, it has permission to access `private int value`. Across other classes or modules, standard Java access rules and JPMS module boundaries apply; never assume arbitrary access to private fields.

Every `VarHandle` defines a **variable type** and **coordinate types**:

| Variable Target | Obtaining the Handle | Coordinates at Call Site |
| --- | --- | --- |
| Instance field `Counter.value` | `lookup.findVarHandle(Counter.class, "value", int.class)` | `Counter` instance |
| Static field | `lookup.findStaticVarHandle(SomeClass.class, "flag", boolean.class)` | No instance coordinate needed |
| `int[]` element | `MethodHandles.arrayElementVarHandle(int[].class)` | `int[]` array and `int` index |

Instance-field examples: `VALUE.getVolatile(counter)`, `VALUE.compareAndSet(counter, expected, next)`. Array example: `handle.getAndAdd(array, index, 1)`. Passing mismatched coordinates or argument types at call sites throws `WrongMethodTypeException` at runtime.

`VarHandle` instances are immutable and safe to share across threads. **Do not confuse handle immutability with thread safety of every operation**: thread-safety guarantees depend on the **access mode** you invoke.

### 3.2. Each access mode carries different memory guarantees

| Category | Common Methods | Meaning |
| --- | --- | --- |
| Plain | `get`, `set` | Ordinary reads/writes with **no cross-thread volatile ordering guarantees** |
| Opaque | `getOpaque`, `setOpaque` | Opaque coherence/progress guarantees, weaker than acquire/release |
| Acquire/Release | `getAcquire`, `setRelease` | Publishes data before setting a flag and observes data after reading the flag properly |
| Volatile | `getVolatile`, `setVolatile` | Full Java Memory Model volatile semantics |
| CAS | `compareAndSet` | **Atomically** updates if current value equals `expected`; returns `boolean` |
| Compare-and-exchange | `compareAndExchange` | Returns the witness value observed during the compare-and-exchange attempt |
| Atomic read-modify-write | `getAndAdd`, `getAndSet` | Atomically updates and returns the **previous value** |
| Weak CAS | `weakCompareAndSet...` | May suffer spurious failures; requires an appropriate retry loop |
| Fences | `fullFence`, `acquireFence`, `releaseFence` | Low-level memory barriers; use only when proven necessary |

Choose access modes carefully: `setRelease` and `getAcquire` suit a properly designed **publication protocol**, while `getVolatile` and `compareAndSet` give sufficiently strong semantics for our counter example. **Never mix plain `get`/`set` casually with CAS/volatile** expecting every read/write to remain synchronized.

Certain handles or variable types reject specific update modes. For example, a handle to a `final` field does not support write or atomic update modes. Query support via:

```java
boolean supported = VALUE.isAccessModeSupported(
        VarHandle.AccessMode.GET_AND_ADD);
```

This snippet assumes `VarHandle VALUE` in scope; invoking an unsupported access mode throws `UnsupportedOperationException`. Never assume `getAndAdd` is valid on every object type or storage kind.

### 3.3. Why `value++` loses updates

An ordinary `value++` compiles into separate read → add 1 → write steps; adding `volatile` to the field does not make increment atomic. Two threads can both read `7` and both write `8`, resulting in a **lost update**.

`VarHandle` offers two proper fixes:

**CAS loop:**

```java
int oldValue;
do {
    oldValue = (int) VALUE.getVolatile(this);
} while (!VALUE.compareAndSet(this, oldValue, oldValue + 1));
```

- `getVolatile` reads the latest value under volatile semantics.
- `compareAndSet(receiver, expected, update)` writes only if the current value matches `expected`. If another thread won the race, CAS returns `false` and the loop retries with the fresh value.
- A **single attempt** is insufficient when business rules require every call to increment the counter; either loop or handle failure explicitly.
- On `int`, adding 1 past `Integer.MAX_VALUE` wraps around; production counters must guard bounds or use `long`/overflow checks as needed.

**Atomic get-and-add:**

```java
VALUE.getAndAdd(this, 1);
```

This performs an atomic increment on supported numeric types. When you need the previous value:

```java
int previous = (int) VALUE.getAndAdd(this, 1);
```

`previous` is the value **before incrementing**, not the final global total across all threads. In our counter test, we **check the total only after all threads terminate**.

### 3.4. Concurrent verification requires strict completion criteria

This lab configures:

- 4 independent worker threads.
- 2,500 increments per thread.
- Exact expected total: `4 × 2500 = 10000`.
- Wait for every thread to finish via `Thread.join()` before inspecting the sum.
- **Throw `AssertionError` on mismatch**, rather than printing a number for humans to eyeball.

Omitting `join`/completion barriers can read the counter mid-flight and observe a smaller number **even when atomic updates are completely bug-free**. Conversely, passing once proves only that test run under those conditions, not universal safety for arbitrary lock-free algorithms. Run stress iterations and dedicated concurrency checks when building low-level libraries.

## 4. Verifying Memory Ordering: `setRelease` and `getAcquire`

Not all concurrency bugs involve lost increments. When one thread populates data and raises a "ready" flag, the reader must observe the published data **in order**.

**Single-publication** pattern using `Mailbox`:

```java
// Producer thread:
mailbox.payload = 42;
Mailbox.READY.setRelease(mailbox, true);

// Consumer thread:
while (!(boolean) Mailbox.READY.getAcquire(mailbox)) {
    Thread.onSpinWait();
}
int seen = mailbox.payload;
```

This is an **illustrative snippet** assuming `Mailbox` and `READY` from the complete program. Once the consumer observes `ready == true` via `getAcquire` paired with the producer's `setRelease`, writes preceding the release store become visible to reads following the acquire load, guaranteeing `payload == 42` under this protocol.

- `Thread.onSpinWait()` is merely a **JVM/CPU spin-loop hint**, adding no locking and no acquire/release semantics of its own.
- Unbounded spin loops can burn CPU and hang tests. Our demo adds a **5-second deadline** failing on timeout; in production code, prefer `CountDownLatch`, `BlockingQueue`, `Future`, or higher-level synchronizers whenever applicable.
- The flag here is **one-shot**. Reusing a mailbox across multiple send/receive cycles requires a full state/race/ABA protocol—never simply reset `ready = false` in plain mode.
- When complex lifecycles or multi-field invariants are involved, `synchronized` and `java.util.concurrent` primitives are far easier to reason about than custom low-level memory-mode protocols.

## 5. Cleaner: What Is Actually Guaranteed

### 5.1. Registering a referent and cleanup action

`Cleaner.create()` starts a cleaner managing reference tracking; `Cleaner.register(referent, action)` binds a cleanup `Runnable` to an object and returns a `Cleaner.Cleanable`.

```java
private static final Cleaner CLEANER = Cleaner.create();
private final Cleaner.Cleanable cleanable;

TrackedResource(AtomicInteger releaseCount) {
    cleanable = CLEANER.register(
            this, new ReleaseAction(releaseCount));
}

@Override
public void close() {
    cleanable.clean();
}
```

This snippet comes from `TrackedResource` in Section 6. Standard practice: **share one `Cleaner` per library or component** rather than spawning a dedicated cleaner thread per instance.

Calling `cleanable.clean()`:

1. Runs the cleanup action immediately without waiting for GC.
2. Unregisters that `Cleanable`.
3. Executes the **cleaning action at most once** per registration, even across repeated `clean()` calls.
4. Thus `close()` can delegate to `clean()` to deliver idempotent registration cleanup—while custom cleanup logic must still guard against external state mutations or concurrent races outside the registration itself.

If `close()` is never called, the action becomes eligible to run later only once the referent satisfies **phantom reachability** and GC notifies the cleaner. There is zero guarantee **when**—or whether before JVM shutdown—it will run.

### 5.2. Why `Cleaner` does not replace timely file closure

Resources such as file descriptors, sockets, native handles, and off-heap buffers must be freed **immediately when no longer needed** to prevent exhaustion. GC responds to Java heap pressure, **not file-descriptor scarcity**. `Cleaner` is a safety net, never a substitute for deterministic cleanup.

Preferred pattern:

```java
try (TrackedResource resource = new TrackedResource(counter)) {
    // Use resource in scope.
} // Java calls resource.close() automatically even on exception exit.
```

Illustrative snippet. `TrackedResource` implements `AutoCloseable` with `close()` invoking `Cleanable.clean()`. For standard I/O, stick to `FileInputStream`, `Socket`, `Files.newInputStream`, and `try-with-resources`; do not wrap every object in a `Cleaner` when standard deterministic APIs already exist.

### 5.3. Cleanup actions must never hold strong references to the referent

This is the single most common `Cleaner` bug. If `action` is a lambda capturing `this` or a non-static inner class holding an implicit outer reference, the Cleaner retains the action → the action retains the referent → the referent can never become phantom-reachable. **Fallback cleanup will never run.**

Correct pattern:

```java
private static final class ReleaseAction implements Runnable {
    private final AtomicInteger releaseCount;

    ReleaseAction(AtomicInteger releaseCount) {
        this.releaseCount = releaseCount;
    }

    @Override
    public void run() {
        releaseCount.incrementAndGet();
    }
}
```

`ReleaseAction` is a **static nested class** holding independent state needed for cleanup. It holds no reference to `TrackedResource` and never accesses referent fields through `this`. In real resources, an independent `State` holds the native handle or underlying resource wrapper without referencing the outer referent anywhere.

**In this demo**, `AtomicInteger` merely **counts cleanup executions** for verification. It is **not** a native handle, and the demo does not claim any OS file or socket was freed.

### 5.4. At-most-once cleanup does not guarantee cleanup always runs

`Cleaner.Cleanable.clean()` guarantees the registered action executes **at most once**; it does not guarantee automatic GC cleanup will execute **before any specific deadline**. If references remain live or the JVM exits, GC-driven cleanup may never run. Exceptions thrown inside a cleaner-thread action are silently ignored by the thread and never reach callers; keep cleanup actions short, safe, and non-blocking.

Therefore:

- **Deterministic unit tests:** invoke `close()`/`clean()` explicitly and assert the cleanup count; these run reliably in CI.
- **GC observation tests (optional):** you may observe behavior using `WeakReference`, `ReferenceQueue`, or a latch over a bounded wait, yet **never treat `System.gc()` as a promise of immediate collection**. Never ship CI tests that pass only when GC happens to run on time.
- **Production:** enforce explicit cleanup, metrics, and clear ownership; keep `Cleaner` purely as a safety net when callers forget `close()`.

## 6. Complete Java 17+ Program for VarHandle and Cleaner

This single standalone file demonstrates atomic updates, acquire/release signaling, and `Cleaner` lifecycle behavior. It needs no external libraries, uses no deprecated APIs, and never relies on GC timing.

**Save as `VarHandleCleanerDemo.java`:**

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.lang.ref.Cleaner;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class VarHandleCleanerDemo {
    private static final int THREADS = 4;
    private static final int UPDATES = 2500;

    private static final class Counter {
        private int value;
        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup()
                        .findVarHandle(Counter.class, "value", int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int read() {
            return (int) VALUE.getVolatile(this);
        }

        void incrementCas() {
            int oldValue;
            do {
                oldValue = (int) VALUE.getVolatile(this);
            } while (!VALUE.compareAndSet(this, oldValue, oldValue + 1));
        }

        void incrementAtomic() {
            VALUE.getAndAdd(this, 1);
        }

        boolean tryStaleUpdate() {
            return VALUE.compareAndSet(this, -1, 999);
        }
    }

    private static void runWorkers(Runnable task) throws InterruptedException {
        Thread[] threads = new Thread[THREADS];
        for (int i = 0; i < threads.length; i++) {
            threads[i] = new Thread(task, "worker-" + i);
        }
        for (Thread thread : threads) {
            thread.start();
        }
        for (Thread thread : threads) {
            thread.join();
        }
    }

    private static final class Mailbox {
        int payload;
        boolean ready;
        static final VarHandle READY;

        static {
            try {
                READY = MethodHandles.lookup()
                        .findVarHandle(Mailbox.class, "ready", boolean.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }
    }

    private static final class TrackedResource implements AutoCloseable {
        private static final Cleaner CLEANER = Cleaner.create();
        private final Cleaner.Cleanable cleanable;

        private static final class ReleaseAction implements Runnable {
            private final AtomicInteger releaseCount;

            ReleaseAction(AtomicInteger releaseCount) {
                this.releaseCount = releaseCount;
            }

            @Override
            public void run() {
                // Counts events only: example holds no native handle.
                releaseCount.incrementAndGet();
            }
        }

        TrackedResource(AtomicInteger releaseCount) {
            cleanable = CLEANER.register(this, new ReleaseAction(releaseCount));
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Counter cas = new Counter();
        runWorkers(() -> {
            for (int i = 0; i < UPDATES; i++) {
                cas.incrementCas();
            }
        });

        Counter atomic = new Counter();
        runWorkers(() -> {
            for (int i = 0; i < UPDATES; i++) {
                atomic.incrementAtomic();
            }
        });

        int expected = THREADS * UPDATES;
        if (cas.read() != expected || atomic.read() != expected) {
            throw new AssertionError("Lost updates");
        }
        System.out.println("CAS updates: " + cas.read());
        System.out.println("getAndAdd updates: " + atomic.read());
        System.out.println("CAS with stale expected: " + cas.tryStaleUpdate());

        Mailbox mailbox = new Mailbox();
        Thread producer = new Thread(() -> {
            mailbox.payload = 42;
            Mailbox.READY.setRelease(mailbox, true);
        });
        producer.start();

        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (!(boolean) Mailbox.READY.getAcquire(mailbox)) {
            if (System.nanoTime() >= deadline) {
                throw new AssertionError("Mailbox timed out");
            }
            Thread.onSpinWait();
        }
        producer.join();
        System.out.println("Acquire/Release payload: " + mailbox.payload);

        AtomicInteger cleanupCount = new AtomicInteger();
        System.out.println("Cleaner before close: " + cleanupCount.get());
        try (TrackedResource resource = new TrackedResource(cleanupCount)) {
            resource.close();
            resource.close();
        }
        System.out.println("Cleaner after repeated close: " + cleanupCount.get());

        try (TrackedResource another = new TrackedResource(cleanupCount)) {
            // try-with-resources invokes close() upon block exit.
        }
        System.out.println("Cleaner after second resource: " + cleanupCount.get());

        if (cleanupCount.get() != 2) {
            throw new AssertionError("Cleanup count differs from 2");
        }
        System.out.println("Checks: PASS");
    }
}
```

### 6.1. Compiling and running

Using **JDK 17+**, inside the file's directory:

```bash
javac --release 17 -encoding UTF-8 VarHandleCleanerDemo.java
java VarHandleCleanerDemo
```

Verified stdout for this program:

```text
CAS updates: 10000
getAndAdd updates: 10000
CAS with stale expected: false
Acquire/Release payload: 42
Cleaner before close: 0
Cleaner after repeated close: 1
Cleaner after second resource: 2
Checks: PASS
```

The code was **compiled with `javac --release 17` and verified on JDK 24**. If extreme CPU load delays scheduling the producer beyond 5 seconds, the acquire/release check fails deliberately with a timeout instead of hanging; investigate test load rather than assuming acquire/release semantics broke.

No special JVM flags, modules beyond `java.base`, or Maven/Gradle dependencies are needed. In modular projects, these APIs reside in `java.base`, which every module reads implicitly.

### 6.2. What each output line proves

| Line | Target Result | Evidence in Demo |
| --- | --- | --- |
| `CAS updates: 10000` | Zero lost updates under contention | `compareAndSet` retries until success, followed by `join` |
| `getAndAdd updates: 10000` | Atomic read-modify-write matches total calls | `getAndAdd(this,1)` invoked across 4 threads |
| `CAS with stale expected: false` | Refuses write when `expected` mismatches | Current value is 10,000, expected is `-1` |
| `Acquire/Release payload: 42` | Consumer observes published data | Producer writes payload then `setRelease`; consumer spins on `getAcquire` |
| `Cleaner before close: 0` | No resource cleaned up yet | `AtomicInteger` counter initialized to 0 |
| `Cleaner after repeated close: 1` | Single registration cleaned at most once | Explicit `close()` called twice plus automatic close on `try` exit |
| `Cleaner after second resource: 2` | Second resource closed by `try-with-resources` | Second registration cleaned once |
| `Checks: PASS` | Final assertions succeeded | Counter totals and cleanup count match expectations |

**Scope of proof:** this program verifies specific test conditions. It **does not prove** that arbitrary lock-free algorithms written with `VarHandle` are linearizable, ABA-free, or deadlock/livelock-free, nor that every `Cleaner` runs promptly on GC. Those properties require dedicated design and testing.

## 7. Deep Dive into VarHandle Update Operations

### 7.1. Strong CAS, weak CAS, and retry loops

`compareAndSet` is strong CAS: when it returns `false`, the contract guarantees the observed value did not equal `expected` during the atomic comparison. It fits retry loops cleanly as in our demo.

`weakCompareAndSet...` variants permit spurious failures even when `expected` equals the current value. With weak CAS, **always wrap in an appropriate retry loop or fallback path**; never interpret a `false` return as proof another thread mutated the field. Variants also differ in memory-ordering guarantees, so pick the exact variant matching your contract rather than swapping names casually.

CAS does not prevent the **ABA problem** when a variable changes from `A` to `B` and back to `A` between observations. A monotonic test counter has no ABA issue; concurrent linked lists or stacks may require version stamping or different designs.

### 7.2. `getAndAdd` and overflow handling

`getAndAdd` excels when you need **an atomic addition without writing a manual CAS loop**. On `int` fields, arithmetic wraps silently on overflow. Event counters that must never wrap negative should use `long`, range checks, or saturation policies per domain needs.

Because `getAndAdd` returns the **previous** value, if you need the post-increment sequence number, add the delta appropriately and account for overflow. Never print `previous + 1` as if it were the global total across concurrent threads; other threads may have incremented immediately afterward.

### 7.3. Visibility vs. atomicity

Writing `value++` on a `volatile int` field still loses updates. `volatile` governs visibility and ordering of individual reads and writes, not compound read-modify-write transactions. CAS and `getAndAdd` make the compound update atomic.

When using a `VarHandle` on a non-`volatile` field as in our demo, **the access mode** dictates the memory semantics of each access: `VALUE.getVolatile(this)` performs a volatile read, while `VALUE.get(this)` performs a plain read. Omitting `volatile` on the field declaration does not downgrade `getVolatile` to a plain read. Conversely, calling plain `VarHandle.get` on a `volatile` field undermines intuitive ordering if modes are mixed haphazardly.

### 7.4. Failure modes when obtaining or invoking handles

- `findVarHandle` throws `NoSuchFieldException` or `IllegalAccessException`; the demo wraps them in `ExceptionInInitializerError` to fail fast during class initialization.
- Passing wrong receiver/expected/newValue types at call sites throws `WrongMethodTypeException`, because access-mode methods are **signature polymorphic**.
- Unsupported access modes (such as atomic writes on `final` fields) throw `UnsupportedOperationException`; guard generic utilities with `isAccessModeSupported`.
- Across modules, standard access controls and JPMS boundaries still apply. Avoid hacking cross-module access into private fields when cleaner API designs exist.
- Never treat a few error-free multi-threaded test runs as proof of memory ordering across every CPU/JVM architecture; rely on provable happens-before chains or higher-level concurrency primitives.

## 8. Deep Dive into Cleaner Lifecycles

### 8.1. State must stay independent of the tracked referent

In `TrackedResource`, `ReleaseAction` holds only an independent `AtomicInteger`. It **holds no reference to `TrackedResource`** and never captures `this`. That allows the referent to become phantom-reachable if a caller forgets `close()`.

**Fundamentally broken** (do not use):

```java
// Anti-example illustrating the reference-retention bug:
cleanable = CLEANER.register(this, () -> this.releaseNative());
```

A lambda capturing `this` keeps the referent strongly reachable forever, disabling GC-driven cleanup. Replace it with a `static nested class State implements Runnable` holding an **independent handle**, just like Section 6. Never invoke instance methods on the referent from the cleaning action.

### 8.2. Actions must be safe when run asynchronously

When GC triggers a `Cleaner` action, it runs on a dedicated background cleaner thread. Therefore:

- Keep actions **short and non-blocking**, independent of GUI or caller threads.
- Never rely on request `ThreadLocal`s or context class loaders as if cleanup ran on the request thread.
- Keep all data required by the action **self-contained and independent**, and thread-safe if touched concurrently elsewhere.
- Never expect exceptions thrown during background cleanup to notify the main request; handle logging/metrics safely inside the action and rely on explicit `close()` when callers need errors reported.
- Never assume all pending actions run at JVM shutdown, even with `System.exit`.

Whenever a native handle requires timely release or error reporting to callers, **explicit `close()` is the primary interface**; `Cleaner` only mitigates leaks when callers forget while the JVM continues running.

### 8.3. Why not test with `System.gc()` + a fixed sleep?

`System.gc()` is only a **hint to the JVM**; it neither guarantees immediate phantom-reachability processing nor guarantees the cleaner thread runs before your sleep expires. Tests like this are **unreliable**:

```java
// DO NOT use this to assert Cleaner ran deterministically:
System.gc();
Thread.sleep(100);
if (cleanupCount.get() != 1) {
    throw new AssertionError("GC did not run quickly enough");
}
```

Outcomes vary with GC algorithm, heap pressure, JIT optimizations, thread scheduling, and JVM shutdown timing. Instead, write deterministic tests against **explicit `Cleanable.clean()`**, where at-most-once execution is guaranteed by contract. If you run optional GC-observation experiments, label them explicitly as **nondeterministic**, bound wait times, and never enforce them as CI SLAs.

### 8.4. Using `reachabilityFence` with native resources

In wrappers where the JIT might optimize away an unused wrapper reference while its underlying native handle is still active, `Reference.reachabilityFence(resource)` keeps the **referent strongly reachable** up to that program point. This is a specialized tool—it does not trigger GC and never replaces `close()`.

Conceptual snippet:

```java
try {
    // nativeUse(handle); // Real native call in specialized code.
} finally {
    Reference.reachabilityFence(resource);
}
```

Requires `import java.lang.ref.Reference;` with `resource` referring to the handle-owning wrapper. This is **not a standalone program** and is unnecessary for the pure-Java counter demo in Section 6. Add reachability fences only when lifetime analysis of real native resources calls for them.

## 9. Systematic Testing: Separating Deterministic from Nondeterministic Checks

| Test Target | Setup | What It Proves |
| --- | --- | --- |
| 4 CAS threads, 2,500 updates each | Start, `join`, assert total 10,000 | Zero lost updates during that run and workload |
| 4 `getAndAdd` threads | Same setup | Atomic updates reach exact expected sum |
| CAS with mismatched expected | Call `compareAndSet(counter, -1, 999)` at 10,000 | Returns `false`, leaves value unchanged |
| Release/acquire payload handoff | Write payload before release; consumer reads after acquire with timeout | One-shot message-passing protocol check |
| Cleaner `close()` called multiple times | Count invocations via `AtomicInteger` | Registration cleans **at most once** |
| Second resource via `try-with-resources` | Assert cleanup count increments by 1 | Automatic `close()` invoked on block exit |
| Unclosed resource awaiting GC | Separate observational run; non-deterministic | **Never proves deadlines or guaranteed** auto-cleanup |
| Race between `close()` and Cleaner thread | Thread-safe state/action; concurrency stress test with real resource | Requires additional verification tied to resource state |

**Negative verification:** to avoid false-green tests, temporarily break the code in an isolated scratch test (e.g., replace atomic updates with unprotected read-then-write), run repeatedly, and observe lost updates. Still, **one race-free run never proves broken code safe**—and never leave broken variants in production sources.

You can loop the demo multiple times from your shell as a smoke stress test, vary thread/update counts, and attach profilers or concurrency stress tools. Separate correctness tests from benchmarks: atomic latency depends heavily on CPU architecture, contention, tiered compilation, and core topology, so single `System.nanoTime()` timings never serve as rigorous benchmarks.

## 10. When to Prefer Simpler High-Level APIs

`VarHandle` is powerful yet **low-level**. Choose the simplest tool meeting requirements:

| Use Case | More Maintainable Alternative When Sufficient |
| --- | --- |
| Independent integer counter | `AtomicInteger` or `AtomicLong` |
| High-contention counter not needing linearizable reads on every write | `LongAdder`, keeping `sum()` semantics under concurrency in mind |
| Waiting on a producer signal | `CountDownLatch`, `CompletableFuture`, `BlockingQueue` |
| Multi-field invariants | `synchronized`, `ReentrantLock`, or immutable snapshots |
| Files, sockets, streams, JDBC connections | Standard `try-with-resources` and `AutoCloseable` |
| Library-owned native handles | Explicit `close()`, optionally backed by `Cleaner` if lifetime design warrants |

Never reach for `VarHandle` just because it arrived in Java 9 when `AtomicInteger.incrementAndGet()` fits cleanly. Never attach a `Cleaner` to objects holding only `String`/`List` fields with no off-heap resources: GC already frees heap objects automatically.

## 11. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Total count below 10,000 | Non-atomic `value++` or reading total before workers finish | Use CAS loop / `getAndAdd` plus `join()` / completion barrier |
| CAS returns `false` under contention | Another thread updated the field first | Retry with the newly read value when increment must succeed |
| Confused by `getAndAdd` returning "old" value | Contract returns previous value | Distinguish operation return value from post-join total |
| `WrongMethodTypeException` invoking `VarHandle` | Mismatched variable/coordinate types at signature-polymorphic call site | Check `varType()`, `coordinateTypes()`, `int` vs `long`, and receiver |
| `UnsupportedOperationException` on `final` field | Writes/atomic updates unsupported on final fields | Check `isAccessModeSupported` and target a mutable variable |
| Consumer sees ready flag yet stale payload | Broken happens-before publication, e.g., mixing plain mode | Pair `setRelease`/`getAcquire` properly or use higher-level primitives |
| Busy spin saturates CPU | Unthrottled `getAcquire` loop | Use `CountDownLatch`/`BlockingQueue` or appropriate backoff |
| `Cleaner` never cleans unclosed resource | Action captures `this`/referent, or referent stays strongly reachable | Use independent `static State` and eliminate strong back-references |
| `Cleaner` runs later than expected | GC/cleaner timing is unspecified | Rely on explicit `close()` + `try-with-resources` |
| Duplicate `close()` double-frees resource | Custom cleanup isn't idempotent or races concurrently | Delegate to `Cleanable.clean()` and make state transitions thread-safe |
| Resource leaks on process exit despite `Cleaner` | `Cleaner` is not a shutdown hook or deadline guarantor | Implement explicit shutdown/close lifecycles |
| `System.gc()` test flakes between PASS and FAIL | Test asserts unguaranteed GC timing | Test `clean()` deterministically; label GC checks purely observational |
| Cleanup exceptions vanish from caller thread | Background cleaner thread eats exceptions | Log/record metrics safely inside action and report errors via explicit `close()` |
| Demo passes, real native resource still leaks | Demo only increments `AtomicInteger` instead of releasing OS handles | Integrate real native release calls and test on target OS |

## 12. Extension Exercises with Concrete Criteria

1. **Arrays and `VarHandle`:** use `MethodHandles.arrayElementVarHandle(int[].class)` targeting `array[0]`, increment across threads via `getAndAdd(array, 0, 1)`, join, and assert total equals `threads × updates`. Note how `int[]` coordinates differ from field handles.
2. **Comparing update modes:** test the CAS loop and `getAndAdd` separately on identical workloads; verify **exact correctness first**, then compare performance with proper benchmarking tools (JMH) rather than single-run stdout.
3. **Double-close protection:** create 10 distinct `TrackedResource` instances, call `close()` a varying number of times on each, and assert cleanup count equals 10 (assuming all closed), not the total number of `close()` calls.
4. **Independent `State` extraction:** replace the `AtomicInteger` counter inside `ReleaseAction` with a simulated handle ID and `released` flag, ensuring zero reference to the referent and at-most-once release.
5. **Interacting `use()` and `close()`:** design an API with `use()`, `close()`, and rejection of `use()` after close; test concurrent races with explicit synchronization instead of relying on `Cleaner` for open/closed state.
6. **Observational GC run:** allocate a resource intentionally without `close()`, drop strong references, and observe cleanup via count/latch. Document explicitly that execution is "possible later with no timing guarantee", never asserting completion within 100 ms.

## 13. Practical Application Checklist

1. Identify shared variables, invariants, and required memory ordering before creating a `VarHandle`.
2. Choose exact access modes: CAS/`getAndAdd` for atomic updates; release/acquire for provable publication protocols; never mix modes haphazardly.
3. Enforce deterministic test criteria: `threads × updates`, completion barriers, assertions, and bounded timeouts.
4. Guard `WrongMethodTypeException` and unsupported modes in generic utilities; never assume uniform coordinates across handles.
5. Account for `int`/`long` overflow, ABA, and contention in complex lock-free structures.
6. For closable resources: **use `AutoCloseable` + `try-with-resources` first**, keeping `Cleaner` strictly as fallback.
7. Keep `Cleaner` actions free of referent references via static nested state; make actions short, self-contained, and thread-safe.
8. Test explicit `clean()` at-most-once semantics deterministically; never rely on `System.gc()`/sleep to prove lifecycle guarantees.
9. Consult the active JDK's API documentation and test on target OS/JDK deployments for native resources or low-level concurrency.
10. On Java 17+, solve these tasks cleanly with standard APIs without resorting to deprecated finalizers or internal `Unsafe`.

## Authoritative Current Java Documentation

- Oracle Java SE 25: [`VarHandle` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/VarHandle.html) — variable/coordinate types, access modes, atomicity, and memory ordering; introduced in Java 9.
- Oracle Java SE 25: [`MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — `findVarHandle` and field access checks.
- Oracle Java SE 25: [`Cleaner` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Cleaner.html) — registration, phantom reachability, referent-free actions, and JVM shutdown behavior.
- Oracle Java SE 25: [`Cleaner.Cleanable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Cleaner.Cleanable.html) — `clean()` unregistration and at-most-once execution.
- Oracle Java SE 25: [`Reference.reachabilityFence`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Reference.html#reachabilityFence(java.lang.Object)) — keeping a referent strongly reachable up to a chosen program point.
- Oracle Java SE 25: [`AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) and [`AutoCloseable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html) — higher-level choices for counters and deterministic resource closing.
