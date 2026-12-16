# Concurrency Bugs and Limitations of Lock and Memory Models

## Learning Objectives

After this lesson, you can:

- Distinguish **data race**, **race condition**, **lost update**, **check-then-act**, **deadlock**, **unsafe publication** (*unsafe publication*), and **memory visibility** (*visibility*) defects in Java.
- Explain the **happens-before** relation of the Java Memory Model (JMM) and why `volatile` cannot replace atomic updates or locking for a multi-step invariant.
- Draw lock-object graphs, determine when two `synchronized` blocks truly use the **same monitor**, and recognize a lock-acquisition cycle that can lead to deadlock.
- Understand two common analysis approaches: **lockset analysis** and **happens-before analysis**, along with their requirements for modeling threads, objects, aliasing, and method effects.
- Analyze **false positives** when models are overly conservative and **false negatives** when execution paths are missing, aliases are lost, or lock/memory assumptions are wrong.
- Write Java examples and schedule-controlled tests to reproduce bugs when appropriate, while stating the boundary between **static warnings** and **runtime proof**.
- Interpret tool outputs in the IDE, build, and CI with explicit assumptions regarding Java, libraries, bytecode, threads, and analysis scope.

This lesson belongs to the **Rules and Bug Patterns** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module examines static analysis of Java source code and bytecode: from CFGs, data flow, and abstract interpretation to bug detection, security risks, false-positive recognition, and integrating tools into the IDE, build, and CI. In this lesson, a **single-threaded** control path is not enough: bugs may manifest only when **two or more threads interleave operations on the same state**.

> **Key point:** Simply having `synchronized` present does not make every access safe; nor does having two threads access the same object guarantee a race. One must determine **memory locations**, **actual lock objects**, **happens-before orderings**, **feasible paths**, and **the property being checked**.

## 1. Concurrency Bug Classes Often Lumped Together

| Issue type | Defining characteristic | Typical consequence |
|---|---|---|
| **Data race** | Two actions access the same variable, at least one is a write, and they are **not ordered by happens-before** | Outcomes are not guaranteed to match sequential intuition; may read stale values or observe unintended interleavings |
| **Race condition** | Correctness depends on the relative order or timing of events | Check-then-act failures, policy bypasses, inconsistent business state |
| **Lost update** | Two threads read an old value and both write results computed from it | Counter incremented twice yet ends up increased by only one |
| **Visibility/publication** | Reading thread lacks guarantees of seeing state published by another thread | Stale state or improperly published object state |
| **Deadlock** | Threads wait on each other's locks/resources, forming a wait cycle unable to progress | Program or task group hangs |
| **Check-then-act / TOCTOU** | Checking a condition and acting on it non-atomically | Condition ceases to hold before use |
| **Inconsistent locking** | Paths accessing the same state use different locks | Locks fail to provide required mutual exclusion |

**Data race** is a term with a technical definition tied to the JMM. **Race condition** is broader: threads can use individual operations that are completely atomic yet still fail logically when composing them into a multi-step workflow.

For example, `ConcurrentHashMap` provides thread-safe operations, yet calling `containsKey` followed by `put` **does not become a single atomic operation** merely because each individual call is thread-safe.

### Two-Axis Classification Diagram

```text
         MEMORY SYNCHRONIZATION ERROR?
                      |
              data race / visibility
                      |
                      v
         BUSINESS INVARIANT ERROR?
                      |
          check-then-act / lost update
                      |
                      v
             CAN EXECUTION PROGRESS?
                      |
          deadlock / liveness failure
```

These categories can overlap yet are **not equivalent**. A good tool should name the **specific rule** rather than attaching a generic "concurrency issue" label.

## 2. Shared Heap and Data Races: Counter Increment Example

Consider:

```java
final class PlainCounter {
    int count;

    void increment() {
        count++; // Not an atomic increment.
    }

    int get() {
        return count;
    }
}
```

When two threads concurrently invoke `increment()` on the **same `PlainCounter` object**, `count++` is conceptually a read–compute–write sequence:

```text
Initial value count = 0

          Thread A                     Thread B
      reads count -> 0
                                      reads count -> 0
      computes 0 + 1 -> 1
                                      computes 0 + 1 -> 1
      writes count = 1
                                      writes count = 1

Final result: 1 instead of 2.
```

This is a **possible interleaving** leading to a *lost update*. There is no guarantee the bug will occur on **every run**. The compiler, JVM, CPU, and scheduler can alter how actions execute; do not claim `count++` compiles to a fixed three-instruction machine sequence.

A static analyzer needs to know at least:

1. Can the two call paths **execute concurrently**?
2. Can `this` in the two calls refer to the **same `PlainCounter`**?
3. Do the reads and writes of `count` have a **happens-before** edge or suitable synchronization?
4. Is the checked property **absence of data races** or **each `increment` call increases the counter by exactly one**?

If threads operate on **two separate `PlainCounter` objects**, there is no conflict on the same object's field from this example alone. If an object is used only within a single thread, multithreaded analysis should not fabricate a race.

## 3. Two Ways to Fix the Counter: Monitors and Atomic Operations

### Sharing One Monitor with `synchronized`

