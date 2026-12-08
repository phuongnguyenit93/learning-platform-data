# Data Races and Correctness of Results

## Learning Objectives

In **Parallel Algorithms**, creating multiple threads, tasks, or workers does not automatically ensure correct outputs. Whenever tasks read and write shared state, execution interleavings can drop updates, expose half-finished state, or break algorithmic invariants. Even when every individual read and write is atomic, a multi-step sequence of operations may still fail to execute atomically as a logical transaction.

**Data Races and Correctness of Results** explains how to identify and eliminate concurrency bugs in Java 17+, spanning dependency models, the Java Memory Model, synchronization primitives, and algorithmic designs that avoid shared mutable state. In particular, distinguish:

- **Data race:** conflicting memory accesses lacking an appropriate synchronization or happens-before relationship.
- **Race condition:** logical correctness depending on execution interleaving; can occur **even when every individual variable access is atomic**.
- **Contention:** multiple threads competing for the same resource, typically hurting **performance**, not necessarily correctness.
- **Liveness:** the ability to make progress and finish; distinct from safety (preventing invalid states).

By the end of this lesson, you will be able to:

1. Prove how `counter++` can lose increments.
2. Distinguish Java's atomicity, visibility, ordering, and happens-before guarantees.
3. Choose appropriately among `volatile`, `synchronized`, `AtomicInteger`, `AtomicLong`, CAS, `LongAdder`, `Lock`, and task-synchronization tools.
4. Analyze race conditions caused by **separate `get`–`set` calls** even on `AtomicInteger`.
5. Use ownership, immutability, disjoint partitions, and local partial results to eliminate shared writes.
6. Implement **parallel reduction** and **parallel prefix scan** with explicit completion boundaries.
7. Distinguish race-freedom, linearizability, determinism, starvation, deadlock, and false sharing.
8. Write Java 17+ programs with deterministic outputs, oracle verification, and clean arithmetic overflow checks.
9. Evaluate correctness independently from performance, never inferring speed from worker count alone.

---

## 1. A Correct Sequential Algorithm Need Not Be Correct Concurrently

Consider a counter:

```java
int counter = 0;
```

Two threads both execute:

```java
counter++;
```

The intended logic performs two increments, so:

\[
\boxed{counter=2.}
\]

Logically, however, `counter++` comprises:

1. Read the current value.
2. Compute old value + 1.
3. Write the new value back.

A possible interleaving is:

| Step | Thread A | Thread B | Stored value |
| ---: | --- | --- | ---: |
| 1 | Read 0 | | 0 |
| 2 | | Read 0 | 0 |
| 3 | Compute 1 | | 0 |
| 4 | | Compute 1 | 0 |
| 5 | Write 1 | | 1 |
| 6 | | Write 1 | 1 |

Outcome:

\[
\boxed{counter=1\ne2.}
\]

This is a **lost update**: two logical increments collapsed into one because both read the same stale value.

**Note:** the table illustrates a plausible logical schedule, not a claim about exact machine instructions on a given JVM. The root issue is that the program lacks atomic update and synchronization guarantees.

### 1.1. Nature of the Bug

The bug is not that `0+1` failed, nor that two threads magically corrupt each other merely by running concurrently. The bug arises because a **state location is accessed by multiple writers without an enforcing protocol**.

To prove a parallel algorithm correct, verify:

- Every input element participates the exact expected number of times.
- Which tasks must wait for which other tasks' outputs.
- How many readers and writers touch each memory region.
- Which mechanism protects conflicting accesses.
- How many primitive memory accesses make up each logical operation.
- How post-completion reads synchronize with finished workers.
- Whether outputs must be identical across all valid schedules or satisfy an invariant.
- Whether arithmetic can overflow or suffer rounding drift.

### 1.2. Two Frequently Confused Bug Layers

**Access-level error:** multiple threads read/write a plain shared variable without a happens-before relation, causing a data race.

**Algorithmic-level error:** individual accesses are safe, yet a multi-step *check-then-act* or *read-modify-write* sequence is not executed as one atomic unit.

This lesson deliberately constructs an example of the **second layer** without relying on an indeterminate plain-variable data race to demonstrate the failure.

---

## 2. What Is a Data Race?

In the Java Memory Model (JMM), a data race occurs when accesses from different threads touch **the same variable**, at least one is a write (creating read/write or write/write conflict), and they are not ordered by **happens-before** and proper synchronization.

Dangerous example:

```java
final class UnsafeCounter {
    int value;
}

// Thread A:
unsafe.value++;

// Thread B:
unsafe.value++;
```

Without a lock, atomic primitive, or proper synchronization protocol, both accesses to `value` conflict. The JMM does not guarantee they behave like two atomic increments.

### 2.1. Which Accesses Conflict?

Cases to examine:

- A reads x, B writes x.
- A writes x, B reads x.
- A writes x, B writes x.

Without proper coordination, these are conflicting accesses on shared data.

Two threads **only reading** an already initialized and safely published value do not conflict.

Two threads writing to **distinct array elements**—with no range aliasing or unsynchronized concurrent readers over those elements—do not create a data race on the same element.

### 2.2. A Data Race Need Not Manifest on Every Run

A test run may return `counter=2` under a lucky schedule. Passing a thousand times does not prove a program is data-race-free.

Correctness must come from synchronization design and reasoning over all permitted schedules, not from observed runs alone.

### 2.3. Race Condition Is Broader Than Data Race

A race condition is an unintended dependence of correctness on event timing or interleaving. A race condition **can exist even with zero data races**.

Example:

```java
AtomicInteger count = new AtomicInteger(0);

// Both threads execute:
int old = count.get();
count.set(old + 1);
```

Both `get` and `set` are atomic on `count`, yet the pair is **not** an atomic increment. If both read 0 before either writes, the final value is 1 instead of 2.

Hence:

