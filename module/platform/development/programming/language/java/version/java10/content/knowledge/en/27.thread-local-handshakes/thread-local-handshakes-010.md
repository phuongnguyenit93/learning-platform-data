# Distinguishing HotSpot's Thread-Local Handshakes from Java's ThreadLocal Variable

> **Java 10 — Thread-Local Handshakes.** **Thread-Local Handshakes (JEP 312)** are an **internal HotSpot JVM mechanism** enabling coordination work with one or more JavaThreads in a safe state **without necessarily bringing every Java thread into a global safepoint**. **`java.lang.ThreadLocal<T>`**, on the other hand, is a **public application API** giving each Java `Thread` its own value bound to a `ThreadLocal` key. The two mechanisms share only the phrase "thread-local"; they **do not replace each other, do not invoke each other, and serve different purposes**. This lesson uses APIs still applicable on modern JDKs and does not instruct using unsupported HotSpot internals or legacy techniques.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Accurately state the purpose of **JEP 312 — Thread-Local Handshakes**, introduced in **JDK 10**, and why it reduces the need for JVM-wide stops in certain operations.
2. Explain differences among **global safepoint**, **per-thread handshake**, and **per-thread data storage** via `ThreadLocal`.
3. Distinguish which APIs are **public Java SE** for applications versus **internal VM infrastructure** with no public calls like `Thread.handshake()`.
4. Use `ThreadLocal.withInitial`, `get`, `set`, and `remove` per contract; know `initialValue` can be re-invoked after `remove`.
5. Understand that `static final ThreadLocal` is a **shared key** with **per-thread values**, not a static variable sharing a single value across all threads.
6. Identify risks of **context leakage between requests** when a thread pool reuses platform threads and the application forgets `remove()`.
7. Distinguish `ThreadLocal` from `InheritableThreadLocal`, and avoid assuming data automatically propagates across `ExecutorService`, `CompletableFuture`, or new threads.
8. Understand `ThreadLocal` does not create synchronization, replace `volatile`/locks, or make a **shared mutable referenced object** thread-safe.
9. Explain relationships with **virtual threads (Java 21+)** and choosing **`ScopedValue` (final API since JDK 25)** for read-only, scoped contextual data.
10. Run a standalone Java 17+ lab, verify **16 deterministic lines of stdout**, and clearly recognize the lab only demonstrates `ThreadLocal`—**not an experiment calling a VM handshake**.
11. Diagnose safepoint/handshake issues using JDK-appropriate tools without conflating JVM logs with user-level `ThreadLocal`.
12. Explain and correct common misconceptions through answered exercises.

## 2. Two Similarly Named Concepts at Different Abstraction Layers

| Criterion | Thread-local handshake — JEP 312 | `ThreadLocal<T>` — Java API |
| --- | --- | --- |
| Operating layer | **Inside HotSpot VM**, mechanism coordinating with JavaThreads and safepoints | **In Java applications**, class in `java.lang` |
| Introduced | JDK **10** feature | Class since **Java 1.2**; `withInitial` since Java 8 |
| Purpose | Execute certain VM callbacks/operations in a **safepoint-safe** thread state, avoiding VM-wide safepoints when feasible | Store and retrieve **one separate value** per `Thread` for the same key |
| Entities involved | VM-internal JavaThread, VM operation, callback | `ThreadLocal<T>`, value `T`, `Thread.currentThread()` |
| Input | Scheduled by VM/HotSpot; applications do not supply a Java `Runnable` via a public handshake API | Applications call `get()`, `set(value)`, `remove()` |
| Consequences | Can affect VM coordination latency, thread-stop scope, time to safepoint | Affects request state lifecycle, per-thread isolation, allocation/retention |
| Can pause threads? | May need target thread in safe state during operation | `get/set/remove` carry no meaning of "stopping other threads" |
| Shares data across threads? | Not a mechanism to pass user request context | **No**; each thread has its own value unless an object/reference is shared manually |
| Auto-cleans `ThreadLocal` values? | **No** such contract | Applications must call `remove` at the appropriate scope or on thread exit |
| Portability | Implementation details **depend on HotSpot and JDK version** | Public Java SE API with Javadoc contract |
| Example | VM performs work on one target JavaThread without all JavaThreads entering a global safepoint | Worker A holds `request-A`, worker B holds `request-B` under the same `ThreadLocal` key |

**One-sentence distinction:** a handshake is **how the VM coordinates safe execution of internal work on a thread**; `ThreadLocal` is **where an application holds per-thread private state**. Here "local" **does not** imply the two mechanisms share data storage, an API, or a synchronization mechanism.

## 3. JEP 312: What Problem Do Thread-Local Handshakes Actually Solve?

### 3.1. What is a global safepoint?

In HotSpot, certain tasks require the VM to have sufficiently stable state to observe or manipulate thread/stack/metadata data. A **global safepoint** is a coordination form bringing relevant JavaThreads to a safe state so the VM can perform required work; threads do not arbitrarily keep executing Java code until the operation completes.

Simple diagram:

```text
Global safepoint (illustration):
VM:       request safepoint -> wait for A,B,C to reach safe state
Thread A: run -------------> [safe / waiting] -----------> resume
Thread B: run ------------------> [safe / waiting] ------> resume
Thread C: run ---------> [safe / waiting] ---------------> resume
VM:                           [execute VM operation]
```

This is a **conceptual model**, not a mandatory or exact step-by-step timeline of every GC/VM algorithm. Threads may be in native, blocked, or other states considered safepoint-safe by the JVM. Do not think of a global safepoint as "all OS threads always pause at the exact same instruction."

A global safepoint incurs **coordination and waiting** costs; if an operation truly only needs to observe/modify **one** thread's state, bringing all JavaThreads to a safepoint can be overly broad.

### 3.2. Per-thread handshake: narrower scope

**JEP 312** added infrastructure so the VM can run callbacks for **one or a group of JavaThreads** in a safe state, without always needing a global VM safepoint.

```text
Thread-local handshake (illustration, target=B):
VM:       request operation for B ----> operation completes
Thread A: run -------------------------------------------> run
Thread B: run -> [safepoint-safe] -> [callback] -> resume
Thread C: run -------------------------------------------> run
```