```java
final class SynchronizedCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int get() {
        return count;
    }
}
```

Both `synchronized` instance methods use **the monitor of `this`**. When multiple threads call them on the same object, accesses to `count` inside these methods are mutually locked; releasing and acquiring **the same monitor** establishes JMM synchronization edges.

Key requirement: **every access path to the protected state must follow a consistent locking discipline**. If an unsynchronized `unsafeSet(int x) { count=x; }` method exists, the guarantee protecting all accesses to `count` no longer holds.

### Using `AtomicInteger`

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int get() {
        return count.get();
    }
}
```

`incrementAndGet()` provides an atomic increment operation for **this atomic variable**. No separate monitor is needed to ensure atomicity of the single increment.

**Limitation:** if an invariant spans **multiple fields**, such as `available + reserved == total`, converting each field individually to atomic **does not automatically** make a multi-field update transaction atomic. That requires synchronization covering the entire invariant or an appropriate concurrent data structure.

| Implementation | What does it protect? | What does it leave unsolved? |
|---|---|---|
| `count++` on plain `int` | No atomic guarantee for multithreaded increments | Lost updates, data races |
| `volatile int count` then `count++` | Visibility/ordering rules for individual volatile accesses | The increment **remains non-atomic** |
| `synchronized increment/get` on same monitor | Mutual exclusion and memory ordering for paths using that monitor | Unsynchronized access paths; other complex logic |
| `AtomicInteger.incrementAndGet` | Atomically increments a single variable | Multi-object / multi-field invariants |

## 4. The Java Memory Model and Happens-Before Relations

The Java Memory Model defines which behaviors are legal when multiple threads read/write memory and perform synchronization actions. A useful reasoning tool is the relation:

\[
a\xrightarrow{hb}b
\]

meaning action `a` **happens-before** action `b`. This is a specification-level ordering relation, **not identical to wall-clock time**. When `a\xrightarrow{hb}b` holds, the program obtains the corresponding ordering and visibility guarantees specified by the JMM.

Key sources of happens-before:

| Mechanism | Basic relation |
|---|---|
| **Program order** | Actions within the same thread are ordered according to program order under JMM rules |
| **Monitor** | An **unlock** on monitor `m` happens-before every **subsequent lock** on **the same monitor `m`** |
| **Volatile** | A write to a volatile field happens-before every **subsequent read** of the same field in synchronization order |
| **Thread start** | A call to `thread.start()` happens-before any action in the started thread |
| **Thread join** | Actions in a thread happen-before actions in another thread after detecting termination, e.g., a successful `join()` |
| **Transitivity** | If `a hb b` and `b hb c`, then `a hb c` |

In static analysis, the question is not simply "do `synchronized` or `volatile` appear?" but **which synchronization actions establish an ordering between the exact two accesses under examination**.

### A Race-Free Example via `join`

```java
final class JoinExample {
    static int compute() throws InterruptedException {
        final int[] holder = new int[1];

        Thread worker = new Thread(() -> holder[0] = 42);
        worker.start();
        worker.join();

        return holder[0]; // 42 after join succeeds.
    }
}
```

In this example, the worker thread writes `holder[0]`; the caller's read occurs only **after `join()` succeeds**. The `join` relation creates a happens-before edge from the worker's action to the read after `join`. A tool lacking a model for `Thread.join` may mistakenly report an unsynchronized access.

Do not assume `Thread.sleep(...)` creates a similar synchronization edge. Waiting for a duration **is not JMM evidence** that a write from another thread has occurred and will be observed properly.

## 5. `volatile`: Visibility Does Not Equal Atomicity of Compound Expressions

`volatile` imposes important visibility and ordering constraints. However:

```java
final class VolatileCounter {
    volatile int value;

    void increase() {
        value++; // Still a non-atomic read-modify-write.
    }
}
```

Two threads can still read the same `value` and write back the same result. **Each volatile read/write has synchronization semantics**, yet the multiple actions making up `value++` are not fused into an atomic unit.

### Where `volatile` Is Typically Suitable

```java
final class StopFlag {
    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doOneSmallUnitOfWork();
        }
    }

    private void doOneSmallUnitOfWork() {
        // Work that can be cancelled via flag between iterations.
    }
}
```

In this simple pattern, one thread writes `stopped=true`; another thread re-reads the volatile field across loop iterations and can observe the stop state with synchronization guarantees. However, if work **blocks indefinitely** inside `doOneSmallUnitOfWork` or never returns to the loop check, `volatile` does not wake it up on its own; proper task cancellation design is needed.

### Where `volatile` Is Not Enough: Check Then Re-Read

```java
final class Label {
    volatile String text = "ready";

    int length() {
        if (text != null) {
            return text.length(); // Two separate reads of text.
        }
        return 0;
    }

    void clear() {
        text = null;
    }
}
```

A possible interleaving:

```text
Thread A                    Thread B
if (text != null) -> true
                            text = null
return text.length()
       ^
       second read sees null -> NullPointerException