\[
\boxed{\text{All accesses atomic}\ \not\Rightarrow\
       \text{logical operation correct}.}
\]

### 2.4. Contention Is Not a Data Race

A million `AtomicInteger.incrementAndGet()` calls from many threads can produce exact answers while running slowly due to updating one hot cache line/variable.

**False sharing** between two independent slots on the same cache line likewise hurts performance without corrupting values.

Separate the two questions:

1. **Is it correct?** — safety, invariants, happens-before.
2. **Is it fast?** — contention, caches, scheduler, and memory bandwidth.

---

## 3. Three Properties: Atomicity, Visibility, Ordering

### 3.1. Atomicity

An atomic operation appears to occur at a single logical instant according to the primitive's contract.

```java
AtomicInteger count = new AtomicInteger();
count.incrementAndGet();
```

`incrementAndGet` is a single atomic read–modify–write, unlike:

```java
int old = count.get();
count.set(old + 1);
```

where another operation can interleave between the two calls.

**A single atomic variable does not make multi-variable transactions atomic.** Transferring money between accounts A and B touches two balances; updating two separate `AtomicLong`s lets readers observe a half-transferred state unless governed by a transaction-level protocol.

### 3.2. Visibility

One thread writes data and another reads it. Without synchronization, the reader is not guaranteed to observe the new value when expected.

Dangerous pattern:

```java
boolean stop = false;

// Worker:
while (!stop) {
    // work
}

// Controller:
stop = true;
```

Without synchronization, the JMM does not guarantee the worker thread ever sees the updated `stop`.

For a simple single-state flag:

```java
private volatile boolean stop;
```

can be appropriate. Yet `volatile` **provides no mutual exclusion** and never makes `stop++` or `count++` atomic.

### 3.3. Ordering

The JVM/JIT and hardware may reorder operations within permitted language rules. The Java Memory Model defines **happens-before** edges so threads observe writes consistently when synchronized properly.

Publication example:

```java
class Holder {
    int data;
    volatile boolean ready;
}

// Producer:
holder.data = 42;
holder.ready = true;

// Consumer:
if (holder.ready) {
    int result = holder.data;
}
```

If the consumer observes `ready=true` via volatile read, and no other writer violates the protocol on `data`/`ready`, the prior write `data=42` happens-before the consumer's read.

Do not generalize this pattern naively to repeated updates of the same flag without explicit data versioning or snapshots.

---

## 4. The Java Memory Model and Happens-Before

**Happens-before** (HB) specifies guaranteed memory visibility ordering. Wall-clock timing **does not substitute** for HB: "thread A started earlier than B" does not guarantee B sees A's writes.

### 4.1. Key Rules

| Mechanism | Happens-before guarantee |
| --- | --- |
| Program order in one thread | Earlier action in program order HB later action |
| `Thread.start()` | Actions before `start()` HB actions in the started thread |
| `Thread.join()` | Actions in a terminated thread HB actions after `join()` returns |
| `synchronized` monitor | Monitor unlock HB subsequent lock on **the same monitor** |
| `volatile` | Volatile write HB subsequent volatile read of the same variable per JMM |
| Executor / `Future` | Actions before submit HB task; task actions HB actions after `Future.get()` |
| `CountDownLatch` | Actions before `countDown` HB actions after `await` returns |
| Transitivity | A HB B and B HB C ⇒ A HB C |

Common principle: **synchronization relies on formal contracts**, not "lower latency" or "waiting a moment."

### 4.2. Why `sleep` Does Not Fix Visibility

`Thread.sleep(100)` pauses a thread for a duration, creating no happens-before edge between writer and reader of an unsynchronized variable.

If adding `sleep` makes a failure appear less often, the bug still exists under other schedules.

### 4.3. What Does `Future.get()` Do?

`Future.get()` waits for a task to finish (or throw); actions inside the task happen-before actions following successful retrieval from `Future` per Java's concurrency contract.

Thus:

```java
Future<Long> future = pool.submit(() -> computePartial());
long value = future.get();
```

provides a clear synchronization boundary for consuming results.

### 4.4. Happens-Before Alone Does Not Enforce Multi-Step Invariants

Code like:

```java
if (count.get() < limit) {
    count.incrementAndGet();
}
```

can still fail when multiple threads check and increment concurrently: both observe a value below `limit` before either increments. Every `AtomicInteger` call is atomic, yet the check-then-act pair **is not atomic as a whole**.

To enforce the limit, wrap check and update in a CAS loop or a lock.

---

## 5. Synchronization Mechanisms and Their Proper Scope

### 5.1. `volatile`

Fits simple flags or single-state publication needing visibility:

```java
private volatile boolean shutdownRequested;
```

Insufficient for:

```java
volatile int count;
count++; // still a non-atomic read-modify-write
```

`volatile` is also not a multi-field transaction mechanism or critical-section lock.

### 5.2. `synchronized`

```java
final class LockedCounter {
    private long count;

    public synchronized void increment() {
        count++;
    }

    public synchronized long get() {
        return count;
    }
}
```

On the same monitor:

- Synchronized regions never overlap across threads.
- Unlock/lock establishes HB.
- If **every access** to `count` holds the same monitor, increments execute atomically under this protocol.

Reading or writing `count` anywhere without the lock breaks the contract.

### 5.3. `AtomicInteger` / `AtomicLong`

Common operations:

```java
incrementAndGet()
getAndIncrement()
addAndGet(delta)
compareAndSet(expected, update)
get()
set(value)
```

`incrementAndGet()` performs an atomic increment. `get()` followed by `set()` is two separate operations that do not protect invariants against interleaving.

### 5.4. CAS Loop

Conditional increment below a ceiling:

```java
static boolean tryIncrementBelow(
        AtomicInteger counter, int limit) {

    for (;;) {
        int old = counter.get();

        if (old >= limit) {
            return false;
        }

        if (counter.compareAndSet(old, old + 1)) {
            return true;
        }

        // State changed: retry.
    }
}
```