A handshake operation can be executed by the **target JavaThread** when it reaches a suitable checkpoint, or under safe conditions handled by a **VM thread** while the target is blocked. Execution details depend on version, operation, and thread state.

Do not assume:
- The target is guaranteed "never paused at all";
- The callback is a `Runnable` Java code can register;
- The VM will never need a global safepoint again;
- A stuck/native/blocked thread will always be processed instantaneously;
- Since JEP 312, all GC/JIT/thread dumps use handshakes;
- Performance across all workloads improves by a fixed ratio.

**The goal is narrowing coordination scope where feasible**, not eliminating every pause or every global safepoint mechanism.

### 3.3. "Thread-local" in handshakes does not mean reading or writing `ThreadLocal`

The VM may need access to a safe thread state to perform internal work, such as handling aspects related to thread stacks or runtime state as permitted by the implementation. Never deduce from the name "thread-local handshake" that the VM is:

- calling `ThreadLocal.get()`;
- transferring thread A's `ThreadLocal` to thread B;
- clearing `ThreadLocalMap` at the end of a request;
- starting or ending an application transaction;
- creating a "thread-local database connection";
- reordering program messages;
- providing a new Java synchronization primitive to programmers.

**JEP 312 is a change inside the VM**, not an update to `java.lang.ThreadLocal` semantics.

### 3.4. A handshake is not a network signal or HTTP protocol

"Handshake" also appears in TLS/HTTP/networking. Here, the word refers only to **coordination between the VM and an internal JavaThread**. No sockets, TLS certificates, requests/responses, or network keys are directly involved in JEP 312.

When reading logs, write **HotSpot thread-local handshake** explicitly to avoid confusing it with an application network protocol handshake.

## 4. Global Safepoints, Handshakes, and Synchronization Are Three Different Things

| Mechanism | Coordination subject | Public API for apps? | Example need |
| --- | --- | --- | --- |
| VM-wide safepoint | Multiple JavaThreads involved in a VM task | Apps do not call it directly for VM operation | Certain memory collection or VM-level operations |
| HotSpot thread-local handshake | One or more JavaThreads in safepoint-safe state | **No** `Thread.handshake()` in Java SE | VM work needing a specific thread |
| `synchronized` | Entry to critical section on a Java monitor | **Yes** | Prevent races when multiple threads mutate the same object |
| `Lock`/`ReentrantLock` | Application-controlled lock | **Yes** | Mutual exclusion and coordination at the Java layer |
| `volatile` | Visibility/ordering rules for Java variables | **Yes** | State publication and coordination under Java Memory Model |
| `CountDownLatch` / `Phaser` | Coordinating Java tasks/threads | **Yes** | Waiting for a task group to reach a milestone |
| `ThreadLocal<T>` | Binding a value to the current thread | **Yes** | Storing request context or per-thread private buffers |
| `ScopedValue<T>` (JDK 25+) | Binding data to a **dynamic scope** | **Yes** since JDK 25 | Passing read-only context down a call chain |

**Common misconception:** "Because JDK 10 has handshakes, applications no longer need locks." False. Handshakes are **VM-internal**; they provide neither mutual exclusion nor happens-before between `x++` instructions across two application threads.

### 4.1. Example: `counter++` is still a race

```java
// Illustrative NON-thread-safe code.
class BadCounter {
    int counter = 0;
    void addOne() {
        counter++;
    }
}
```

`counter++` is a non-atomic read-modify-write operation. JEP 312 **does not change** this logic. When incrementing a shared counter, consider `AtomicInteger.incrementAndGet()`, locks, or a shared-nothing design suitable for the workload.

`ThreadLocal<Integer>` can create **a separate counter per thread**, yet that does not solve "counting total system-wide requests" unless you define an aggregation mechanism and consistency rules.

## 5. How Does `java.lang.ThreadLocal<T>` Work?

### 5.1. One ThreadLocal key, multiple per-thread values

`ThreadLocal<T>` is **a key object** that different threads can hold a reference to. Calling `get()` looks up **the current thread's value** bound to that key object.

```java
private static final ThreadLocal<String> REQUEST_ID =
        ThreadLocal.withInitial(() -> "UNSET");
```

This is a **field declaration inside a class**, not a complete program.

- `private static final`: the class holds **one reference to the ThreadLocal key**, preventing field reassignment.
- `ThreadLocal.withInitial`: when a thread lacks a value on its first `get()`, the supplier can run to produce an initial value.
- `REQUEST_ID.set("A")` on Thread A **does not** modify Thread B's slot.
- `REQUEST_ID.get()` on Thread B returns **B's value**, not `"A"` by default.
- `REQUEST_ID.remove()` deletes **only the current thread's value** for that key; other threads are unaffected.

Diagram:

```text
One key:
     REQUEST_ID (ThreadLocal<String>, static final)
            |
            +-- Thread A -> "request-A"
            |
            +-- Thread B -> "request-B"
            |
            +-- main     -> "request-main"

A.set("new-A") does not change B or main.
A.remove() does not clear slots in B or main.
```

That is **per-thread value storage**, not a VM handshake.

### 5.2. Methods to know

| API | Main contract | Pitfalls |
| --- | --- | --- |
| `new ThreadLocal<>()` | Creates key with default initial value `null` | `get()` may return `null` if `set` wasn't called |
| `ThreadLocal.withInitial(supplier)` | Creates key with initial value from supplier | Supplier can be called **per thread**, and again after `remove` |
| `get()` | Reads current thread's value; initializes if absent | Does not "read another thread's value" |
| `set(value)` | Binds value to current thread | No automatic scope cleanup |
| `remove()` | Deletes current thread's value | Subsequent `get()` can run initial supplier again |
| `InheritableThreadLocal<T>` | Can inherit value when a child thread **is created** | Not automatic context propagation across task pools |

`ThreadLocal` Javadoc uses request ID/transaction ID examples and states each thread holds an implicit copy as long as the thread is alive and the `ThreadLocal` instance is accessible. The critical operational point is that **thread pools typically outlive requests**, so `finally { threadLocal.remove(); }` is good practice when you control the setting code.