```

For this `String` field example, one fix is:

```java
int length() {
    String snapshot = text;
    return snapshot == null ? 0 : snapshot.length();
}
```

`snapshot` holds **a local reference**, so another thread reassigning `text` does not turn the local reference `null`. Because `String` is immutable, calling `length()` on the captured string works cleanly.

**Do not generalize** this to mutable objects: another thread can still mutate **the object's contents** even though the local reference is not reassigned. When multi-step invariants are required, locking or thread-safe data structures may still be necessary.

## 6. Which Lock Actually Protects the Data? The Monitor Identity Problem

Every Java object has a monitor used by `synchronized`. Two blocks are mutually exclusive only when they acquire **the exact same monitor**.

### Wrong Locking: Writing and Reading Under Two Independent Monitors

```java
final class WrongLocks {
    private final Object writeLock = new Object();
    private final Object readLock = new Object();
    private int value;

    void set(int next) {
        synchronized (writeLock) {
            value = next;
        }
    }

    int get() {
        synchronized (readLock) {
            return value;
        }
    }
}
```

`writeLock` and `readLock` are **two distinct objects**. One thread can enter `set` while another enters `get`; the two synchronized blocks **do not create mutual exclusion between them** and provide no unlock→lock edge on the same monitor for these actions. This is an example of **inconsistent locking discipline**, creating data-race risk on `value`.

### Correct Locking: Both Paths Use the Same Object

```java
final class SharedLock {
    private final Object lock = new Object();
    private int value;

    void set(int next) {
        synchronized (lock) {
            value = next;
        }
    }

    int get() {
        synchronized (lock) {
            return value;
        }
    }
}
```

When calls target the **same `SharedLock` instance**, they use the **same `lock` field**. Analysis must preserve the alias relationship from both `synchronized(lock)` statements to one monitor.

**Conversely**, if an analyzer only reads the variable name `lock` without distinguishing instances, it may think locks of two different `SharedLock` objects are the same monitor and infer non-existent protection. Identical field names **do not prove identical object identities**.

### Checking Monitors via Reference Graphs

```text
Instance X                      Instance Y

X.lock -> [monitor M1]          Y.lock -> [monitor M2]
X.value                         Y.value

M1 != M2 for two distinct instances.

Within one instance X:
set(...) -> M1
get()    -> M1   => same monitor protects X.value.
```

The crux is **object/alias analysis**; CFG inspection or searching for the `synchronized` keyword alone cannot solve this problem.

## 7. `ReentrantLock`: Right Lock and Right Release Paths

Beyond intrinsic monitors, Java provides `java.util.concurrent.locks.ReentrantLock`:

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

`try/finally` guarantees lock release on exit paths once acquired successfully, even when the body throws an exception. Do not write:

```java
lock.lock();
updateState();  // May throw an exception.
lock.unlock();   // May not execute.
```

because a failure inside `updateState()` can leave the lock held, stalling other threads. `unlock()` must also be called **by the thread holding the lock**; it cannot be treated as an arbitrary unlocking call.

### Static Analysis Must Understand Lock APIs

If a tool recognizes only `monitorenter`/`monitorexit` for `synchronized` yet **fails to model `ReentrantLock.lock/unlock`**, it may report false races when data is properly protected, or miss unreleased locks on exceptional paths.

Details such as `tryLock`, timeouts, interruption, and reentrancy make locksets depend on path conditions, return values, and the holding thread.

## 8. Deadlock from Reversed Lock Acquisition Order

Concurrency bugs are not limited to data reads and writes. Two threads can **each hold one lock and wait for the other's lock**.

Suppose two account objects each have their own monitor:

```java
final class Account {
    final Object lock = new Object();
    int balance;

    Account(int balance) {
        this.balance = balance;
    }
}

final class Transfer {
    static void move(Account from, Account to, int amount) {
        synchronized (from.lock) {
            synchronized (to.lock) {
                from.balance -= amount;
                to.balance += amount;
            }
        }
    }
}
```

If two threads call:

```java
// Thread 1:
Transfer.move(accountA, accountB, 10);

// Thread 2:
Transfer.move(accountB, accountA, 5);
```

an interleaving may occur:

```text
Thread 1                      Thread 2
acquires A.lock
                              acquires B.lock
waits for B.lock
                              waits for A.lock

Thread 1 holds A, waits for B.
Thread 2 holds B, waits for A.
=> wait cycle; neither thread can proceed.
```

This is a **potential deadlock** if `accountA` and `accountB` are two distinct objects and both threads reach that state simultaneously. If both arguments point to the **same account**, Java intrinsic monitors are reentrant: a thread can re-acquire a monitor it already holds, so that case **does not create an A↔B deadlock**. Hence alias analysis is essential even for deadlock rules.

### Lock-Order Graph

From nested lock acquisitions, an analyzer can construct a graph:

```text
For move(A,B): A.lock --> B.lock
For move(B,A): B.lock --> A.lock

             +----------+
             v          |
           A.lock ---> B.lock

A cycle indicates deadlock risk.
```

**A cycle in the lock-order graph is a candidate**, not yet proof of a runtime deadlock: there must be feasible call paths, genuinely distinct locks, threads able to hold/wait on them concurrently, and no cycle-breaking mechanism.

### Prevention: Consistent Lock Ordering

One approach uses a **unique, stable ID** for each account:

```java
final class OrderedAccount {
    final long uniqueId; // Convention: no duplicate IDs across accounts.
    final Object lock = new Object();
    int balance;