Preconditions: non-negative values and bounds ensuring `old+1` cannot overflow `int`; application specs must validate inputs.

If `compareAndSet` fails, retry or handle failure explicitly—never report success when the update did not occur.

### 5.5. `LongAdder`

`LongAdder` lowers contention across many writers using striped internal cells:

```java
LongAdder adder = new LongAdder();
adder.increment();
```

After all updating tasks complete, `sum()` equals the total of completed updates. However, **`sum()` called while writers are active is not an atomic snapshot across all cells**; never rely on it to enforce an invariant like `count<=limit` concurrently with active writers.

### 5.6. `ReentrantLock`

`ReentrantLock` offers explicit lock/unlock, `tryLock`, interruptible locking, and `Condition` objects.

```java
lock.lock();
try {
    // Read and update protected state.
} finally {
    lock.unlock();
}
```

Always unlock in `finally` so exceptions or early returns never leave the lock held.

### 5.7. `ConcurrentHashMap`

`ConcurrentHashMap` guarantees thread-safe per-key operations like `merge` and `compute`.

Yet modifying **two keys** in two separate calls is not an atomic two-key transaction, and iterating while concurrent updates occur does not guarantee a consistent point-in-time snapshot.

Determine whether your invariant spans **one key, one variable, or multiple variables** before choosing a primitive.

---

## 6. Counterexample: Atomic `get`/`set` Yielding a Wrong Increment

Two threads execute:

```java
int old = counter.get();
barrier.await();
counter.set(old + 1);
```

Here `counter` is `AtomicInteger(0)` and `barrier` is `CyclicBarrier(2)`.

- Thread A reads 0.
- Thread B reads 0.
- Both reach the barrier before either proceeds.
- A writes 1.
- B writes 1.

The outcome is guaranteed to be:

\[
\boxed{1}
\]

instead of the expected result of **two increments**:

\[
\boxed{2}.
\]

This is a **logical-operation race condition** even though every `get` and `set` is atomic. The barrier forces this schedule deterministically without depending on an accidental data race.

Replacing `get`/`set` with:

```java
counter.incrementAndGet();
```

yields 2 after two successful increments.

### 6.1. Why Not Just Add `sleep`?

`sleep` cannot enforce that both threads read before either writes. A barrier sets a strict rendezvous: **every party completes the read step before any party enters the write step**.

When using barriers, ensure the pool has enough threads for all parties to arrive; a single-thread pool running two tasks awaiting a two-party barrier hangs.

---

## 7. Designing Parallel Summation Without `sharedSum`

Consider:

\[
\boxed{S=\sum_{i=1}^{1\,000\,000}i=500\,000\,500\,000.}
\]

Partition into four non-overlapping ranges:

| Worker | Integer range | Partial sum |
| ---: | --- | ---: |
| 0 | 1..250,000 | 31,250,125,000 |
| 1 | 250,001..500,000 | 93,750,125,000 |
| 2 | 500,001..750,000 | 156,250,125,000 |
| 3 | 750,001..1,000,000 | 218,750,125,000 |

Merge:

\[
31\,250\,125\,000+
93\,750\,125\,000+
156\,250\,125\,000+
218\,750\,125\,000
=\boxed{500\,000\,500\,000}.
\]

### 7.1. Two Partition Invariants

If `I_j` is worker j's index set:

\[
I_i\cap I_j=\varnothing
\quad(i\ne j),
\]

\[
\bigcup_j I_j=\{1,\ldots,N\}.
\]

No elements are dropped or double-counted.

### 7.2. No Shared Sum Variable

Each task computes:

```java
long local = 0;
for (int i = start; i < end; i++) {
    local = Math.addExact(local, i + 1L);
}
return local;
```

`local` is private to the task. The main thread collects each `Future<Long>` via `get()` and sums them. No two workers ever write to a shared total.

### 7.3. Benefits

- Far less contention than locking per element on a shared variable.
- Easy to prove zero lost updates.
- Deterministic merge order enhances reproducibility.
- Extends cleanly to sums, per-region histograms, dot products, and associative aggregations.

Never assume "fewer locks" automatically means faster: for small inputs, task-creation and synchronization overhead can outweigh parallel gains.

---

## 8. Parallel Prefix Scan: Dependencies Must Be Respected

Reduction returns one aggregate. **Inclusive prefix scan** returns the prefix sum at every position.

Example:

```text
Input:  [1,2,3,4,5,6,7,8]
Output: [1,3,6,10,15,21,28,36]
```

Running concurrently on the same plain array:

```java
// INCORRECT when run concurrently on the same plain array:
a[i] += a[i - 1];
```

lets one task read `a[i-1]` either before or after another task overwrites it, producing wrong answers and a data race.

### 8.1. Hillis–Steele Scan Using Two Arrays per Round

For a stage with stride d:

\[
dst[i]=
\begin{cases}
src[i],&i<d,\\
src[i]+src[i-d],&i\ge d.
\end{cases}
\]

All tasks in this round **only read `src`** and write to **disjoint indices** of `dst`.

Only after all `Future.get()` calls complete is `dst` promoted to `src` for the next round. Strides progress as:

\[
d=1,2,4,\ldots
\]

### 8.2. Stage-by-Stage Example

```text
Initial: [1,2,3,4,5,6,7,8]
d=1:     [1,3,5,7,9,11,13,15]
d=2:     [1,3,6,10,14,18,22,26]
d=4:     [1,3,6,10,15,21,28,36]
```

The final array contains all prefix sums.

### 8.3. Invariant Proof

At the start of round d, `src[i]` holds the sum of up to d consecutive elements ending at i. When `i≥d`, `src[i]` and `src[i-d]` cover two adjacent blocks, merging into up to `2d` elements. When `i<d`, `src[i]` already spans the entire prefix up to i.