### 5.3. Per-thread value does not mean the underlying object is deep-copied

`ThreadLocal<List<String>>` can give each thread a **List reference**, yet if the supplier or code assigns **the same List object** to multiple threads, those threads still share a mutable object.

Anti-pattern example:

```java
// INCORRECT ILLUSTRATION: every thread receives the same list object.
static final java.util.List<String> SHARED =
        new java.util.ArrayList<>();

static final ThreadLocal<java.util.List<String>> WRONG =
        ThreadLocal.withInitial(() -> SHARED);
```

`WRONG` has per-thread slots, yet every slot points to the same `SHARED`; one thread adding elements to `SHARED` affects other threads.

Better usage if per-thread buffers are genuinely needed:

```java
static final ThreadLocal<StringBuilder> BUFFER =
        ThreadLocal.withInitial(StringBuilder::new);
```

This allocates a **new `StringBuilder` when a thread initializes its slot**, not a fresh copy per task. If worker threads live long, `StringBuilder` can retain a large capacity after a request; consider `remove` or local variables rather than holding oversized buffers indefinitely.

## 6. Practical Scenario: Request Context and Thread Pools

### 6.1. Why do thread pools cause "stale previous request" bugs?

`ExecutorService` commonly reuses the same platform thread to run sequential tasks. For example:

```text
One worker thread handles:
Task 1 -> REQUEST_ID.set("alice") -> finishes WITHOUT remove
Task 2 -> REQUEST_ID.get()         -> sees "alice" (old value)
Task 3 -> ...
```

That is **cross-task context leakage**, which can corrupt logs/tracing, tenant isolation, or authorization if code trusts this context.

**JEP 312 does not solve this automatically.** HotSpot handshakes know nothing of business "request completion" semantics and have no contract to call `ThreadLocal.remove` for applications.

### 6.2. Safe pattern: set + try/finally + remove

```java
static final ThreadLocal<String> REQUEST =
        ThreadLocal.withInitial(() -> "UNSET");

static void processOneRequest(String requestId) {
    REQUEST.set(requestId);
    try {
        doBusinessWork(); // reads REQUEST.get() on the same thread
    } finally {
        REQUEST.remove();
    }
}
```

**This is an illustrative snippet inside a class**; `doBusinessWork` must be defined to compile standalone. `finally` still executes if `doBusinessWork` throws a normal exception, preventing request state from lingering on a reused worker thread. If the thread already held a **parent scope** value beforehand, this code **deletes the parent value** instead of restoring it; for nested scopes, design an explicit `save/restore` policy or consider `ScopedValue` for read-only contexts.

Never place `remove()` only on the success path. Exceptions and cancellations also require cleanup; if a task dies in a way unable to run Java cleanup (e.g., process killed), do not claim `finally` solves all shutdown cases.

### 6.3. Why doesn't `ThreadLocal` auto-propagate across `CompletableFuture`?

A `CompletableFuture.supplyAsync(...)` chain can execute on another pool and another thread. `ThreadLocal` **does not automatically transfer** the submitting thread's value to the worker thread.

Example:

```java
// ILLUSTRATION inside a method: do not rely on context propagation.
REQUEST.set("request-123");
java.util.concurrent.CompletableFuture<String> future =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> REQUEST.get()
        );
```

Java SE does not guarantee `future` will read `"request-123"`. It will read the slot of whichever thread the executor uses, which may be the initial value or a leftover value. Never explain this as "JDK 10 handshakes will pass the request ID to the task"; those are two completely separate mechanisms.

If an application framework supports explicit propagation, use the framework's contract or **pass context as a parameter** to the task. For read-only request context on JDK 25+, `ScopedValue` can simplify some cases, yet **does not automatically cross arbitrary executors**.

### 6.4. Do not use `ThreadLocal` as a system-wide data store

If the goal is:
- counting total requests application-wide;
- storing shared configuration;
- JVM-wide consistent caching;
- exchanging messages between two threads;

`ThreadLocal` is usually inappropriate: it isolates data per thread rather than sharing state in a controlled way. Use safely published immutable objects, concurrent collections, atomic types, queues, or storage services per system design.

## 7. Complete Java Lab: Distinguishing Per-Thread State from Handshakes

The lab uses **Java 17+ public APIs**, without HotSpot reflection, `Unsafe`, or JNI. It demonstrates exact behaviors:
- Main holds `request-main`.
- Two executors have separate worker threads so each worker reads initial value `UNSET`.
- Workers A and B store distinct request IDs.
- Worker A is reused without retaining old context when `remove` is in `finally`.
- Intentionally omitting `remove` in one task causes **contamination** in the next task on the same worker.
- Regular `ThreadLocal` is not inherited by child threads; `InheritableThreadLocal` can inherit at child thread creation.
- The lab **cannot and does not attempt** to directly invoke a VM thread-local handshake.