    OrderedAccount(long uniqueId, int balance) {
        this.uniqueId = uniqueId;
        this.balance = balance;
    }
}

final class OrderedTransfer {
    static void move(
            OrderedAccount from,
            OrderedAccount to,
            int amount) {
        if (from == to) {
            return;
        }
        if (from.uniqueId == to.uniqueId) {
            throw new IllegalArgumentException("IDs must be unique");
        }

        OrderedAccount first = from.uniqueId < to.uniqueId ? from : to;
        OrderedAccount second = from.uniqueId < to.uniqueId ? to : from;

        synchronized (first.lock) {
            synchronized (second.lock) {
                from.balance -= amount;
                to.balance += amount;
            }
        }
    }
}
```

Both transfer directions acquire the **smaller-ID lock first and larger-ID lock second**, eliminating the reversed-order cycle between those two locks under the unique-ID convention. The example focuses only on **lock ordering** and does not cover full account policies such as non-negative balance, amount validation, overflow, or database transactions.

If using `System.identityHashCode` to order locks, one must handle **hash collisions**; hash codes are not guaranteed unique. Never present hash-based lock ordering while ignoring collision handling.

## 9. Race Conditions Despite Using Concurrent Collections

`ConcurrentHashMap` has thread-safe individual operations, yet developers can still write non-atomic multi-step workflows:

```java
import java.util.concurrent.ConcurrentHashMap;

final class Registry {
    private final ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();

    void registerWrong(String key, String value) {
        if (!map.containsKey(key)) {
            map.put(key, value);
        }
    }
}
```

Two threads may both observe the **key absent** and then both call `put`, causing one registration to overwrite the earlier one. The individual `containsKey` and `put` calls are thread-safe, yet the **condition and update** do not form a single atomic operation.

If the requirement is "register only when the key is absent," use:

```java
void registerIfAbsent(String key, String value) {
    map.putIfAbsent(key, value);
}
```

`putIfAbsent` combines the existence check and insertion under the API's atomic semantics. This is a **business-level race**, not an invalid data race inside `ConcurrentHashMap`'s own implementation.

### Data Contracts Must Also Be Checked

`ConcurrentHashMap` rejects `null` keys and `null` values. If business logic uses `null` to mean "unregistered," a different representation is required. A static analysis rule must understand **library semantics**, rather than just seeing the word "Concurrent."

With non-concurrent collections such as `HashMap`, unsynchronized concurrent reads and writes also break the thread safety of the data structure itself. Do not apply `ConcurrentHashMap`'s contract to every `Map`.

## 10. Object Publication, `final`, and Reference vs. Content

An object created in one thread and accessed in another must be **published** via an appropriate mechanism. Example:

```java
final class Config {
    final int limit;
    String label;

    Config() {
        limit = 10;
        label = "ready";
    }
}

final class Holder {
    Config config; // Plain field, non-volatile.

    void publish() {
        config = new Config();
    }

    Config read() {
        return config;
    }
}
```

If `publish()` and `read()` are invoked **on the same Holder from different threads** without synchronization, a data race exists on `config`. The reading thread may fail to observe the published reference promptly; guarantees about observing object fields also depend on the JMM.

Java gives **special semantics to `final` fields properly initialized in a constructor**, provided `this` does not escape before the constructor finishes. That does not mean:

- Non-final fields (`label`) receive the same guarantees as `final` under arbitrary unsynchronized publication;
- `final Config config` makes **the entire Config object immutable**;
- An object published through a plain reference automatically has happens-before edges for subsequent post-constructor mutations.

One way to publish the reference with suitable visibility:

```java
final class PublishedHolder {
    private volatile Config config;

    void publish() {
        config = new Config();
    }