Across `d=1,2,4,...`, covered block length doubles every round. Once d covers n, every element holds its complete prefix sum.

### 8.4. Complexity

For n elements:

- O(log n) stages in the standard model.
- O(n) operations per stage.
- Total work O(n log n).
- Ideal span O(log n) given enough processors and per-stage barriers.
- Auxiliary space O(n) for source/target arrays, excluding task scheduling overhead.

Hillis–Steele is easy to understand yet not work-efficient compared with O(n) sequential scan. **Blelloch scan** uses upsweep/downsweep to achieve O(n) work and O(log n) span in the appropriate model.

### 8.5. Parallel Arithmetic

Exact integer addition is mathematically associative, though Java `long` is bounded. The code uses `Math.addExact` to catch overflow.

With `double`, changing addition grouping alters low bits due to rounding; never misclassify every tiny rounding difference as a data race.

---

## 9. Ownership and Safe Publication

### 9.1. Read-Only Inputs

If an input is fully initialized before submitting tasks and no thread mutates it while tasks read, multiple tasks can read concurrently without per-element locking.

Submitting through `ExecutorService` provides the required publication visibility for data prepared before `submit`.

If a concurrent writer modifies inputs, use immutable snapshots or explicit synchronization.

### 9.2. Partitioned Outputs

Example:

```text
Worker 0 writes result[0..249]
Worker 1 writes result[250..499]
Worker 2 writes result[500..749]
Worker 3 writes result[750..999]
```

Each element has a single writer, preventing element-level write races. The main thread reads after all workers complete.

Distinct indices can still share a cache line, causing **false sharing**, which differs from a race on the same slot.

### 9.3. Immutable Snapshots

Instead of mutating fields of a live object being read concurrently, a writer can construct a fresh **immutable** snapshot and publish the reference via `volatile` or `AtomicReference` under a clean protocol.

Caveats:

- A `final` reference does not make a referenced mutable object immutable.
- If a snapshot wraps a mutable `long[]`, guard against external array mutation.
- Safe publication ensures readers see properly initialized fields; it does not synchronize later mutations if the object stays mutable.

---

## 10. Linearizability, Safety, and Liveness

### 10.1. Safety

Safety specifies "what bad thing must never happen":

- No dropped or double-counted contributions in a sum.
- Counters never exceed their limit.
- No torn reads mid-transaction.
- No incomplete paths returned as final results.

### 10.2. Liveness

Liveness specifies "progress must eventually happen and finish," such as:

- Tasks do not hang forever in circular lock waits.
- Barriers eventually release when all parties arrive.
- Valid requests are not starved indefinitely under scheduling assumptions.

A **data-race-free** program can still deadlock or starve.

### 10.3. Deadlock

Example:

```text
Thread A holds lock X, waits for lock Y.
Thread B holds lock Y, waits for lock X.
```

Both wait indefinitely.

Standard remedies: **acquire locks in a consistent global order**, use bounded waits or `tryLock` when appropriate, unlock in `finally`, and avoid holding a lock while calling `Future.get()` on a task that needs the same lock.

### 10.4. Starvation and Livelock

- **Starvation:** a thread is repeatedly denied access to a resource.
- **Livelock:** threads keep reacting to one another without making useful forward progress.

Lock-free does not guarantee every thread finishes in bounded steps (*wait-free*). CAS loops can retry repeatedly under contention.

### 10.5. Linearizability

An operation is linearizable if it appears to take effect atomically at some point between its invocation and response, respecting the order of non-overlapping calls.

`AtomicInteger.incrementAndGet()` is linearizable. By contrast, `get()` followed by `set()` is **not** a linearizable increment.

`LongAdder.sum()` during concurrent writes is not an atomic snapshot across all cells; if you need linearizable reads alongside concurrent writers, choose a different mechanism.

---

## 11. Java 17+: Standalone Program with Deterministic Output

File: **`DataRaceCorrectnessDemo.java`**.

Demonstrates:

1. Separate `AtomicInteger.get()`/`set()` with a barrier forcing both threads to read 0, yielding **1 instead of 2**.
2. Four workers incrementing 50,000 times with `incrementAndGet()`, yielding **200000**.
3. Four workers incrementing with `synchronized`, yielding **200000**.
4. Four workers using `LongAdder`, calling `sum()` only after `Future.get()`, yielding **200000**.
5. Summing 1..1,000,000 across four partitions, yielding **500000500000**.
6. Eight-element inclusive scan via staged double arrays, yielding `[1,3,6,10,15,21,28,36]`.
7. Scans for `n=1`, `n=0`, `null` rejection, and overflow detection inside `Future`.

**Does not print output from a nondeterministic plain-`int` data race.** All stdout lines rely solely on guaranteed barrier, atomic, and `Future.get` behavior.