### 7.1. File `ThreadLocalVsHandshakeLab.java`

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class ThreadLocalVsHandshakeLab {
    private static final ThreadLocal<String> CONTEXT =
            ThreadLocal.withInitial(() -> "UNSET");

    private static final InheritableThreadLocal<String> INHERITED =
            new InheritableThreadLocal<>();

    record Snapshot(String before, String inside, String after) {
    }

    static String businessHelper() {
        return CONTEXT.get();
    }

    static Snapshot handle(String request) {
        String before = CONTEXT.get();
        String inside;

        try {
            CONTEXT.set(request);
            inside = businessHelper();
        } finally {
            CONTEXT.remove();
        }

        return new Snapshot(before, inside, CONTEXT.get());
    }

    static void printSnapshot(String label, Snapshot s) {
        System.out.println(label + " before: " + s.before());
        System.out.println(label + " inside: " + s.inside());
        System.out.println(label + " after remove: " + s.after());
    }

    public static void main(String[] args) throws Exception {
        CONTEXT.set("request-main");

        // Each single-thread executor has its own worker thread.
        ExecutorService a = Executors.newSingleThreadExecutor();
        ExecutorService b = Executors.newSingleThreadExecutor();

        try {
            Future<Snapshot> one =
                    a.submit(() -> handle("request-A"));
            Future<Snapshot> two =
                    b.submit(() -> handle("request-B"));

            Snapshot first = one.get();
            Snapshot second = two.get();

            // Second task on A reuses the same worker thread A.
            Snapshot reused =
                    a.submit(() -> handle("request-C")).get();

            // Only main prints results, avoiding nondeterministic stdout order.
            System.out.println("main initial: " + CONTEXT.get());
            printSnapshot("worker A", first);
            printSnapshot("worker B", second);
            printSnapshot("worker A reused", reused);
            System.out.println("main still: " + CONTEXT.get());

            // BUG ILLUSTRATION: intentionally omit remove() in one task.
            a.submit(() -> CONTEXT.set("LEAKED-A")).get();

            // Subsequent task reads the leftover value on the same worker.
            String contaminated = a.submit(() -> {
                String seen = CONTEXT.get();
                CONTEXT.remove(); // Clean up right after demonstrating the bug.
                return seen;
            }).get();

            System.out.println(
                    "pool contamination before cleanup: "
                            + contaminated);
            System.out.println("pool after cleanup: "
                    + a.submit(() -> CONTEXT.get()).get());

            // New child thread: regular ThreadLocal is NOT inherited.
            INHERITED.set("parent-label");
            AtomicReference<String> plainInChild =
                    new AtomicReference<>();
            AtomicReference<String> inheritedInChild =
                    new AtomicReference<>();

            Thread child = new Thread(() -> {
                plainInChild.set(CONTEXT.get());
                inheritedInChild.set(INHERITED.get());
            });

            child.start();
            child.join();

            System.out.println("child plain ThreadLocal: "
                    + plainInChild.get());
            System.out.println("child inherited label: "
                    + inheritedInChild.get());
        } finally {
            INHERITED.remove();
            CONTEXT.remove();
            a.shutdown();
            b.shutdown();

            if (!a.awaitTermination(5, TimeUnit.SECONDS)) {
                a.shutdownNow();
            }
            if (!b.awaitTermination(5, TimeUnit.SECONDS)) {
                b.shutdownNow();
            }
        }

        System.out.println(
                "main after cleanup: " + CONTEXT.get());
    }
}
```

### 7.2. Compile and run

Use a supported/security-updated **JDK 17+**; old JDK 10 is unnecessary:

```bash
javac ThreadLocalVsHandshakeLab.java
java ThreadLocalVsHandshakeLab
```

The code uses Java 16 `record`, `ExecutorService`, and public `ThreadLocal`. No Maven/Gradle or external libraries are needed.

### 7.3. Exact stdout: 16 lines

```text
main initial: request-main
worker A before: UNSET
worker A inside: request-A
worker A after remove: UNSET
worker B before: UNSET
worker B inside: request-B
worker B after remove: UNSET
worker A reused before: UNSET
worker A reused inside: request-C
worker A reused after remove: UNSET
main still: request-main
pool contamination before cleanup: LEAKED-A
pool after cleanup: UNSET
child plain ThreadLocal: UNSET
child inherited label: parent-label
main after cleanup: UNSET
```

These are **16 verified lines** on a modern JDK. Threads may finish in varying order inside executors, yet **main waits on `Future.get()` and only main prints snapshots**, so the 16-line order does not depend on scheduling. The contamination case is also deterministic because `newSingleThreadExecutor` guarantees executor A's tasks run sequentially on one worker, and the program intentionally omits cleanup between those two tasks.

### 7.4. Analyzing output by scenario

**Main differs from both workers:** `main initial` is `request-main`. `worker A/B before` are both `UNSET` because `ThreadLocal` is not normally inherited from main. Worker A stores `request-A`, worker B stores `request-B`; the two values do not overwrite each other.

**After `remove`:** `worker A after remove` and `worker B after remove` are both `UNSET`. In the lab, calling `get` after `remove` triggers the `withInitial` supplier returning `UNSET`. Do not mistakenly assume `remove` forces `get()` afterward to return `null`; it depends on the initial value.

**Worker A's second task:** line `worker A reused before: UNSET` shows the next task does not see `request-A` because the prior handler cleaned up. This is **per-task** lifecycle managed by the application itself, not cleaned up by a JVM handshake.

**Contamination bug:** the special task `CONTEXT.set("LEAKED-A")` intentionally lacks `finally`. The next task on **that same worker A** sees `LEAKED-A` and then calls `remove`, so the subsequent line returns to `UNSET`. Never intentionally omit cleanup like this in production.

**Main remains unchanged:** `main still: request-main` because workers A/B do not modify main's `ThreadLocal` slot.

**Child thread:** a new thread created from main **does not auto-inherit** ordinary `CONTEXT`, so `child plain ThreadLocal: UNSET`. `INHERITED` is an `InheritableThreadLocal`; it held `parent-label` when the child thread was created, so the child reads that value.

**Main after cleanup:** `main after cleanup: UNSET`; after `CONTEXT.remove`, the final `get` re-creates the initial value. This is `ThreadLocal` API output, **not a VM handshake measurement**.

### 7.5. Why use `try/finally` and `Future.get()`?

- `try/finally` in `handle` makes clear that "one request owns the context during its handling scope and deletes it on exit."
- `Future.get()` awaits tasks and brings results back to main for deterministic printing. It **does not** make thread-local data global; values are returned via the **returned `Snapshot` object**.
- `shutdown`/`awaitTermination` release executors so the demo does not leave thread pools alive indefinitely.
- `AtomicReference` only receives child values after `join`; it is not how JVM handshakes share context.
- `ThreadLocal.withInitial` ensures predictable initial state in the example, without requiring every application to use `"UNSET"` as a sentinel.

## 8. ThreadLocal Lifecycle: Cleanup, Nesting, and Memory Retention

### 8.1. Why can values outlive a request?

Per Javadoc, a thread holds a copy of a `ThreadLocal` value while the thread is alive and the entry remains accessible. Thread pools commonly keep platform threads alive across thousands of requests. If code places a large object into `ThreadLocal` without removing it, that object can be retained far longer than the business scope.

**Two consequences to distinguish:**

1. **Context contamination:** request B reads request A's data on a reused worker, risking logic/security bugs.
2. **Memory retention:** a large object, cache, buffer, or session context stays retained long-term, inflating footprint.

Not **every** use of `ThreadLocal` is a memory leak. A worker-private cache may be intentionally long-lived; the issue is **value lifetime mismatching data lifetime**. Never rely on VM handshakes to clean up orphaned values automatically.

### 8.2. Nested scopes should not erase parent context

If an application has:

```text
Outer request context = A
    |
    +-- inner operation temporarily sets context = B
    |