    Config read() {
        return config;
    }
}
```

If the reader observes a `config` value published via the volatile write, the corresponding synchronization edge lets it see actions prior to that write. However, **mutating `config.label` afterward without synchronization** still requires separate analysis.

### Do Not Let `this` Escape During Construction

If a constructor registers `this` into a shared registry or starts a thread that reads the object's fields **before the constructor completes**, assumptions about invariants and final-field safety may no longer hold. Rules warning on *this-escape* stem from the risk of observing an **incompletely constructed object**, not from a generic dislike of `new`.

## 11. Two Analysis Approaches: Lockset and Happens-Before

### 11.1. Lockset Analysis

A classic race analysis tracks the **set of held locks** at each access site.

Let `L(a)` be the set of monitors/locks possibly held, or definitely held, at action `a` depending on the analyzer's definition. For a conflicting access pair `a`, `b`:

\[
L(a)\cap L(b)=\varnothing
\]

can be a **symptom** that no common lock protects both actions.

However, to reach a firm conclusion, the tool must accurately determine:

- Whether locksets represent **may-held** or **must-held**.
- Whether two lock names point to the same **runtime lock object**.
- Whether the accesses can execute **concurrently**.
- Whether **other happens-before** edges exist besides locks (join, volatile, synchronization primitives).
- Whether it is checking **data race** or a **lock discipline** (*lock discipline*) rule.

A discipline rule "every access to `balance` must hold `account.lock`" may emit a warning even when the current read path runs single-threaded. In that case it checks an **access contract**, not claiming a runtime data race already exists.

### 11.2. Happens-Before Analysis

A happens-before analysis tracks ordering relations among actions. For two conflicting accesses to the same variable, if neither:

\[
a\xrightarrow{hb}b
\quad\text{nor}\quad
b\xrightarrow{hb}a
\]

holds, that is a key condition for identifying a **data race** under the JMM. One must still determine whether the pair can occur in a valid execution and accesses the exact same memory location.

A static analysis system may:

- Build **CFGs** per thread/call.
- Use **points-to and alias analysis** to determine which fields/arrays belong to the same object.
- Use **call graphs and summaries** for `Thread.start`, `join`, executors, and concurrency APIs.
- Use **abstract interpretation** to model lock, thread, and heap state.
- Use **symbolic execution** or schedule-controlled testing to validate a buggy schedule.

The two approaches are not mutually exclusive. Lockset is often cheaper in certain scopes; happens-before captures synchronization relations not expressed via shared locks, yet full modeling and scaling are difficult.

## 12. False Positives: Models Failing to Recognize Same Lock or `join` Order

In `SharedLock` from Section 6, both `set` and `get` hold **the same monitor**. If an analyzer records:

```text
set(): lock = L_set
get(): lock = L_get
L_set != L_get
```

while **at runtime `L_set` and `L_get` are actually the same `this.lock`**, it can report a **possible data race** falsely. The cause is not broken Java `synchronized`, but **loss of lock-alias precision**.

Another case is `JoinExample` from Section 4: if a tool does not understand `join`, it may treat the read after `join` as conflicting with the worker write. In reality, those actions are ordered by happens-before in that structure.

### Another False Positive from Escape Analysis

```java
static int localOnly() {
    int[] box = new int[1];
    box[0] = 5;
    return box[0];
}
```

The `box` array is not published to any other thread in this example. If an overly broad heap model merges it with arrays potentially shared elsewhere and reports a race on `box[0]`, the warning can be a false positive. Accurate *escape/thread-confinement analysis* filters out objects unreachable by other threads.

**Caution:** "only seeing one thread in the open snippet" does not prove an object never escapes; inspect callers and where references are stored or passed.

## 13. False Negatives: Assuming a Common Lock, Missing Write Paths, or Missing Threads

In `WrongLocks` from Section 6, if a tool checks only that **both accesses occur inside `synchronized`** and deems them safe without **identifying monitor identity**, it will miss the data race on `value`. That is a false negative caused by **unsound lock reasoning**.

Another example:

```java
final class SharedBox {
    int value;
}

final class Helper {
    static void change(SharedBox box) {
        box.value = 99;
    }
}

final class Service {
    static int readAfterExternalChange(SharedBox shared) {
        Helper.change(shared);
        return shared.value;
    }
}
```

In this single-threaded snippet, `readAfterExternalChange` returns `99`. Yet if the same `shared` object is also mutated by **another thread** and the tool fails to model that write path, it may wrongly infer `shared.value` is always 99 or immune to interleaving. Concurrency analysis must examine **all feasible write paths from other threads**, not only the current caller's body.

Common sources of misses:

- Assuming all fields named `lock` are **the same monitor** across distinct instances.
- Missing that `this` or a reference **escaped** to a thread pool or callback.
- Ignoring library calls with **side effects**, native code, reflection, or dynamic proxies.
- Not analyzing `ExecutorService`, `CompletableFuture`, callbacks, or registered tasks.
- Analyzing only normal return paths while ignoring `finally` or exception handlers holding locks.
- Assuming other threads' actions cannot interleave without justification.

**Zero warnings** only means the scanner found nothing under its **rules, scope, and model**; it does not prove the program free of all races.

## 14. A Schedule-Controlled Test to Reproduce Lost Updates

Concurrency tests easily become **flaky** if they rely on `Thread.sleep` to "wait for two threads to collide." Instead, we can **control scheduling** with `CountDownLatch` to demonstrate a read–modify–write flaw.

The following JUnit Jupiter (JUnit 5) example **intentionally reproduces the bug**, rather than demanding the system remain buggy forever:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.CountDownLatch;
import org.junit.jupiter.api.Test;

class LostUpdateTest {
    static final class Counter {
        int value;
    }

    @Test
    void demonstratesLostUpdateWithControlledInterleaving()
            throws InterruptedException {
        Counter counter = new Counter();
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);

        Runnable task = () -> {
            int snapshot = counter.value;
            bothRead.countDown();
            try {
                allowWrites.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
            counter.value = snapshot + 1;
        };

        Thread first = new Thread(task);
        Thread second = new Thread(task);
        first.start();
        second.start();

        bothRead.await();
        allowWrites.countDown();
        first.join();
        second.join();

        // Both read 0 before being allowed to write 1.
        assertEquals(1, counter.value);
    }
}
```