### 11.1. Complete Source Code

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class DataRaceCorrectnessDemo {

    private static final int WORKERS = 4;
    private static final int INCREMENTS = 50_000;

    static final class LockedCounter {
        private long value;

        synchronized void increment() {
            value++;
        }

        synchronized long get() {
            return value;
        }
    }

    // Both get() calls complete before either set().
    // Atomic accesses do not make the get+set pair atomic.
    static int brokenGetSet(ExecutorService pool)
            throws Exception {

        AtomicInteger counter = new AtomicInteger(0);
        CyclicBarrier afterReads = new CyclicBarrier(2);

        Callable<Void> update = () -> {
            int old = counter.get();
            afterReads.await();
            counter.set(old + 1);
            return null;
        };

        Future<Void> first = pool.submit(update);
        Future<Void> second = pool.submit(update);
        first.get();
        second.get();

        return counter.get();
    }

    static int safeAtomicIncrements(ExecutorService pool)
            throws Exception {

        AtomicInteger counter = new AtomicInteger(0);
        List<Future<?>> tasks = new ArrayList<>();

        for (int w = 0; w < WORKERS; w++) {
            tasks.add(pool.submit(() -> {
                for (int j = 0; j < INCREMENTS; j++) {
                    counter.incrementAndGet();
                }
            }));
        }

        for (Future<?> task : tasks) {
            task.get();
        }

        return counter.get();
    }

    static long safeSynchronizedIncrements(
            ExecutorService pool) throws Exception {

        LockedCounter counter = new LockedCounter();
        List<Future<?>> tasks = new ArrayList<>();

        for (int w = 0; w < WORKERS; w++) {
            tasks.add(pool.submit(() -> {
                for (int j = 0; j < INCREMENTS; j++) {
                    counter.increment();
                }
            }));
        }

        for (Future<?> task : tasks) {
            task.get();
        }

        return counter.get();
    }

    static long safeLongAdderAfterJoins(
            ExecutorService pool) throws Exception {

        LongAdder counter = new LongAdder();
        List<Future<?>> tasks = new ArrayList<>();

        for (int w = 0; w < WORKERS; w++) {
            tasks.add(pool.submit(() -> {
                for (int j = 0; j < INCREMENTS; j++) {
                    counter.increment();
                }
            }));
        }

        // Read sum only after every updating task completes.
        for (Future<?> task : tasks) {
            task.get();
        }

        return counter.sum();
    }

    // Compute sum(1..n) with no shared mutable accumulator.
    static long partitionedSum(
            int n, ExecutorService pool) throws Exception {

        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }

        List<Future<Long>> tasks = new ArrayList<>();

        for (int w = 0; w < WORKERS; w++) {
            final int start =
                    w * (n / WORKERS)
                    + Math.min(w, n % WORKERS);

            final int end =
                    start
                    + n / WORKERS
                    + (w < n % WORKERS ? 1 : 0);

            tasks.add(pool.submit(() -> {
                long local = 0L;

                for (int i = start; i < end; i++) {
                    local = Math.addExact(local, i + 1L);
                }

                return local;
            }));
        }

        long answer = 0L;

        for (Future<Long> task : tasks) {
            answer = Math.addExact(answer, task.get());
        }

        return answer;
    }

    // Inclusive Hillis-Steele scan with a full stage barrier.
    static long[] parallelPrefixScan(
            long[] input, ExecutorService pool)
            throws Exception {

        if (input == null) {
            throw new IllegalArgumentException(
                    "Input must not be null");
        }

        long[] current = input.clone();
        int n = current.length;
        final int chunk = 2;

        for (int offset = 1; offset < n; ) {
            final int shift = offset;
            final long[] source = current;
            final long[] target = new long[n];
            List<Future<?>> tasks = new ArrayList<>();

            for (int start = 0; start < n; start += chunk) {
                final int lo = start;
                final int hi = Math.min(start + chunk, n);

                tasks.add(pool.submit(() -> {
                    for (int i = lo; i < hi; i++) {
                        if (i < shift) {
                            target[i] = source[i];
                        } else {
                            target[i] = Math.addExact(
                                    source[i],
                                    source[i - shift]);
                        }
                    }
                }));
            }

            // Every task from this stage must finish first.
            for (Future<?> task : tasks) {
                task.get();
            }

            current = target;

            // Avoid overflow of the shift when n is huge.
            if (offset > n / 2) {
                break;
            }
            offset *= 2;
        }

        return current;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool =
                Executors.newFixedThreadPool(WORKERS);

        try {
            System.out.println(
                    "Atomic get/set with barrier: "
                    + brokenGetSet(pool));

            System.out.println(
                    "Atomic incrementAndGet: "
                    + safeAtomicIncrements(pool));

            System.out.println(
                    "Synchronized increments: "
                    + safeSynchronizedIncrements(pool));

            System.out.println(
                    "LongAdder after joins: "
                    + safeLongAdderAfterJoins(pool));

            System.out.println(
                    "Partitioned sum 1..1000000: "
                    + partitionedSum(1_000_000, pool));

            long[] scan = parallelPrefixScan(
                    new long[] {1, 2, 3, 4, 5, 6, 7, 8},
                    pool);

            System.out.println(
                    "Parallel prefix scan: "
                    + Arrays.toString(scan));

            System.out.println(
                    "Singleton scan: "
                    + Arrays.toString(
                            parallelPrefixScan(
                                    new long[] {42}, pool)));

            System.out.println(
                    "Empty scan: "
                    + Arrays.toString(
                            parallelPrefixScan(
                                    new long[0], pool)));

            boolean nullRejected = false;
            try {
                parallelPrefixScan(null, pool);
            } catch (IllegalArgumentException ex) {
                nullRejected = true;
            }

            System.out.println(
                    "Null input rejected: " + nullRejected);

            boolean overflowDetected = false;
            try {
                parallelPrefixScan(
                        new long[] {Long.MAX_VALUE, 1L},
                        pool);
            } catch (ExecutionException ex) {
                overflowDetected =
                        ex.getCause() instanceof ArithmeticException;
            }

            System.out.println(
                    "Overflow detected: " + overflowDetected);
        } finally {
            pool.shutdown();
        }
    }
}
```

### 11.2. Compile and Run

Requires JDK 17+:

```bash
javac DataRaceCorrectnessDemo.java
java DataRaceCorrectnessDemo
```

**Expected stdout:**

```text
Atomic get/set with barrier: 1
Atomic incrementAndGet: 200000
Synchronized increments: 200000
LongAdder after joins: 200000
Partitioned sum 1..1000000: 500000500000
Parallel prefix scan: [1, 3, 6, 10, 15, 21, 28, 36]
Singleton scan: [42]
Empty scan: []
Null input rejected: true
Overflow detected: true
```

### 11.3. Why Does `get`/`set` Yield 1?

Both tasks call `counter.get()` before the barrier and observe 0, since neither can call `set` until both reach the barrier. Afterward, each writes 1, leaving a final value of 1.

Individual accesses are atomic, yet **one of the two logical increments is lost**.

### 11.4. Why Do All Three Safe Counters Yield 200000?

Four workers each increment 50,000 times:

\[
4\cdot50\,000=200\,000.
\]

- `AtomicInteger.incrementAndGet` drops no increments.
- `LockedCounter` guards increments inside `synchronized` on one monitor.
- `LongAdder.sum` is called only after all tasks complete.

These counters can differ sharply in throughput; **identical correctness** does not mean identical execution speed.

### 11.5. Why Is the Partitioned Sum Exact?

Each worker receives a disjoint `[start,end)` range. Every integer `i+1` from 1 to 1,000,000 is processed once. `local` is task-private; the main thread sums task results after `Future.get()`.

There is no shared `sharedSum` variable written by multiple workers.

### 11.6. Why Does the Scan Never Overwrite Previous-Round Data?

- Each stage only reads `source`.
- Different tasks write disjoint indices of `target`.
- The main thread awaits every `Future.get()` before assigning `current=target`.
- The next round starts only after the current round completes.

This enforces dependency order rather than relying on timing luck.

### 11.7. Why Does Overflow Surface as `ExecutionException`?

`Math.addExact` executes inside a submitted task. When `long` overflows, the task throws `ArithmeticException`. When `Future.get()` retrieves the task's outcome, Java wraps the task exception inside `ExecutionException`. Its underlying cause sits in `getCause()`, so testing:

```java
ex.getCause() instanceof ArithmeticException
```

verifies overflow detection cleanly.

### 11.8. Small-n Cases

- `n=0`: empty scan array, zero rounds, returns `[]`.
- `n=1`: zero additions, returns copy `[42]`.
- `n=2`: one stage with shift 1, returns `[a0, a0+a1]`.
- Odd `n`: power-of-two shifts continue until full coverage.
- `null` input: rejected with `IllegalArgumentException`.

### 11.9. Demo Limitations

- Uses a four-worker pool so the two-party barrier has sufficient threads.
- Omits timeouts; production code with potentially failing tasks should configure cancellation/timeouts.
- `Math.addExact` checks `long` overflow rather than solving >64-bit arithmetic.
- `shutdown()` stops accepting new tasks without forcefully interrupting running ones; the demo explicitly awaits all active `Future`s.
- This is a deterministic correctness demo, **not a latency benchmark** for any specific machine.

---

## 12. Correctness Proofs and Complexity

### 12.1. Atomic Counter

Invariant: after m successful `incrementAndGet()` calls, the counter equals initial value + m.

Base `m=0` holds. Each atomic increment increases the value by 1 without overwriting concurrent increments, so induction holds for all m within `int` limits.

### 12.2. Synchronized Counter

When all accesses share the same monitor, increments serialize under mutual exclusion. Each adds 1, so after m calls the count is m.

Any unguarded write outside the lock invalidates the proof.

### 12.3. Reduction

Let index sets `I_j` be pairwise disjoint with union covering the input. When task j computes the exact sum over `I_j`:

\[
\sum_j\sum_{i\in I_j}a_i=\sum_i a_i.
\]

Correctness rests on the partition, independent of when tasks start. Combining after `Future` completion removes any shared accumulator synchronization.

### 12.4. Scan

Invariant: before stage with offset d, `source[i]` holds the sum of up to d consecutive elements ending at i. `target[i]` merges two adjacent blocks or copies the boundary prefix.

After O(log n) stages, position i covers exactly `0..i`. `Future.get()` barriers prevent any subsequent stage from reading unready data.

### 12.5. Complexity

| Technique | Work | Dependencies and notes |
| --- | --- | --- |
| Atomic counter M times | O(M) | Contention on one variable can cap throughput |
| Synchronized counter M times | O(M) | Updates on one monitor serialize |
| `LongAdder` M times | O(M) | Reduces contention; `sum()` is not an atomic snapshot mid-write |
| Reduction N items, P workers | O(N+P) | Local sums ~N/P each; merging P partials takes O(P) |
| Hillis–Steele scan | O(N log N) | O(log N) stages, O(N) extra space, task overhead outside ideal bound |

These work/span figures are not measured milliseconds. For small N, task creation and synchronization can underperform sequential code.

---

## 13. Correct Synchronization Can Still Perform Poorly

### 13.1. Contention on One Hot Variable

One shared `AtomicInteger` stays correct yet forces all writers to fight over the same variable. Adding threads need not increase throughput linearly.

### 13.2. False Sharing

Two **distinct** variables on one cache line updated alternately by two cores trigger heavy coherence traffic. Outputs remain right while runtime degrades.

Never blame false sharing for wrong numerical outputs when a lost update occurred; they are distinct phenomena.

### 13.3. Overly Tiny Tasks

When each addition is trivial, spawning a task and `Future` per item costs far more than the arithmetic. Pick appropriate block sizes.

### 13.4. Overly Coarse Locks

Holding a lock while processing an entire array forces every other thread to wait, effectively serializing execution.

### 13.5. Memory Bandwidth and Locality

Large arrays scanned concurrently hit RAM bandwidth limits. Contiguous partitioning improves cache locality without removing hardware bandwidth ceilings.

### 13.6. Separate Benchmarking Is Required

Compare against a proper sequential baseline on identical input, warm up the JIT first, run multiple trials, and report data size, worker count, JDK version, and hardware. Never cite "four tasks" as proof of 4× speedup.

---

## 14. Rigorous Concurrency Testing

### 14.1. Testing P=1 Is Not Enough

A program with a write-interleaving bug can pass 100% of runs on a single worker.

### 14.2. Stress-Running Repeatedly Is Not a Proof

A race condition may occur only under rare schedules. Passing a million runs does not prove every schedule is valid.

Pair HB/invariant proofs with targeted schedule testing.

### 14.3. Using Barriers to Force Interleavings

`brokenGetSet` forces both reads before any write. The outcome 1 is a **structured, reproducible counterexample** without relying on fragile `Thread.sleep`.

Never set barrier party count higher than tasks able to reach it concurrently, or the test will hang.

### 14.4. Reduction Oracle

For summing `1..N`:

\[
\boxed{\frac{N(N+1)}2}
\]

serves as a clean independent oracle when evaluated in non-overflowing types.

Alternatively, run a separate sequential loop to compare against merged partials.

### 14.5. Scan Oracle

For input `a`:

```java
long running = 0;
for (int i = 0; i < a.length; i++) {
    running = Math.addExact(running, a[i]);
    expected[i] = running;
}
```

Compare **every position** of the scan, not only the final entry.

### 14.6. Boundary and Edge Cases

| Case | Expected outcome |
| --- | --- |
| Two `Atomic` `get`/`set` with barrier | Result 1, proving compound action is non-atomic |
| Two `incrementAndGet` calls | Result 2 |
| Four workers × 50,000 atomic increments | 200,000 |
| Four workers × 50,000 locked increments | 200,000 |
| `LongAdder` after joins | 200,000 |
| Sum 1 to 1,000,000 | 500,000,500,000 |
| Scan `[1..8]` | `[1,3,6,10,15,21,28,36]` |
| Scan `[42]` | `[42]` |
| Scan empty array | `[]` |
| Scan `null` | Rejected |
| `Long.MAX_VALUE + 1` in worker | `ExecutionException` wrapping `ArithmeticException` |
| `n` not divisible by `P` | Every element still processed once |
| Negative and zero values | Prefixes and sums match oracle |
| Threads exceeding element count | Empty slices allowed per contract |
| Writer mutating input during read | Requires snapshot/sync; never assume safe |

### 14.7. Specialized Tools

For JMM litmus tests, **jcstress** is useful when supported. For JVM microbenchmarking, use **JMH** with proper warm-up.

Never treat such tools as an "automatic proof of universal correctness"; explicit invariant design remains essential.

---

## 15. Common Pitfalls

1. **Confusing concurrent threads with a data race**, even when accesses never conflict.
2. **Assuming one passing run means race-free.**
3. **Assuming race-free means algorithmically correct**, overlooking non-atomic compound logic.
4. **Using `counter++` on a plain variable** across multiple writers.
5. **Adding `volatile` thinking `++` becomes atomic.**
6. **Switching `int` to `AtomicInteger` while keeping separate `get`–`set` calls.**
7. **Check-then-act via two separate atomic calls**, overshooting limits.
8. **Ignoring a failed CAS without retrying or handling**, dropping updates.
9. **Overflowing `old+1` in a CAS loop.**
10. **Using a single atomic variable to guard a multi-variable invariant**, which fails.
11. **Reading worker-written data before `Future.get`/`join`**, missing synchronization boundaries.
12. **Using `sleep` instead of happens-before edges.**
13. **Synchronizing on two different monitor objects**, providing no mutual exclusion.
14. **Letting one code path read/write without holding the lock**, breaking the locking protocol.
15. **Forgetting `unlock()` inside `finally`.**
16. **Holding a lock while awaiting a `Future` that needs that lock**, deadlocking.
17. **Assuming `LongAdder.sum()` mid-write is an atomic snapshot**, which is false.
18. **Assuming concurrent maps give atomic multi-key transactions**, which is false.
19. **Assuming a `final` reference makes mutable contents immutable**, which is false.
20. **Forgetting safe publication of shared read-only inputs.**
21. **Having two workers write the same output index**, causing a data race.
22. **Reading and writing the same scan array within one round**, breaking dependencies.
23. **Advancing to the next scan stage before all tasks in the current stage finish.**
24. **Splitting partitions with overlaps or gaps.**
25. **Summing partial results before tasks finish.**
26. **Ignoring worker exceptions hidden in `Future.get`.**
27. **Failing to detect `long` overflow.**
28. **Expecting `double` reduction to be bitwise identical when summation order changes.**
29. **Dismissing every floating-point mismatch as rounding**, masking real races.
30. **Skipping `n=0`, `n=1`, and odd `n` cases.**
31. **Using a two-party barrier on an undersized thread pool**, hanging.
32. **Acquiring multiple locks in inconsistent orders**, deadlocking.
33. **Confusing false sharing with lost updates** (performance vs. correctness).
34. **Spawning huge numbers of tiny tasks for cheap operations**, inflating overhead.
35. **Claiming a four-worker pool runs 4× faster without benchmarks.**
36. **Mixing correctness tests with timing benchmarks.**
37. **Checking only the last element of a scan**, missing internal prefix bugs.
38. **Running only random stress tests without targeted interleaving tests.**
39. **Neglecting liveness**: data stays valid yet threads hang indefinitely.
40. **Assuming `ExecutorService.shutdown()` instantly terminates running tasks**, which it does not.

---

## 16. Self-Check Exercises

### Exercise 1
What is a data race? Include the requirement of at least one writer.

### Exercise 2
How does a race condition differ from a data race?

### Exercise 3
Construct a two-thread schedule for `count++` resulting in `count=1` instead of 2.

### Exercise 4
Why does `volatile int count` fail to fix `count++`?

### Exercise 5
Why are individual `AtomicInteger.get()` and `set()` calls insufficient for incrementing?

### Exercise 6
With a barrier forcing both threads to read before either writes, what do two `get`/`set` increments from 0 produce?

### Exercise 7
Distinguish atomicity from visibility.

### Exercise 8
Which mechanisms establish happens-before relationships?

### Exercise 9
Why cannot `sleep` replace `Future.get`?

### Exercise 10
What does `Future.get()` guarantee regarding a task?

### Exercise 11
What kind of state is `volatile boolean` suited for?

### Exercise 12
Explain why one `AtomicLong` does not protect a two-account transfer.

### Exercise 13
How does `incrementAndGet()` differ from `get()` followed by `set()`?

### Exercise 14
In a CAS loop, what happens when `compareAndSet` returns `false`?

### Exercise 15
What risk occurs if two threads both check `count<10` and increment from 9?

### Exercise 16
Why should `LongAdder.sum` not be used as an exact threshold check while writers are active?

### Exercise 17
Why is `LongAdder.sum` valid for the final count after all joins complete?

### Exercise 18
What two partition properties prevent dropped or double-counted elements in a sum?

### Exercise 19
What is the sum of `1..1,000,000`?

### Exercise 20
Why does computing local partial sums reduce contention?

### Exercise 21
Why is writing directly into `source` during the same parallel scan round dangerous?

### Exercise 22
Write the formula for one scan round with shift `d` using separate `source` and `target` arrays.

### Exercise 23
After shift 1 on `[1..8]`, what is the array?

### Exercise 24
After shift 2, what is the array?

### Exercise 25
After shift 4, what is the array?

### Exercise 26
What is the work complexity of Hillis–Steele scan?

### Exercise 27
How does Blelloch scan improve work complexity?

### Exercise 28
What is linearizability?

### Exercise 29
Can a program without data races still deadlock?

### Exercise 30
Two threads each hold one lock and wait for the other's lock. What is this?

### Exercise 31
Name one way to prevent deadlock.

### Exercise 32
How does false sharing differ from a lost update?

### Exercise 33
Do two threads writing different array indices create a race on the same index?

### Exercise 34
Why is safe publication necessary even for read-only objects?

### Exercise 35
Why do 1,000 passing runs fail to prove race-freedom?

### Exercise 36
How does a barrier outperform `sleep` when testing interleavings?

### Exercise 37
If `Math.addExact` throws inside a worker, how does `Future.get` report it?

### Exercise 38
Can a floating-point reduction differ due to summation order even with zero races?

### Exercise 39
Distinguish safety from liveness.

### Exercise 40
Four workers each performing 50,000 atomic increments yield what total?

### Suggested Answers

1. Conflicting accesses to the same variable from different threads, with at least one write and no proper HB/synchronization ordering.
2. A race condition is a logic-level interleaving bug; a data race is an unsynchronized memory-access conflict.
3. A reads 0, B reads 0, A writes 1, B writes 1.
4. `volatile` does not make a read–modify–write sequence atomic.
5. Each `get`/`set` is atomic individually, yet another thread can interleave between the two calls.
6. 1.
7. Atomicity ensures an operation executes without exposing intermediate state; visibility ensures updates are observable across threads via synchronization.
8. `synchronized` unlock/lock, `volatile` write/read, `Thread.start`/`join`, `Future.get`, and latch/barrier contracts.
9. `sleep` only delays execution; `Future.get` awaits completion and establishes HB.
10. Task completion and visibility of task actions/effects after `get` returns.
11. A stop flag or single-writer status under a clear protocol; never for atomic increments.
12. Two separate variables have intermediate states requiring protection of the multi-variable invariant.
13. `incrementAndGet` is one atomic RMW; `get`–`set` is two separate operations.
14. Re-read current state and retry, or handle failure per protocol.
15. Both threads may observe 9 and increment together to 11.
16. It does not produce an atomic snapshot across cells while writers are mutating them.
17. Because all updates have completed before the final read.
18. Subranges are pairwise disjoint and their union covers the entire input.
19. `500000500000`.
20. Each task accumulates in a private variable and merges only upon completion.
21. A worker can read a slot freshly overwritten by another worker in the same round, violating the invariant.
22. `dst[i]=src[i]` if `i<d`; otherwise `dst[i]=src[i]+src[i-d]`.
23. `[1,3,5,7,9,11,13,15]`.
24. `[1,3,6,10,14,18,22,26]`.
25. `[1,3,6,10,15,21,28,36]`.
26. O(n log n).
27. O(n) work and O(log n) span in the appropriate parallel model.
28. An operation appears to occur at a single logical instant between invocation and return.
29. Yes; deadlock is a liveness failure distinct from data races.
30. Deadlock.
31. Acquire locks in a consistent global order and release them in `finally`.
32. False sharing causes cache-coherence slowdown; lost updates corrupt logical data.
33. No, if indices are distinct and not concurrently conflicted on the same slot; false sharing can still occur.
34. So readers observe properly initialized fields under the JMM.
35. A failing schedule may simply not have occurred yet; prove HB/invariants instead.
36. A barrier enforces a strict ordering boundary; `sleep` guarantees nothing about task progress.
37. `Future.get` throws `ExecutionException`, with the original cause in `getCause()`.
38. Yes; `double` addition is not bit-exact associative due to rounding.
39. Safety: no lost updates or bad states; liveness: tasks do not hang forever.
40. `200000`.

---

## Takeaways

When parallelizing an algorithm, define **both dependency edges and memory access ownership**.

- **Data race:** unsynchronized conflicting memory accesses.
- **Race condition:** logic-level interleaving bug, even when individual accesses are atomic.
- **Atomicity:** `incrementAndGet` differs from `get` followed by `set`.
- **Visibility and ordering:** establish happens-before via monitors, `volatile`, `Future.get`, `join`, latches, or barriers per contract.
- **Minimize sharing:** task-owned outputs, local partial sums, and post-completion merging.
- **Scan:** read-only `source`, disjoint `target` writes, and full per-stage waiting.
- **Liveness:** prevent deadlocks, starvation, and undersized barrier pools.
- **Performance:** measure contention, false sharing, and overhead independently.

A **data-race-free** program is not automatically **invariant-correct**, and a program that **passes once** is not automatically **safe**. Reliable correctness requires specifications, invariants, happens-before edges, properly scoped atomic operations, and independent oracle testing.