Outer still needs to see context = A
```

then inner calling `remove` before returning will **not automatically restore A**. One approach when forced to use `ThreadLocal` is saving the prior value before changing it and restoring it in `finally`:

```java
String previous = CONTEXT.get();
CONTEXT.set("inner-context");
try {
    doInnerWork();
} finally {
    CONTEXT.set(previous);
}
```

This is **an illustrative snippet inside a class defining `CONTEXT` and `doInnerWork`**. It works if the application intentionally treats `previous` as the value to restore, yet **does not distinguish** "no entry present" from "entry holding an initial value equal to `previous`." When "absent vs. present" must be tracked accurately, design an appropriate context wrapper/lifecycle. For **read-only** contexts on JDK 25+, `ScopedValue` avoids several reassignment/cleanup pitfalls.

### 8.3. Do not keep sensitive info longer than needed

Never place passwords, access tokens, tenant data, or sensitive info in `ThreadLocal` assuming the JVM will securely scrub them when a request ends. `remove()` drops the reference on the current thread yet makes no promise to zero bytes in the heap, stack, logs, or core dumps. Apply data minimization, short lifetimes, access controls, and application security policies.

A **non-secret request ID** is a clearer example for learning; production must govern what data may be stored/logged and for how long.

### 8.4. Do not manipulate another thread's ThreadLocal by "switching to a handshake"

Public `ThreadLocal.get/set/remove` operate on the **calling thread**. There is no Java SE `ThreadLocal.removeFrom(otherThread)` API for this purpose. Internal VM handshakes **do not** grant permission to mutate application variables belonging to other threads.

If per-task cleanup is required, place cleanup logic **inside the task running on the worker itself**, or use a request-context framework with explicit contracts.

## 9. `InheritableThreadLocal` Is Not a Mechanism for Every Task

`InheritableThreadLocal<T>` extends `ThreadLocal<T>` so values from a parent can be inherited when **creating** a child thread. By default, the child receives **the same value reference** as the parent; to transform it, override `childValue`.

### 9.1. Difference at child creation time

Example:

```java
static final InheritableThreadLocal<String> LABEL =
        new InheritableThreadLocal<>();