Both reads occur **before** `allowWrites` is released; hence both `snapshot` values equal 0. After successful joins, each thread wrote 1. The test demonstrates a schedule whose final value is 1 instead of 2. The latch mechanism merely **controls ordering** inside the test; it does not make incrementing in production code safe.

**Evaluating results:** once the counter is fixed with `AtomicInteger.incrementAndGet` or proper locking, write a **regression test for the intended behavior** (two increments → 2), rather than keeping only a test asserting the old bug still occurs.

### Why Not Use `Thread.sleep` as Evidence?

`Thread.sleep` does not establish happens-before with another thread's actions. Timing depends on the scheduler and machine load. A test can coincidentally fail to trigger a race even though the bug remains. Latches, barriers, deterministic schedulers, or controlled stress tests are more suitable when proving an error path.

## 15. Deadlock and Race: A Cycle Warning Is Not Yet a Counterexample

In static analysis, deadlock and race checks typically produce **candidate violations**:

| Property | Preliminary evidence | Still must verify |
|---|---|---|
| **Data race** | Two accesses to the same memory location, at least one write, no HB found | Can they occur concurrently in a valid run? Are aliases/monitors accurate? |
| **Deadlock** | Cycle in the lock-order graph | Can threads hold and wait for those locks simultaneously? Are the locks distinct? |
| **Check-then-act** | Two calls not wrapped atomically | Can another thread mutate the condition between check and use? |
| **Unsafe publication** | Reference passed across unsynchronized channel | Does another thread read the same reference under that condition? What are final fields and publication mechanism? |

A conservative tool may warn whenever it **cannot prove safety**. Such warnings warrant investigation, yet **must not be labeled reproduced runtime bugs** without a feasible schedule/input.

### Do Not Confuse Deadlock with Non-Termination for Other Reasons

- Infinite loops can prevent a task from terminating **unrelated to locks**.
- Waiting on network or I/O can hang an application without any lock cycle.
- Misusing `wait()` or `Condition.await()` signaling can cause indefinite waiting unlike two threads holding two monitors in a cycle.

Proper classification helps teams fix the **root cause** rather than sprinkling `synchronized` haphazardly.

## 16. `wait/notify`, Conditions, and Wake-Up Paths

Java provides thread coordination mechanisms via monitors:

```java
final class Mailbox {
    private final Object lock = new Object();
    private String message;

    void put(String next) {
        synchronized (lock) {
            message = next;
            lock.notifyAll();
        }
    }

    String take() throws InterruptedException {
        synchronized (lock) {
            while (message == null) {
                lock.wait();
            }
            String result = message;
            message = null;
            return result;
        }
    }
}
```

This is a **single-slot coordination** example; it does not address multiple producers potentially overwriting `message` before a consumer reads it, so it should not automatically be treated as a production queue.

Key principles:

- `wait`, `notify`, and `notifyAll` require the thread to hold the corresponding monitor; violating this can throw `IllegalMonitorStateException`.
- `wait` **releases the monitor** while waiting and re-acquires it before continuing.
- Check the condition inside a `while` loop rather than a single `if`, because of possible **spurious wakeups** or state modified by another thread.
- `notifyAll` only wakes waiting threads; it does not mean a woken thread **immediately owns the lock** or that the condition still holds.

Static analysis checking these issues must model not just lock/unlock, but also **wait conditions, signals, interruption, and state-mutating flows**.

In application code, prefer `BlockingQueue` or higher-level primitives over hand-rolling every wait/notify protocol when usage contracts align.

## 17. Limitations of Lock and Memory Models in Static Analysis

One cannot take a single-threaded CFG and infer all multithreaded execution schedules automatically. Common limitations:

| Limitation | Why hard | Impact on warnings |
|---|---|---|
| **Interleaving explosion** (*interleaving explosion*) | Many threads and actions create a huge number of schedules | Tools may approximate, bound paths, or check incompletely |
| **Alias/points-to** | Two references may alias or differ depending on path | Over-merging → FP; missing real aliases → FN |
| **Lock identity** | Locks may live in fields, arrays, factories, wrappers | Unknown whether `synchronized` blocks share a monitor |
| **Concurrency libraries** | Executors, tasks, futures, latches, barriers, lock APIs have custom semantics | Missing summaries can drop HB or cause spurious warnings |
| **Heap and escape** | Objects may be retained by callbacks, static fields, caches | Missing accesses from other threads |
| **Dynamic dispatch/reflection/native** | Actual callees only known at runtime | Missing side effects or call flows |
| **JMM and compiler optimizations** | Visibility/order defy "earlier line is immediately visible" intuition | Naive sequential models may miss behaviors |
| **Exceptions/interruption/cancellation** | Locks may go unreleased, tasks may cancel mid-way | Missing error paths or false deadlock warnings |
| **Analysis budget** | High cost across large modules and dependencies | Truncated/incomplete results, timeouts, fallback assumptions |
| **Unclear specification** | Which variables need protection, which updates must be atomic? | Cannot distinguish technical races from business violations |

### Risk of Losing Soundness When Simplifying

A model that only **widens reachable states** while preserving all real paths tends to produce **over-reporting**, yet can prove a safety property within its stated scope.

Conversely, assumptions such as "no other threads exist," "no library call mutates the heap," or "every lock named `lock` is identical" made **without evidence** can drop real behaviors and cause **false negatives**.

Thus, when reading a finding, distinguish:

- **No buggy behavior under a model proven sound**.
- **No warnings found** after a bounded scan.
- **Possible bug** because the model could not prove safety.
- **Runtime counterexample** with concrete schedule, data, and state.

These assurance levels are not equivalent.

## 18. Annotations, IDE, Build, and CI: Using Warnings Within Scope

Some analysis systems use annotations/contracts such as `@GuardedBy("lock")`, `@ThreadSafe`, or `@Immutable` to express usage rules. **Exact names and meanings depend on the library/checker**; the standard Java compiler does not automatically verify all multithreading requirements simply because an annotation is present.

Example contract documented via comments:

```java
final class Ledger {
    private final Object guard = new Object();
    // Guarded by: guard. All reads/writes of amount must hold monitor guard.
    private long amount;

    void add(long delta) {
        synchronized (guard) {
            amount += delta;
        }
    }

    long snapshot() {
        synchronized (guard) {
            return amount;
        }
    }
}
```

Here, a sound analysis must inspect **all accesses** to `amount` and the runtime lock `guard`. Making `guard` `final` keeps the lock reference stable, yet **does not replace locking every access path**.

### Three-Tier Workflow

| Stage | What to check | How to interpret |
|---|---|---|
| **IDE** | Unpaired lock/unlock, clearly unsynchronized updates, API misuse | Fast, may lack full callers and frameworks |
| **Build / PR CI** | Cross-module summaries, locking inside callees, source/bytecode with right dependencies, `@GuardedBy` rules | Broader scope yet may miss task/callback models |
| **Deep analysis / testing** | Thread escape, deadlock cycles, races on critical paths, stress or schedule-controlled tests | Must record reproduction conditions and time/coverage limits |

### Guide for Triaging a Warning

1. **Read the exact rule**: data race, lock-order reversal, guard violation, unsafe publication, or check-then-act?
2. **Identify shared state**: same field of the same object or distinct objects?
3. **Map threads and entry points**: which `Thread`, executor, future, callback, framework, or event handler introduces concurrency?
4. **Record monitor/lock identity**: `this`, which instance's `lock` field, which `ReentrantLock`?
5. **Locate happens-before edges**: start/join, volatile, monitors, latches, atomics, or concurrent collections.
6. **Check whether data escapes** and whether callees can retain or mutate references.
7. **Check exception and cancellation paths**: can `unlock`/`finally` be bypassed?
8. **Construct a feasible schedule or reproducer** for critical findings, avoiding leaps from a single syntactic shape.
9. **Classify the finding** per the stated rule; document rationale if false positive.
10. **Fix the real invariant**: shared monitor, atomic operation, consistent lock order, thread confinement, or an appropriate data structure.

### Short Reproducible Report Template

```text
Rule:             DATA_RACE / LOCK_ORDER / CHECK_THEN_ACT / ...
Location:         class.method, source/bytecode and build version
Memory location:  instance.field, array[index], or static field
Threads:          Thread A, Thread B, and entry points
Alias:            same object? same monitor? what evidence?
Path A:           read/write/lock/unlock actions
Path B:           read/write/lock/unlock actions
Happens-before:   existing or missing relations
Repro schedule:   event order, latches/barriers, inputs
Outcome:          wrong value, exception, deadlock, timeout...
Assumptions:      JDK, framework, analysis mode, thread limits
Conclusion:       confirmed / possible / false positive / incomplete
Regression:       test and expected correct behavior after fix
```

Do not treat **severity** alone or a blocked build as proof that a deadlock or race has occurred in practice.

## 19. Self-Check Exercises

The questions below assume examples run in Java under the stated conditions. Identify the **rule**, **possible error path**, and where appropriate **why a tool might report falsely or miss it**.

### Exercise A — Lost Update

Two threads concurrently invoke `counter.increment()` with body `count++` on a plain `int`. Initially `count=0`. Must the final value equal 2? Give a schedule yielding 1.

### Exercise B — Is `volatile` Enough?

Change the field to `volatile int count` while still using `count++`. Does that eliminate all lost updates? How do you fix an independent counter?

### Exercise C — Two Different Locks

`set()` writes `value` inside `synchronized(writeLock)`, `get()` reads inside `synchronized(readLock)`; the two locks are two distinct newly created objects. Does the same monitor protect `value`?

### Exercise D — Join and Happens-Before

A thread writes `holder[0]=42`; the caller waits for `thread.join()` to succeed before reading `holder[0]`. From those two accesses alone, can a data race be asserted?

### Exercise E — Deadlock with Two Accounts

Thread A acquires `account1.lock` then `account2.lock`. Thread B acquires `account2.lock` then `account1.lock`. State the conditions for a real deadlock, and one prevention approach.

### Exercise F — Lock Aliasing

Two distinct instances both have a field `lock = new Object()`. An analyzer merges both fields into "the same lock" solely because the name `lock` matches. What kind of erroneous conclusion can this cause?

### Exercise G — `ConcurrentHashMap`