LABEL.set("parent");
Thread child = new Thread(() -> {
    System.out.println(LABEL.get());  // Can be "parent".
});
child.start();
child.join();
LABEL.remove();
```

This is an **illustrative snippet in a method/class**; to run standalone, add a class, `main throws Exception`, or handle `InterruptedException`.

### 9.2. With thread pools, worker creation time differs from task submission time

An `ExecutorService` may have created worker threads before a request arrived. When the parent later modifies `InheritableThreadLocal` at submission time, existing workers **do not automatically** pick up the new value. A worker might inherit a value when the thread **was initially created**, and keep seeing it for later tasks, causing confusion or context leaks.

Do not use `InheritableThreadLocal` to propagate principal/request context across arbitrary thread pools without an explicit framework propagation contract.

### 9.3. Inheriting a mutable object can share a reference

If a parent stores a mutable `ArrayList` in `InheritableThreadLocal`, the child can receive **the exact same object reference**. That does not automatically ensure thread safety. To pass data, prefer immutable snapshots, copies, or appropriate synchronization.

## 10. Virtual Threads and ScopedValue on Modern JDKs

### 10.1. Virtual threads (JDK 21+) still have ThreadLocal, yet do not confuse VM layers

Under Java SE 25, a **virtual thread** is a Java `Thread` scheduled by the JVM onto a pool of **carrier platform threads**. When code running inside a virtual thread calls `Thread.currentThread()`, the result is the **virtual thread** object, not an API to grab the carrier and arbitrarily mutate carrier state.

`ThreadLocal` remains **supported** on virtual threads, yet:
- The count of virtual threads can be huge; allocating a large value **per** virtual thread can consume substantial memory.
- Do not use `ThreadLocal` as a trick to "pin a request to a specific OS thread."
- Virtual threads can mount/unmount onto different carriers; do not treat **HotSpot internal JavaThread** handshakes as a promise that apps can directly control every virtual thread via a callback.
- Do not infer that a virtual thread's `ThreadLocal` attaches to the carrier and leaks into another virtual thread.

**Speak at the right layer:** JEP 312 describes coordination infrastructure with **HotSpot JavaThreads**; whereas `java.lang.Thread` today encompasses both platform threads and virtual threads. The two models do not necessarily map 1-to-1, and the public Java SE API does not expose this handshake operation to applications.

### 10.2. ScopedValue is the modern option for read-only context (JDK 25+)

**JEP 506** finalized `ScopedValue` in **JDK 25**, targeting passing **contextual data that cannot be arbitrarily reassigned** down call chains within a dynamic scope—often cleaner than `ThreadLocal` when context is read-only.

Example **compiling/running only on JDK 25+**, not part of the Java 17 lab:

```java
public class ScopedRequestExample {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    static void businessHelper() {
        System.out.println(REQUEST.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST, "request-42")
                .run(ScopedRequestExample::businessHelper);
        // After run(), the binding is no longer active outside this scope.
    }
}
```

Output when run on JDK 25+:

```text
request-42
```

- `ScopedValue.where(...).run(...)` creates a **binding scoped to execution lifetime**.
- Deep code in the same call chain can call `REQUEST.get()` while the binding is active.
- When the scope exits normally or via exception, the binding is removed by contract; no manual `remove()` like `ThreadLocal` is needed.
- The API supports **nested rebinding** per scope, restoring the outer binding once the inner scope ends.
- To propagate bindings to child threads, follow the **structured task model** supported by the API; **do not** expect auto-propagation across arbitrary executors.
- Bound objects must still be treated safely if mutable; "callee cannot rebind" **does not** automatically make an object immutable.

**Do not use `ScopedValue` merely because its name contains "scope" to explain JEP 312:** it remains an **application context-passing API**, not a tool to trigger VM handshakes.

### 10.3. Choosing ThreadLocal, ScopedValue, or method parameters?

| Need | Option to consider | Notes |
| --- | --- | --- |
| Read-only request ID down a call chain on JDK 25+ | `ScopedValue` or explicit parameters | Clear lifetime, low risk of forgotten cleanup |
| Long-lived per-worker mutable data under control | `ThreadLocal` | Requires explicit lifecycle and cleanup design |
| Passing data to another service in the same JVM | Method parameters/context objects | Clear origin and ownership |
| Passing context to another executor's task | Captured parameters or framework propagation | `ThreadLocal` generally does not follow automatically |
| Synchronizing shared objects across threads | Locks, atomics, concurrent collections | Not `ThreadLocal` or handshakes |
| Controlling VM at safepoint-safe state | **Decided by HotSpot** | No public Java application API for JEP 312 |

`ThreadLocal` **has not been removed from Java SE or disabled** by `ScopedValue`. The choice depends on data characteristics and the minimum JDK version your product truly supports.

## 11. Diagnostics: When to Observe Handshakes, When to Debug ThreadLocal?

### 11.1. VM latency / safepoint issues

If an application experiences long pauses suspected to stem from VM coordination:
- Record exact **JDK distribution/build**, GC, flags, OS, CPU quota, and workload.
- Inspect HotSpot unified logging with tags supported on the running build.
- To view actually usable tags, run:

```bash
java -Xlog:help
```

- A common log option for **global safepoints** on HotSpot:

```bash
java -Xlog:safepoint=info -jar application.jar
```

This is a **template requiring a suitable `application.jar` file**. `safepoint` logs help observe safepoint activity, yet **do not** mean every thread-local handshake is reported as a global safepoint event. Never check "no safepoint logs" and conclude "the JVM did nothing or no handshakes occurred."

Depending on the version, dedicated handshake tags/diagnostics may exist. Check `-Xlog:help` and JDK docs for the running runtime; **do not invent tag/flag names** to force apps to trigger handshakes. JEP docs/HotSpot source or JFR diagnostics can help VM specialists, though internal events/details are not public Java SE contracts.

### 11.2. Request ID or tenant "jumping" between tasks

If the symptoms are:
- Request A shows Request B's ID in logs;
- A reused worker reads an object from a previous task;
- Memory retains a huge context even after requests finish;

inspect **application code and frameworks**:
1. Was `ThreadLocal.set(...)` called?
2. Is `remove()` inside `finally` at a wide enough boundary?
3. Did a nested scope lose a parent context?
4. Did an async/`ExecutorService` boundary hop to another thread?
5. Was `InheritableThreadLocal` misused with a pool?
6. Was a shared mutable value stored in multiple thread-local slots?
7. Are there explicit tests covering pool reuse?

This is an application **lifecycle/context propagation** bug. Never look to "HotSpot handshake tuning" to fix a missing `remove()`.

### 11.3. Which tool checks what?

| Tool/method | Suitable for | Does not prove by itself |
| --- | --- | --- |
| `-Xlog:safepoint=info` | Global safepoint activity per HotSpot logs | All thread-local handshakes and `ThreadLocal` values |
| `java -Xlog:help` | Valid unified log tags on this JVM | Good or bad performance results |
| JFR recordings | VM/JVM events and certain runtime activities per version/config | Contents of all application `ThreadLocal`s |
| `jcmd <pid> Thread.print` | Thread dumps and stack traces per HotSpot support | All current `ThreadLocal` values |
| Unit tests with executor reuse | Cross-task context leak bugs, proper cleanup | How many handshakes the JVM ran |
| Structured logs + request IDs | Business context correctness | Internal safepoint protocols |
| Heap analysis if permitted | Sources of object memory retention | VM pause causes from a single snapshot |

Never dump full secrets/tokens from `ThreadLocal` into logs solely for debugging. Test using synthetic request IDs and redacted sensitive data.

## 12. Why Doesn't JEP 312 Change the Java Memory Model or ThreadLocal API?

JEP 312 addresses **JVM internals** when needing to perform operations at a sufficiently safe thread state. It **does not** alter Java's synchronization contracts:

- `volatile` remains necessary for shared flags read/written by multiple threads under JMM.
- `synchronized`, `Lock`, and atomic classes remain the tools for mutual exclusion/visibility.
- `ThreadLocal` still provides per-thread slots, not shared-memory communication.
- `Future.get()`, `Thread.join()`, and executor/task boundaries have their own synchronization contracts; do not infer they use a user-controllable VM handshake.
- `Thread.sleep()`, `Thread.yield()`, or `Object.wait()` are **not** APIs to "request a JEP 312 handshake."
- `Thread.onSpinWait()` is only a spin-wait hint, neither pausing for handshakes nor replacing Java synchronization.
- Virtual threads are scheduled by the runtime, yet do not turn `ThreadLocal` into a copy of HotSpot handshake state.

### 12.1. Example using concurrent collections

To let multiple threads update a request-count map safely:

```java
java.util.concurrent.ConcurrentHashMap<String,
        java.util.concurrent.atomic.LongAdder> counts =
        new java.util.concurrent.ConcurrentHashMap<>();

counts.computeIfAbsent("endpoint-A",
        key -> new java.util.concurrent.atomic.LongAdder())
        .increment();