Two threads run `if (!map.containsKey(k)) map.put(k, v)`. Is the thread-safe map itself enough to guarantee "insert only if absent" as **one atomic operation**? How to fix it?

### Exercise H — `volatile String`

Thread A evaluates `if (value != null)` then `value.length()`; Thread B may set `value=null` between the two reads. Can an NPE happen? What is a suitable fix when `value` is `String`?

### Exercise I — Lockset and Thread Ordering

Two accesses to the same array share no common lock, yet one thread writes and finishes, and the caller reads only after `join` succeeds. Could a data-race warning based solely on "no common lock" be a false positive?

### Exercise J — `ReentrantLock` and Exceptions

A method runs `lock.lock(); update(); lock.unlock();`, where `update()` can throw a runtime exception. What is the hazard? What is the standard code structure?

### Exercise K — Object Publication

One thread assigns a new object into a plain reference field; another thread reads that field without synchronization. Can one assume every read immediately sees the object and all of its updates?

### Exercise L — Difference Between Rule and Runtime Failure

A static analyzer constructs a lock-order cycle `A→B→A`, yet the two locks are confirmed to always be **the exact same intrinsic monitor**. Is a deadlock from that cycle guaranteed?

### Exercise M — Missing Task Paths

An analyzer recognizes only `new Thread(...).start()` and fails to analyze tasks in `ExecutorService.submit`. Is there a risk of false positives or false negatives when real code shares objects with tasks?

### Answers and Explanations

| Exercise | Answer |
|---|---|
| **A** | **No**. A and B both read 0 then both write 1 → ends at 1 (*lost update*). |
| **B** | **No**. `volatile` does not make multi-step increments atomic. Use `AtomicInteger.incrementAndGet` or a shared monitor for updates. |
| **C** | **No**. `writeLock != readLock`; the two `synchronized` regions do not exclude each other and provide no HB via the same monitor. |
| **D** | **No** in the example's model: the worker's action happens-before the read after successful `join`. Do not report a race merely because two threads exist. |
| **E** | Requires distinct locks, feasible paths, and two threads simultaneously holding one lock and waiting for the other. Use a consistent **global lock order** to prevent it. |
| **F** | Can cause **false negatives** if the tool assumes two access regions are protected by the same lock despite different runtime monitors. |
| **G** | **No**. Two thread-safe calls do not make their combination atomic. Use `putIfAbsent` for the "insert if absent" contract. |
| **H** | **Possible NPE** due to two separate volatile reads. Use `String snapshot=value;` and read only `snapshot` after checking in this example. |
| **I** | **Possibly**: `join` provides HB despite no shared monitor; lockset-only rules easily over-report if they do not model that relation. |
| **J** | An exception can bypass `unlock`, leaving the lock held and blocking other threads. Use `lock.lock(); try { update(); } finally { lock.unlock(); }`. |
| **K** | **No**. Lack of proper publication/synchronization can cause visibility issues and state not fully guaranteed under the JMM. |
| **L** | **No** for that cycle. Intrinsic monitors are reentrant; lock identity and actual schedules must be verified. |
| **M** | **False negatives** if real task reads/writes are missed. May also over-report elsewhere if fallback models are overly broad; depends on how unknown tasks are handled. |

## 20. Summary Checklist

When analyzing a concurrency finding in Java, go through in order:

1. **Which property is threatened?** Data race, lost update, deadlock, visibility, publication, or lock discipline?
2. **How many threads can actually run the relevant code?** Seeing two methods does not mean they execute concurrently.
3. **Which memory location conflicts?** `static` field, field of the same instance, array element, or heap structure?
4. **Is aliasing may or must?** One allocation site may represent multiple objects; do not infer the same monitor from variable names alone.
5. **Where does happens-before come from?** Which monitor, volatile, start/join, latch, atomic, or library primitive?
6. **Is it one atomic action or a multi-step transaction?** `volatile` and thread-safe collections do not automatically protect multi-step invariants.
7. **Is there a lock-acquisition cycle?** Distinct locks, feasible lock order, reentrancy, or timeouts/`tryLock`?
8. **Can out-of-scope calls mutate the heap?** Executors, callbacks, frameworks, JNI, reflection, and library side effects.
9. **Are exception/interruption paths checked?** Is the lock released on every path after successful acquisition?
10. **Is the tool reporting "possible" or providing a counterexample?** Is the schedule reproducible under the actual JVM configuration?
11. **Does the conclusion rely on single-threaded or closed-world assumptions?** State limits explicitly.
12. **Are there regression tests after the fix?** Verify the desired invariant, not just that the warning disappeared.

**Takeaway:** To detect concurrency bugs, an analyzer must connect **CFGs, data flow, heap/aliasing, lock identity, happens-before relations, and multithreaded execution schedules**. A conservative model can emit **false positives** by missing synchronization edges or treating thread-local objects as shared. An unsound model can emit **false negatives** by missing threads, side effects, access paths, or conflating distinct locks. Thus detection quality is measured not by how often `synchronized`, `volatile`, or `AtomicInteger` appear, but by the ability to justify **exact Java behavior and model limits** for the checked rule.