```

This is an example **using public APIs** for shared counters. It needs no access to internal handshakes and does not use `ThreadLocal` to "share-store" the count map.

### 12.2. Per-thread does not mean "race-free" with a shared object

If A and B both call `ThreadLocal.set(sharedObject)`, A/B have **separate entries** pointing to the same object reference. If that mutable object lacks synchronization, writes can race.

How to verify:
- Use `ThreadLocal.withInitial(ArrayList::new)` so each thread gets its own object.
- Or use an immutable record/config snapshot and avoid mutation.
- If a mutable object truly must be shared, design synchronization per JMM.

**Internal handshakes do not protect a shared `ArrayList`.**

## 13. Common Mistakes — Quick Reference

| False statement | Why it is wrong | Correct phrasing/design |
| --- | --- | --- |
| "Java 10 added `ThreadLocal`" | `ThreadLocal` existed since Java 1.2 | Java 10 added **VM Thread-Local Handshakes (JEP 312)** |
| "Calling `ThreadLocal.get()` performs a handshake" | It only reads the current thread's slot | No corresponding public handshake call exists |
| "Handshakes clear request IDs when tasks finish" | VM knows nothing of request lifecycles | `remove`/scoped context is managed by the app |
| "`static final ThreadLocal` is one global value" | Static field holds the key; slots are per thread | Each thread reads/writes its own value |
| "Worker B will see A.set(...)" | Per-thread state is not auto-shared | Pass context explicitly via tasks if needed |
| "Handshakes replace `synchronized`/`volatile`" | Not an application synchronization API | Use appropriate JMM primitives |
| "`remove()` makes `get()` return null forever" | `withInitial` can reinitialize | Understand `initialValue` contract |
| "Submitting `CompletableFuture` auto-propagates ThreadLocal" | Executors may use different threads | Explicit/framework context propagation |
| "`InheritableThreadLocal` always passes per-request" | Inherited only at child thread creation; pool reuse differs | Avoid using it as default propagation |
| "ThreadLocal makes any object inside it thread-safe" | Slots can hold the same mutable reference | Never share mutable objects without synchronization |
| "Global safepoints no longer exist since JDK 10" | VM still uses them when operations require | Handshakes only narrow certain cases |
| "Handshakes pause no threads at all" | Targets need safe state, may block briefly | No zero-pause promise |
| "`-Xlog:safepoint` measures all handshakes" | That logs safepoints per tag/version | Check supported diagnostics and event scope |
| "Virtual threads always have one fixed carrier" | Can mount/unmount and switch carriers | Never rely on carrier thread identity |
| "`ScopedValue` is JEP 312's API" | `ScopedValue` is a JDK 25 Java API (JEP 506) | Distinguish scope and history |
| "`ScopedValue` replaces all ThreadLocal use cases" | Scoped values target scoped/read-only context | `ThreadLocal` still fits certain per-thread mutable state |
| "Reading a thread dump reveals all ThreadLocal values" | Thread dumps mainly describe stacks/states | Use safe application instrumentation |
| "Task pools cannot leak because tasks ended" | Worker threads keep living | Clean up at task boundaries with `finally` |

## 14. Practice Exercises with Answers

### Exercise 1 — Identifying the Java 10 feature

**Prompt:** Did JEP 312 introduce `java.lang.ThreadLocal` in JDK 10?

**Answer:** No. `ThreadLocal` has existed since Java 1.2. JEP 312 added **HotSpot thread-local handshakes** to coordinate VM operations without always needing a global safepoint.

### Exercise 2 — What does "local" refer to?

**Prompt:** In "thread-local handshake" and "ThreadLocal value," does "thread-local" refer to the same data-storage mechanism?

**Answer:** No. Handshake is the VM coordination scope with a thread; `ThreadLocal` is an application per-thread value map.

### Exercise 3 — Reading values on two workers

**Prompt:** A calls `CONTEXT.set("A")`, B never called `set`, sharing a key created with `withInitial(() -> "UNSET")`. What does `B.get()` return?

**Answer:** Returns `UNSET` if B has no slot yet and the supplier is valid. Does not return `A`, as A/B have separate slots.

### Exercise 4 — Meaning of `static final`

**Prompt:** Why doesn't `static final ThreadLocal<String> CONTEXT` cause every thread to read the same `String`?

**Answer:** `static final` holds a single key reference in the class, while values are bound per **current thread**. It is not a global static `String` variable.

### Exercise 5 — Reinitialization after remove

**Prompt:** With `ThreadLocal.withInitial(() -> "EMPTY")`, what is the result after `set("X");remove();get();`?

**Answer:** `EMPTY`, because `remove` deletes the current thread's entry; the subsequent `get` reinitializes via the supplier.

### Exercise 6 — Task pool contamination

**Prompt:** Task 1 sets a request ID without calling `remove`; Task 2 runs on **that exact same worker thread** and calls `get`. Can it see the old ID?

**Answer:** Yes. That is cross-task state leakage due to thread reuse, not a handshake. Use `try/finally remove` at the task boundary or a context mechanism with explicit lifecycle.

### Exercise 7 — Two threads and a shared mutable object

**Prompt:** A/B both hold the same `ArrayList` via their separate `ThreadLocal` slots. Is it thread-safe?

**Answer:** Not automatically. The slots hold the same reference; avoid sharing mutable objects or use appropriate synchronization/concurrent structures.

### Exercise 8 — Can VM handshakes replace locks?

**Prompt:** A shared `int counter` is incremented by two threads via `counter++`. Does JEP 312 guarantee no race?

**Answer:** No. Use an atomic counter or lock under the Java Memory Model. Internal VM handshakes do not turn read-modify-write into an atomic operation.

### Exercise 9 — Are global safepoints still needed?

**Prompt:** Since JDK 10, can all VM activities use a handshake instead of a global safepoint?

**Answer:** No. Some tasks still require VM-wide coordination or other mechanisms. Handshakes only help narrow scope when suitable.

### Exercise 10 — Who executes the handshake callback?

**Prompt:** Must a VM handshake callback always be a Java `Runnable` called by the target thread?

**Answer:** No. It is a VM-internal operation; per JEP/HotSpot, it can be executed by the target JavaThread or a VM thread when the target is in a safe state under implementation rules. There is no public Java `Runnable` handshake API for applications.

### Exercise 11 — Async propagation

**Prompt:** Does a caller's `ThreadLocal` automatically appear inside a `CompletableFuture.supplyAsync` task?

**Answer:** There is no such guarantee. The task typically runs on another worker thread. Pass data explicitly or use framework-supported propagation.

### Exercise 12 — Child threads and inheritance

**Prompt:** Does a new child thread always inherit its parent's normal `ThreadLocal`?

**Answer:** No. `ThreadLocal` is not auto-inherited. `InheritableThreadLocal` has a dedicated mechanism at child **creation** time, yet is not the default way to pass context across thread pools.

### Exercise 13 — Virtual threads

**Prompt:** JDK 21+ virtual threads run on carrier platform threads, so does `ThreadLocal.get()` inside a virtual thread definitely read the carrier's slot?

**Answer:** No. Public `Thread.currentThread()` inside code running on a virtual thread refers to the virtual thread itself, and `ThreadLocal` is supported per Java thread semantics. Never rely on carrier identity to pass request context.

### Exercise 14 — ScopedValue vs. ThreadLocal

**Prompt:** In JDK 25, you need to pass a read-only request ID deep down a call chain. Why consider `ScopedValue`?

**Answer:** Bindings follow dynamic scope lifetimes, cannot be arbitrarily reassigned by callees, and are removed when the scope exits. It reduces risks of forgetting `remove`; rules must still be followed when passing across child tasks/threads.

### Exercise 15 — Choosing diagnostic tools

**Prompt:** `-Xlog:safepoint=info` shows no lines mentioning a request ID. Does that prove `ThreadLocal` is clean?

**Answer:** No. Safepoint logging does not directly inspect all per-thread application values. Inspect task lifecycles, `set/remove`, framework propagation, and write thread-pool reuse tests.

### Exercise 16 — Lab output

**Prompt:** The lab outputs `pool contamination before cleanup: LEAKED-A`. Does that line prove the VM used Thread-Local Handshakes to transfer state from Task 1 to Task 2?

**Answer:** No. This line appeared because **both tasks ran on the same reused worker thread**, and the first task intentionally omitted `remove`. That is `ThreadLocal` semantics combined with a thread pool.

## 15. Review Checklist

- [ ] Correctly state JEP **312** and **JDK 10** for VM Thread-Local Handshakes.
- [ ] Correctly state `ThreadLocal` dates back to **Java 1.2**, without misattributing its history to JDK 10.
- [ ] Distinguish VM-internal `JavaThread` from Java application-visible `Thread` and virtual threads.
- [ ] Avoid presenting "`Thread.handshake()`" as a public API.
- [ ] Explain global safepoints and handshakes by scope, without promising zero-pause or total elimination of safepoints.
- [ ] Avoid attributing request-context management or cleanup to JEP 312.
- [ ] When application context is needed, know `ThreadLocal.withInitial/get/set/remove`.
- [ ] Understand `static final` holds the key while each thread has its own value.
- [ ] Use `try/finally` to clean up values per task lifecycle where appropriate.
- [ ] Consider nested scope save/restore or `ScopedValue` to avoid erasing parent context by mistake.
- [ ] Test worker thread **reuse**, async boundaries, and thread inheritance separately.
- [ ] Do not use `InheritableThreadLocal` assuming per-request propagation across executor pools.
- [ ] Do not retain tokens/large objects in `ThreadLocal` long-term without policy.
- [ ] Do not confuse per-thread slots with deep copies or safety of shared mutable values.
- [ ] Do not replace locks/atomics/`volatile` with a `ThreadLocal` when data must be shared.
- [ ] With virtual threads, do not rely on carrier identity or 1:1 OS-thread mapping.
- [ ] On JDK 25+, `ScopedValue` can be used for read-only data flow, recognizing it is JEP **506**, **not JEP 312**.
- [ ] When debugging the VM, run `-Xlog:help` on the JDK build and use appropriate diagnostics.
- [ ] When debugging request leakage, inspect app code, `finally/remove`, and task boundaries.
- [ ] Run `ThreadLocalVsHandshakeLab.java` on JDK 17+ and verify **exact 16 lines of stdout**.
- [ ] Never claim a Java application demo can directly invoke a VM handshake.

## 16. Conclusion

**Thread-local handshakes and `ThreadLocal` are not two names for the same feature.** Java 10's JEP 312 enables the **HotSpot VM to coordinate work on threads in a safe state**, reducing the need for global safepoints in eligible cases. It is an **internal VM mechanism**; there is no public call for applications to set request IDs, trigger handshakes, or auto-clear thread-local values.

**`ThreadLocal<T>` is an application API still used in modern Java**, providing each thread with its own value. It is useful for certain per-thread state yet has lifecycle pitfalls when thread pools reuse workers; it demands `finally` cleanup, intentional propagation, and designs avoiding shared mutable state. For read-only contextual data with clear lifetimes, **`ScopedValue` on JDK 25+** is worth considering—yet it too is an **application API**, not a VM handshake.

## 17. Official Documentation and Verification Sources

- [OpenJDK JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312): motivation, scope, and internal callback mechanism on HotSpot JavaThreads since JDK 10.
- [OpenJDK, HotSpot handshake.hpp — VM source example](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp): illustrates thread-coordination infrastructure in modern HotSpot C++ source, not a public Java API.
- [Oracle Java SE 25 API — java.lang.ThreadLocal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): `get`, `set`, `remove`, `withInitial`, and per-thread value lifetime.
- [Oracle Java SE 25 API — InheritableThreadLocal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InheritableThreadLocal.html): value inheritance at thread creation time and `childValue`.
- [Oracle Java SE 25 API — java.lang.Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform threads, virtual threads, semantics of `Thread.currentThread()`, and inheriting thread locals.
- [Oracle Java SE 25 Core Libraries Guide — Thread-Local Variables](https://docs.oracle.com/en/java/javase/25/core/thread-local-variables.html): purpose, mutability risks, unbounded lifetime, and inheritance.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): final API in JDK 25 for dynamically scoped context, aimed at replacing certain `ThreadLocal` use cases.
- [Oracle Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `where(...).run(...)`, `newInstance`, lifecycle, and structured child-task inheritance.
- [Oracle Java SE 25 — The java Command / Unified JVM Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): `-Xlog:help`, `-Xlog:safepoint=info`, and runtime log tag rules.
- [Oracle Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): execution, task completion, shutdown, and memory-consistency effects.
