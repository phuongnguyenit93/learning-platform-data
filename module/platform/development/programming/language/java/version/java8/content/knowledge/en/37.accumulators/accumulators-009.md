# Do Not Use Statistical Counters as Exact Control Conditions

**Parent topic:** Accumulators in Java concurrency. **Core issue:** Why `LongAdder`, `DoubleAdder`, and `LongAccumulator` are suitable for collecting statistics under contention, yet **their aggregated values must not be used as exact decision conditions** such as quota limits, remaining seats, inventory, maximum active connections, granted permissions, or checks allowing only a single thread to proceed.

**Version scope:** The accumulator classes in `java.util.concurrent.atomic`, `AtomicLong`, `AtomicInteger`, `AtomicReference`, `Semaphore`, `CountDownLatch`, and `Future` are all current Java SE APIs. Examples with complete syntax use **Java 17+**, with compile/run commands and deterministic stdout. A few code samples use Java 17 `record`; it is not claimed that `record` belongs to Java 8.

> **Core idea:** A statistical counter reports **how much has been observed**; a coordination mechanism decides **whether the next action is permitted**. For statistics, a `sum()` call that does not represent an atomic snapshot while multiple threads update can be acceptable. For a "never exceed 100" decision, checking the condition and changing state must belong to **the same atomic synchronization operation**. Even when reading via `AtomicLong.get()` is atomic, the sequence `if (count.get() < limit) count.incrementAndGet()` is still a *check-then-act race*.

## 1. Two requirements that look similar yet have different contracts

Consider an application with two goals:

1. **Statistics:** "How many requests have been received in this interval?" It needs to increment fast under high load and export reports periodically; when read during writes, some latest updates may not yet appear in the aggregated result.
2. **Control condition:** "Only the first 100 requests are granted a slot; the 101st request must be rejected." **Never grant 101 slots**, even if two threads simultaneously observe 99.

These two requirements use different semantics:

| Scenario | Data being read | Correctness to achieve | Suitable tool |
| --- | --- | --- | --- |
| Count requests for dashboard display | Observed statistic | Total after updates settle must be right; direct reads during updates may not be snapshots | `LongAdder` |
| Aggregate floating-point measurements | Observed statistic | Rounding error and unfixed addition order are acceptable | `DoubleAdder` |
| Measure max latency or min sample | Accumulated value | Concurrent reads may not be snapshots, but final post-quiescence result matches the combining function | `LongAccumulator` / `DoubleAccumulator` |
| Grant at most N lifetime slots | Control state | Every grant and quota increment must share one atomic point | `AtomicInteger`/`AtomicLong` CAS or atomic update |
| Allow at most N **concurrent** tasks | Permits currently in use | Never let tasks holding permits exceed N | `Semaphore`, release in `finally` |
| Reserve at most N items per SKU | State with invariant | No overselling; update coupled with deduction condition | CAS on immutable state or `ConcurrentHashMap.compute` |
| System-wide limit across multiple servers | Shared state | Never exceed quota even across multiple processes | Transaction/atomic mechanism at shared store |
| Plot error/success charts | Independent metrics | Counters may be observed at different instants | `LongAdder` works if not used for admission |

### 1.1. Distinguishing "exact after updates stop" from "instantaneous snapshot"

`LongAdder.sum()` returns the exact sum when **there are no concurrent updates**; for example, after `Future.get()` waits for all workers to finish and no other thread increments or resets, the result matches the total `increment()` calls performed. That **does not contradict** the Javadoc warning: when `sum()` runs **concurrently** with updates, it **does not create an atomic snapshot**, and some updates happening during summation may not be reflected.

Using `LongAdder` to measure event counts **does not lose increments** merely because multiple threads increment it, yet an in-progress `sum` read is not strong enough to act as a decision gate like "exactly one slot left".

### 1.2. Read atomicity alone is not enough

Compare:

```java
if (accepted.get() < limit) {
    accepted.incrementAndGet();
}
```

This is a **counterexample placed inside a method** with `accepted` of type `AtomicLong` and `limit` as a positive number. `get` is atomic and `incrementAndGet` is atomic **individually**, yet the combined **check-then-increment is not atomic**. Two threads can both read 99, both increment, and produce 101. Replacing `LongAdder` with `AtomicLong` **is only correct if you change the algorithm**, not just the class name.

## 2. What is LongAdder and why does it fit statistics?

`LongAdder` maintains a `long` sum across one or more internal variables. When many threads contend, the implementation can distribute updates to reduce contention. According to the Javadoc, it is usually preferable to `AtomicLong` for very frequently updated statistics/counters, **not** for fine-grained synchronization control.

Common APIs:

```java
LongAdder requests = new LongAdder();

requests.increment(); // +1
requests.add(5);      // +5
requests.decrement(); // -1

long observed = requests.sum();
```

This is **code inside a method**, importing `java.util.concurrent.atomic.LongAdder`. If there are no concurrent updates, `observed` after those three operations is 5. `increment()` and `decrement()` are shorthands for `add(1)` and `add(-1)`.

**The Javadoc states explicitly:** The result of `sum()` **is not an atomic snapshot**. If other threads are incrementing or decrementing, changes made while the sum is being computed may not be included in the result.

### 2.1. `LongAdder.sum()` is not a stronger version of `AtomicLong.get()`

`AtomicLong.get()` reads **one atomic variable**, carrying the memory/linearization guarantees of an atomic read by contract. `LongAdder.sum()` must combine contributions from its accumulation structure, lacking a single atomic snapshot point ensuring all updates see the same instant.

Therefore:

- `LongAdder`: great for request counts, error counts, byte totals, and "hot" events/metrics.
- `AtomicLong`: better suited when **reading, checking a condition, and updating must be coordinated** via CAS or atomic update methods.
- `Semaphore`: suited when the constraint is the number of **currently active tasks/connections**, with an acquire–release permit lifecycle.
- A check spanning multiple counters/keys: neither `AtomicLong` nor `Semaphore` alone suffices for **multi-variable transactions**.

There is no absolute speed claim that `LongAdder` is always faster on every load. Under low contention, performance can be similar; use real benchmarks/profilers to pick the structure.

### 2.2. Is `LongAdder.longValue()` more accurate than `sum()`?

No. The Javadoc states `longValue()` is equivalent to `sum()`. Casting `LongAdder` to `Number` and calling `longValue()` **does not turn the sum into an atomic snapshot**.

### 2.3. Problems with `sumThenReset()` and `reset()`

`LongAdder.reset()` and `sumThenReset()` are useful for certain statistics at **quiescent points**, i.e., when you are certain no thread is updating. When updates happen concurrently, `reset` and `sumThenReset` can split or skew statistical results in ways unsuitable for exact accounting.

Thus never write:

```java
if (adder.sumThenReset() < quota) {
    // Grant permission to use resource...
}
```

This is a **counterexample**, not a safe quota counter. Resetting accumulation cells does not form a "read quota and grant slot" transaction with all other threads.

## 3. A reproducible bug: two threads both read 0 and both get admitted

Suppose the business requirement is: **limit = 1**. A programmer writes:

```java
if (used.sum() < 1) {
    used.increment();
    // Allow request execution.
}
```

This is **incorrect illustrative code**. Two threads can both observe a sum of 0, both decide to proceed, and each increment by one. The total reaches 2 even though the limit is 1.

**Note:** The bug is not merely because `LongAdder.sum` is not an atomic snapshot. **Even `AtomicLong.get` followed by `incrementAndGet`** has the exact same race if the check and increment are two separate operations.

### 3.1. Runnable Java 17+: intentionally triggering the race without Thread.sleep

Create the file **`NaiveLimitRaceDemo.java`**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.LongAdder;

public class NaiveLimitRaceDemo {
    static boolean incorrectlyAdmit(
            LongAdder used,
            int limit,
            CountDownLatch bothRead,
            CountDownLatch release
    ) throws InterruptedException {
        long seen = used.sum();
        bothRead.countDown();
        release.await();

        if (seen >= limit) {
            return false;
        }
        used.increment();
        return true;
    }

    public static void main(String[] args) throws Exception {
        LongAdder used = new LongAdder();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<Boolean> first = pool.submit(
                    () -> incorrectlyAdmit(
                            used, 1, bothRead, release));
            Future<Boolean> second = pool.submit(
                    () -> incorrectlyAdmit(
                            used, 1, bothRead, release));

            bothRead.await();
            release.countDown();

            int admitted = (first.get() ? 1 : 0)
                    + (second.get() ? 1 : 0);

            System.out.println("Limit: 1");
            System.out.println("Admitted: " + admitted);
            System.out.println("Count: " + used.sum());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

Compile/run:

```bash
javac --release 17 NaiveLimitRaceDemo.java
java NaiveLimitRaceDemo
```

**Stdout (bug intentionally reproduced):**

```text
Limit: 1
Admitted: 2
Count: 2
```

### 3.2. Why is this test deterministic?

1. Both workers are submitted to a **two-thread** pool.
2. Each worker **reads** `used.sum()` first, then decrements `bothRead`.
3. Both workers must **wait on `release.await()`** before incrementing. The main thread opens the latch only after **both have finished reading**.
4. Because nobody incremented before the latch opened, both hold local `seen == 0`.
5. Both satisfy `seen < limit` and both call `increment()`. Once both `Future.get()` calls complete, `sum() == 2`.
6. The test makes no guesses about thread scheduling and does not rely on `Thread.sleep`. It proves a **valid interleaving violates the requirement**, so the check-then-act algorithm is unsafe.

To prevent misunderstanding, the method is named `incorrectlyAdmit` and stdout explicitly shows the limit violation. **Do not use this logic in production.**

## 4. AtomicLong + compareAndSet: admit and update at one atomic point

When you need to grant at most N **cumulative slots within a single process** without releasing quota, `AtomicLong` with a **compare-and-set (CAS)** loop expresses the condition and update in one operation:

```java
static boolean tryAccept(AtomicLong accepted, long limit) {
    if (limit <= 0) {
        throw new IllegalArgumentException(
                "limit must be positive");
    }

    for (;;) {
        long current = accepted.get();

        if (current >= limit) {
            return false;
        }

        if (accepted.compareAndSet(current, current + 1)) {
            return true;
        }

        // Another thread changed the count: re-read and retry.
    }
}
```

This is a **method inside a class**, requiring `import java.util.concurrent.atomic.AtomicLong`. The `accepted` variable must start at a **non-negative** value and all updates to the quota counter must follow the same protocol; `limit` is a valid positive number held constant during this flow.

### 4.1. What exactly is atomic?

`compareAndSet(expected, update)` replaces the value only if the current value still equals `expected`. With `limit = 1`:

- Threads A and B both read 0.
- A succeeds with `CAS(0,1)`: **permission granted**.
- B fails `CAS(0,1)` because state is already 1: **not** granted.
- B re-reads 1, sees `limit` is reached, and returns `false`.

Each call returns `true` only **after CAS succeeds**. Deciding availability and incrementing the counter happen together. Two threads cannot both succeed at CAS from **the same single old value**.

### 4.2. The CAS loop may retry; do not perform side effects inside the loop

Under contention, a `compareAndSet` attempt can fail. This is not a system error; it is a signal to re-read and decide from the new state. **Never send emails, write to DB, charge money, or create orders** before knowing CAS succeeded. Performing side effects on each loop iteration can cause retries to repeat actions.

Once CAS succeeds, if the subsequent business action can fail (e.g., payment/DB write), you need compensation, timeouts, and idempotency policies. `AtomicLong` only protects the in-memory counter; it **does not** form a transaction with external effects.

### 4.3. Account for overflow

`AtomicLong.incrementAndGet()` and standard `long` addition **do not automatically reject overflow**. In the snippet above, if `limit` is a positive number not exceeding `Long.MAX_VALUE`, `current` is non-negative, and the `current >= limit` branch rejects before adding at the limit, then `current + 1` will not exceed `Long.MAX_VALUE`. However, if other threads can set the counter negative, reset without coordination, or change `limit` arbitrarily, this invariant no longer holds.

Validate initial values, `limit`, and **the set of APIs permitted to mutate the same counter**. Use `Math.addExact` when business logic must detect overflow for general additions outside this unit-quota pattern.

## 5. Runnable Java 17+: 4,000 requests competing for 1,000 slots

Create the file **`AtomicQuotaDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

public class AtomicQuotaDemo {
    static boolean tryAccept(AtomicLong accepted, long limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException(
                    "limit must be positive");
        }

        for (;;) {
            long current = accepted.get();
            if (current >= limit) {
                return false;
            }
            if (accepted.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        final int workers = 8;
        final int requestsPerWorker = 500;
        final long limit = 1_000;

        AtomicLong accepted = new AtomicLong();
        LongAdder attempts = new LongAdder();
        LongAdder rejected = new LongAdder();

        ExecutorService pool =
                Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int w = 0; w < workers; w++) {
                futures.add(pool.submit(() -> {
                    start.await();

                    for (int i = 0; i < requestsPerWorker; i++) {
                        attempts.increment();

                        if (!tryAccept(accepted, limit)) {
                            rejected.increment();
                        }
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : futures) {
                task.get();
            }

            System.out.println("Attempted: " + attempts.sum());
            System.out.println("Accepted: " + accepted.get());
            System.out.println("Rejected: " + rejected.sum());
            System.out.println("Limit respected: "
                    + (accepted.get() <= limit));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 AtomicQuotaDemo.java
java AtomicQuotaDemo
```

**Stdout:**

```text
Attempted: 4000
Accepted: 1000
Rejected: 3000
Limit respected: true
```

**Reading the results properly:**

- `accepted` is the **decision variable**; `compareAndSet` ensures each admitted request increments by exactly 1.
- `attempts` and `rejected` are **statistical counters**; they never participate in the admission condition.
- 8 × 500 = 4,000 attempts. Since each attempt is admitted only below 1,000, the outcome is 1,000 accepted and 3,000 rejected.
- `main` calls `attempts.sum()` and `rejected.sum()` only after `Future.get()` on all workers, when no updates remain, so the final figures are exact.
- `Future.get` propagates worker exceptions to `main`; if a worker fails, the program does not print a false success report.
- `shutdownNow` in `finally` merely cleans up the demo pool; in a real application choose `shutdown`, `awaitTermination`, and an orderly request-drain policy.

**Limitation:** This pattern does not automatically extend to a multi-JVM cluster or a counter reset concurrently with active requests. Every admitting thread must share **the exact same `AtomicLong` in the same process**, without overwriting state through another path.

## 6. `getAndUpdate`: shorter than a manual CAS loop

`AtomicInteger.getAndUpdate` / `AtomicLong.getAndUpdate` accepts an update function and returns the **old value** at the atomic update point. For quota:

```java
static boolean tryAccept(AtomicInteger used, int limit) {
    int previous = used.getAndUpdate(
            value -> value < limit ? value + 1 : value);
    return previous < limit;
}
```

This is an **illustrative method in a class**, importing `AtomicInteger`. If `used=2`, `limit=3`: the function changes 2 to 3 and returns `previous=2`, so the decision is `true`. If `used=3`: the function keeps 3 and returns `previous=3`, so `false`.

**Why is returning `previous` crucial?** `updateAndGet` returns the **new value**. With an update that saturates at `limit`, the new result equals `limit` in **both** the case of just taking the last slot and the case of being rejected—insufficient to tell whether this call was actually admitted. `getAndUpdate` returns the prior value, distinguishing the two cases.

### 6.1. The getAndUpdate callback must be pure

The Javadoc explicitly states the update function may be **re-invoked** when internal CAS fails due to contention. Hence the callback:

```java
value -> value < limit ? value + 1 : value
```

must be side-effect-free. Do not increment metrics, write to DB, or send messages **inside the lambda** assuming it executes once. If you need to record an "accepted" statistic, do so **after the method returns** and decides `true`, or include the event inside a controlled business transaction.

### 6.2. Runnable Java 17+: getAndUpdate for decision-making

Create the file **`AtomicUpdateDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public class AtomicUpdateDemo {
    static boolean tryAccept(AtomicInteger used, int limit) {
        int previous = used.getAndUpdate(
                value -> value < limit ? value + 1 : value);
        return previous < limit;
    }

    public static void main(String[] args) throws Exception {
        final int limit = 3;
        AtomicInteger used = new AtomicInteger();
        LongAdder acceptedStats = new LongAdder();

        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < 8; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();

                    if (tryAccept(used, limit)) {
                        acceptedStats.increment();
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }

            System.out.println("Accepted: "
                    + acceptedStats.sum());
            System.out.println("Used: " + used.get());
            System.out.println("Rejected: "
                    + (8 - acceptedStats.sum()));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 AtomicUpdateDemo.java
java AtomicUpdateDemo
```

**Stdout:**

```text
Accepted: 3
Used: 3
Rejected: 5
```

At decision time, `used` is the atomic quota state; `acceptedStats` is purely monitoring data, read only after all requests complete. The callback saturates at the limit and returns the **old value**, preventing over-admission.

**Public API note:** In production methods, validate `limit > 0` and initial state `used >= 0`; the demo uses constant `limit = 3` and a fresh counter at `0`. If other code can `set`/`decrement` the same counter outside a unified protocol, quota guarantees can break even if this method is valid on its own.

## 7. Controlling concurrent active work: Semaphore fits better than an event counter

"Allow at most three tasks **executing concurrently**" differs from "issue only three slots **over the application's lifetime**".

A monotonically increasing `AtomicLong` suits a cumulative quota. However, for **finite returnable resources** (connections, processing slots, open file handles), `Semaphore` expresses acquiring a permit upon entry and releasing it upon exit.

```java
Semaphore permits = new Semaphore(3);

permits.acquire();
try {
    performWork();
} finally {
    permits.release();
}
```

This is an **illustrative pattern inside a method**, where `performWork` is undeclared; import `java.util.concurrent.Semaphore`. `acquire()` can block until a permit becomes available. `tryAcquire()` can reject immediately; timed overloads can wait with a timeout.

**Do not use `LongAdder.sum() < 3` to gate entry into a restricted section and then increment/decrement a counter**. Two threads can both see one slot left just like the quota bug earlier. Moreover, under exceptions, forgetting to decrement a counter easily leaves state stuck; `Semaphore` with `finally` makes permit ownership boundaries clear.

### 7.1. Why must release be in finally?

If a task acquires a permit, then an HTTP call or JDBC query throws an exception without releasing, available permits are permanently leaked until the application restarts. Also avoid calling `release()` if **`acquire` did not succeed**, because `Semaphore` does not track per-thread "permit ownership"; extra releases inflate permit counts beyond the intended cap.

Proper pattern:

```java
boolean acquired = permits.tryAcquire();

if (!acquired) {
    // Reject or return overload response.
} else {
    try {
        performWork();
    } finally {
        permits.release();
    }
}
```

This is an illustrative snippet. If `acquire()` throws `InterruptedException` before obtaining a permit, do not call `release()` as if a permit had been acquired.

### 7.2. Semaphore is not a historical count of issued transactions

Permits are **returned** when a task ends, so `Semaphore` enforces a concurrency limit rather than a permanent total quota. When you need "at most 100 orders in the campaign", use an exact counter or persisted quota mechanism, **not** a 100-permit `Semaphore` released after every order.

When you need to limit both **active concurrency** and **total quota**, you may need both a `Semaphore` and a quota counter/transaction. Both mechanisms must coordinate with explicit refund policies: if quota is exhausted, release the permit; if quota was reserved and the task failed, decide whether and how to refund the slot consistently.

## 8. Runnable Java 17+: at most three tasks holding permits concurrently

Create the file **`SemaphoreCapacityDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;

public class SemaphoreCapacityDemo {
    public static void main(String[] args) throws Exception {
        final int limit = 3;

        Semaphore permits = new Semaphore(limit);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();
        AtomicInteger completed = new AtomicInteger();

        CountDownLatch reachedLimit = new CountDownLatch(limit);
        CountDownLatch release = new CountDownLatch(1);

        ExecutorService pool = Executors.newFixedThreadPool(8);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < 8; i++) {
                futures.add(pool.submit(() -> {
                    permits.acquire();

                    try {
                        int now = active.incrementAndGet();
                        maxActive.accumulateAndGet(now, Math::max);
                        reachedLimit.countDown();

                        // Hold the first three tasks inside the guarded region.
                        release.await();
                        completed.incrementAndGet();
                    } finally {
                        active.decrementAndGet();
                        permits.release();
                    }
                    return null;
                }));
            }

            reachedLimit.await();
            System.out.println("Active before release: "
                    + active.get());
            release.countDown();

            for (Future<?> future : futures) {
                future.get();
            }

            System.out.println("Peak active: "
                    + maxActive.get());
            System.out.println("Completed: "
                    + completed.get());
            System.out.println("Active after finish: "
                    + active.get());
            System.out.println("Permits restored: "
                    + permits.availablePermits());
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 SemaphoreCapacityDemo.java
java SemaphoreCapacityDemo
```

**Stdout:**

```text
Active before release: 3
Peak active: 3
Completed: 8
Active after finish: 0
Permits restored: 3
```

**Determinism:**

1. The pool has eight workers, yet `Semaphore` issues only **three permits**.
2. The first three tasks increment `active`, update `maxActive`, and wait on `release`, guaranteeing "Active before release" prints `3`.
3. The remaining tasks must wait until permits are returned; at all times `maxActive <= 3`.
4. `finally` decrements the measurement variable `active` and then releases the permit. After `Future.get()` on all workers, completed tasks = 8, `active = 0`, and permits are restored to 3.
5. `active` and `maxActive` are **observation variables for verification**, not what gates tasks past the control boundary. **Semaphore is the control mechanism.**
6. In real code using `tryAcquire`, you can return an overload response instead of waiting. If using fair permits, read the contracts of `tryAcquire` overloads: not every overload honors fairness in the same way.

Do not turn this test into a performance benchmark for `Semaphore`. It only verifies **the invariant that concurrent owners never exceed `limit`** in a controlled scenario.

## 9. LongAccumulator, DoubleAdder, and DoubleAccumulator: also on the statistics side

The "Accumulators" group is not just `LongAdder`:

| Type | Update operation | Read method | Appropriate scope |
| --- | --- | --- | --- |
| `LongAdder` | `add` / `increment` | `sum()` | Multi-threaded counters/statistics |
| `DoubleAdder` | `add(double)` | `sum()` | Floating-point statistics, measurement sums |
| `LongAccumulator` | `accumulate(long)` with combining function | `get()` | `long` max/min/aggregates |
| `DoubleAccumulator` | `accumulate(double)` with combining function | `get()` | Floating-point max/min/aggregates |
| `AtomicLong` | `compareAndSet`, `getAndUpdate`, `addAndGet` | `get()` | Need atomic operations on **one state** |
| `AtomicReference<T>` | `compareAndSet` on reference | `get()` | Updating an immutable value holding multiple fields |
| `Semaphore` | `acquire`/`tryAcquire`/`release` | `availablePermits()` mainly observational | Controlling count of **currently held** slots |

### 9.1. LongAccumulator.get is also not an atomic snapshot

`LongAccumulator` accumulates via its configured function, for example:

```java
LongAccumulator peak =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

peak.accumulate(5);
peak.accumulate(8);
peak.accumulate(2);

long max = peak.get(); // 8, when there are no concurrent updates
```

This is a snippet inside a method, importing `java.util.concurrent.atomic.LongAccumulator`. `get()` is not an atomic snapshot while multiple threads call `accumulate()`. If you try to enforce a rule "accept only while max has not crossed a threshold", reading `get` and then acting is likewise unsafe.

The Javadoc requires the accumulator function to be **side-effect-free** because it may be reapplied under contention; for predictable results when accumulation order varies, use an **associative and commutative** function with an appropriate identity. `Long::max` uses identity `Long.MIN_VALUE`.

### 9.2. DoubleAdder and numerical precision

`DoubleAdder.sum()` is also not an atomic snapshot during ongoing updates. Furthermore, floating-point addition can depend on addition order due to IEEE 754 rounding. When thread interleaving changes, the `double` result of a measurement sum can vary by tiny amounts.

**Do not use `DoubleAdder` as a monetary ledger or exact financial quota.** For monetary values requiring exactness, use smallest integer currency units in `long` with overflow guards, `BigDecimal` with proper synchronization/transactions, or domain DB transactions. Immutable `BigDecimal` itself **does not make read-check-update on a shared reference atomic**; CAS/locks or proper transactions are still required.

### 9.3. Resetting statistics amid updates

`LongAccumulator.reset` and `getThenReset` share the same limitations as `LongAdder.reset` and `sumThenReset`: concurrent updates can cause results not to form an exact event boundary. Use `reset` when you know no writers are running, or use an appropriate time-window/epoch metric model.

**Group conclusion:** They **reduce contention when accumulating statistics**, and are not admission primitives for "allow only one more request" decisions.

## 10. Runnable Java 17+: measuring LongAdder, DoubleAdder, and LongAccumulator

Create the file **`TelemetryAccumulatorDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.DoubleAdder;
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

public class TelemetryAccumulatorDemo {
    public static void main(String[] args) throws Exception {
        LongAdder requests = new LongAdder();
        DoubleAdder latency = new DoubleAdder();
        LongAccumulator peak =
                new LongAccumulator(Long::max, Long.MIN_VALUE);

        ExecutorService pool = Executors.newFixedThreadPool(4);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int t = 0; t < 4; t++) {
                futures.add(pool.submit(() -> {
                    for (int i = 0; i < 2_500; i++) {
                        requests.increment();
                        latency.add(0.5);
                        peak.accumulate(i % 17);
                    }
                    return null;
                }));
            }

            for (Future<?> future : futures) {
                future.get();
            }

            System.out.println("Requests: "
                    + requests.sum());
            System.out.println("Total latency units: "
                    + latency.sum());
            System.out.println("Peak sample: "
                    + peak.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 TelemetryAccumulatorDemo.java
java TelemetryAccumulatorDemo
```

**Stdout:**

```text
Requests: 10000
Total latency units: 5000.0
Peak sample: 16
```

**Reading the output:**

- There are 4 × 2,500 = 10,000 events; after `Future.get` completes, `LongAdder.sum()` returns 10,000.
- Adding `0.5` exactly 10,000 times yields `5000.0`; `0.5` is exact in binary floating-point, so no rounding differences arise in this demo data.
- `i % 17` produces values from 0 to 16, so the peak value is 16.
- Update scheduling order **is not relied upon** in stdout; final reads happen after all four workers finish.
- Do not infer from this demo that `DoubleAdder` guarantees order-independent results for all floating-point sums, or that `get()` can be used amid concurrent updates to make admission decisions.

In a dashboard application, you can observe `sum` periodically and label metrics as **sampled** figures rather than transactions. If the product must bill accurately per request, use dedicated state and transactions.

## 11. Multi-field state: one AtomicLong is insufficient if a condition spans both

A quota sometimes involves multiple coupled variables: `available` and `reserved`—remaining slots and held slots. If you use two `AtomicInteger`s and update them one by one:

```java
if (available.get() > 0) {
    available.decrementAndGet();
    reserved.incrementAndGet();
}
```

This is a **counterexample**. Not only does the check-then-act on `available` have a race: two updates **on two separate `AtomicInteger`s** do not form a transaction preserving `available + reserved == initialTotal` at every read point.

A valid way for **single-process state** is storing **immutable** state inside an `AtomicReference` and CAS-swapping **the entire reference**:

```java
record Stock(int available, int reserved) {}

AtomicReference<Stock> state =
        new AtomicReference<>(new Stock(3, 0));
```

On each reservation, read old `Stock`, compute new `Stock`, and CAS the reference. If another thread wins first, loop from the new state. Thus, `available` and `reserved` are **published together** in an immutable value.

### 11.1. Do not mutate the old object

`AtomicReference<MutableStock>` combined with `old.available--` **is insufficient**. CAS only compares/swaps the **reference**, without protecting fields inside the object mutated outside the protocol.

Use `record Stock` with primitive (immutable) components, allocate `new Stock(...)` on each attempt, and never modify the old object. If the value holds mutable lists/maps, use defensive copying or truly immutable state structures.

## 12. Java 17+: preserving available + reserved invariant with AtomicReference

Create the file **`AtomicStateDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;

public class AtomicStateDemo {
    record Stock(int available, int reserved) {}

    static boolean reserve(AtomicReference<Stock> slot) {
        for (;;) {
            Stock old = slot.get();

            if (old.available() == 0) {
                return false;
            }

            Stock next = new Stock(
                    old.available() - 1,
                    old.reserved() + 1);

            if (slot.compareAndSet(old, next)) {
                return true;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        AtomicReference<Stock> slot =
                new AtomicReference<>(new Stock(3, 0));
        LongAdder successful = new LongAdder();

        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < 8; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();
                    if (reserve(slot)) {
                        successful.increment();
                    }
                    return null;
                }));
            }

            start.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }

            Stock end = slot.get();
            System.out.println("Successful reservations: "
                    + successful.sum());
            System.out.println("Available: "
                    + end.available());
            System.out.println("Reserved: "
                    + end.reserved());
            System.out.println("Invariant: "
                    + (end.available() + end.reserved() == 3));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
```

Run:

```bash
javac --release 17 AtomicStateDemo.java
java AtomicStateDemo
```

**Stdout:**

```text
Successful reservations: 3
Available: 0
Reserved: 3
Invariant: true
```

**Explanation:** Eight threads compete for three slots. Only three CAS operations succeed in replacing a state with `available > 0`; the final state always preserves `available=0`, `reserved=3`. The `successful` statistic is incremented **after the decision** and read only once all threads finish; it is not the variable used to check stock availability.

**Very important limitation:** This is atomic state inside **a single JVM** with a shared `AtomicReference`. It does not replace database transactions or distributed locks if multiple servers write inventory to a database simultaneously. When persisting orders and deducting stock concurrently, protect invariants in the shared data store, not solely in one application instance's memory.

### 12.1. The ABA problem and resetting state

A reference CAS checks **the same object reference**, not the history of every intermediate state visited. If another thread changes state `A→B→A` reusing the exact same reference, general algorithms can hit the ABA problem. In this small one-way consumption demo allocating **a new `record` every time**, that is not a flaw in the illustrative algorithm.

In systems supporting **cancellation/refunds/resets**, add a version or use an immutable state object carrying a version so CAS decides per generation, ensuring stale requests cannot accidentally alter a new cycle's quota. Do not simply call `AtomicLong.set(0)` while old requests are still in flight and expect the new window's cap to hold.

## 13. Per-key counters: ConcurrentHashMap.computeIfAbsent is initialization, not the whole transaction

You can maintain an atomic counter per tenant/key:

```java
ConcurrentHashMap<String, AtomicInteger> perTenant =
        new ConcurrentHashMap<>();

AtomicInteger counter = perTenant.computeIfAbsent(
        tenantId, key -> new AtomicInteger());

boolean granted = tryAccept(counter, tenantLimit);
```

This is **code inside a method**: `tenantId`, `tenantLimit`, and `tryAccept` are application parameters/helpers. `computeIfAbsent` guarantees **atomic mapping initialization per key** per `ConcurrentHashMap`'s contract; `tryAccept` must still run CAS on the `AtomicInteger` to grant slots.

If the `AtomicInteger` stays fixed in the map and all operations use the same instance/limit, this can enforce a **per-key quota within one JVM**. However, consider:

1. If one thread holds `counter` while another calls `perTenant.remove(tenantId)`, the first thread can update a **counter detached from the map**. A newly created counter for the same tenant starts at 0 and can cause over-admission.
2. If multiple tenants share **a global limit**, checking each per-key counter separately does not enforce the system-wide total.
3. If a tenant's limit changes mid-flight, limit state must carry a version or follow a synchronized update policy.
4. If multiple pods have separate maps, there is no shared counter; global quotas cannot be enforced with local `ConcurrentHashMap`s.

Never replace the `AtomicInteger` value with a `LongAdder` and call `adder.sum()` inside the quota condition: that brings back the check-then-act race.

### 13.1. When per-key atomicity is needed for a complex value

`ConcurrentHashMap.compute(key, (k, old) -> newState)` can atomically update **one key's mapping** under `ConcurrentHashMap`'s contract when the callback is short and does not modify the map itself. This suits per-key state holding quota and version. Still, request decision handling must be designed cleanly: do not perform external side effects inside the callback expecting the callback/transaction to roll back automatically.

When logic spans multiple keys, use appropriate transactions or coordination. Calling `compute` on key A and then `compute` on key B **does not form a two-key transaction**.

## 14. Exact enforcement across multiple processes: move decisions to shared state

`AtomicLong` and `Semaphore` protect only threads sharing **the same object inside the same JVM**. When an application runs across multiple instances or Kubernetes pods, each process has a local counter; two pods will both see one slot remaining if they only read their own counters.

Approaches **at shared storage**:

- **Database transaction:** read/check/update quota inside a transaction with appropriate isolation/locking, or use a conditional `UPDATE` checking the affected row count.
- **Optimistic concurrency/versioning:** update only if the version still matches; on failure, re-read and decide from the fresh state.
- **Distributed atomic operation:** if storing quota in a key-value store with contracted atomic primitives/scripting, use those primitives. Separate increment-then-read/refund commands **do not automatically form a transaction**.
- **Identified reservations and idempotency:** a request may retry after a timeout; prevent each retry from granting an extra slot for the same action.
- **Unique constraints/transactions on business data:** when the goal is booked seats or inventory, the condition and booking record should be protected in the same data source, not merely by a request-counting metric on app servers.

Conceptual conditional SQL example (depends on RDBMS/driver, **not standalone runnable Java**):

```sql
UPDATE quotas
SET used = used + 1
WHERE quota_id = ?
  AND used < quota_limit;
```

Then check the **affected row count**: one row means the slot may have been granted by that update; zero rows means quota is exhausted or the ID does not exist, to be handled as required. Concurrency guarantees of this approach depend on RDBMS, transaction/isolation, data types, and quota storage design; when bookings/ledgers also exist, ensure related operations sit inside an appropriate transaction boundary.

### 14.1. Do not treat metrics as the source of truth

Suppose an app pushes a local `LongAdder` to Prometheus/a metrics backend every few seconds. Metrics have lag, sampling, topology changes, restarts, or missed scrapes. They **cannot** be the sole source of truth for "exactly one slot left" across a cluster.

Metrics are for **observation**; admission state/transactions are for **decisions**. You can export granted counts from the source of truth to metrics afterward, but never assume metrics are linearizable.

### 14.2. Distinguish eventual consistency from strict bounds

Some products intentionally accept approximate limits: for instance, soft rate limiting to shed load during traffic spikes where overshooting by 1–2% for a few seconds is acceptable. There, observational counters or approximate distributed token buckets can work well. However, if the requirement is **never oversell a single ticket**, **never allow more than N sessions**, or **never exceed an authorized budget**, you must design a **strict invariant** rather than choosing an approximate approach for simplicity.

Spell out in requirements: "hard cap" vs. "soft cap", scope by user/tenant/global, time-based vs. concurrency-based, and how the system behaves when the backend is unavailable.

## 15. Reading multiple separate atomic variables does not form a consistent snapshot

Suppose an application has:

```java
AtomicLong accepted = new AtomicLong();
AtomicLong rejected = new AtomicLong();
AtomicLong attempts = new AtomicLong();
```

Each `get` has atomic semantics for **its own variable**, yet reading sequentially:

```java
long a = accepted.get();
long r = rejected.get();
long total = attempts.get();
```

**does not create an atomic snapshot across all three variables**. A thread may increment `attempts` and then decide `accepted`/`rejected`; sequential reads can observe an intermediate state **between** steps or from different points in time.

This may be completely acceptable on a dashboard. However, if an invariant such as `accepted + rejected == attempts` must hold at every read instant, design an aggregated state with an appropriately scoped snapshot/transaction mechanism, such as an immutable object published atomically via `AtomicReference` or checked at a quiescent point.

**Do not confuse:**
- One `AtomicLong`: atomic operations for **one variable**.
- Multiple `AtomicLong`s: individually atomic, **no group transaction**.
- `LongAdder`: thread-safe updates, yet `sum` is not an atomic snapshot.
- `LongAdder` + `if` + `increment`: no atomic admission.

## 16. Error-prone patterns in time-windowed resets and quotas

Limits such as "1,000 times per day" or "100 times per minute" involve more than a counter; they involve **time boundaries, refresh policies, and delayed requests**.

### 16.1. Resetting to 0 while requests are in flight

If a thread reads an old counter version, a scheduler calls `counter.set(0)`, and the old thread continues with CAS/increment, the algorithm can add an old request to the new cycle or admit using the stale limit. A bare `AtomicLong` does not represent window versions.

A clearer design uses state containing **`(windowId, used, limit)`** and atomically swaps the whole state (or persists in a transactional backend), while defining which window each request belongs to. Across multiple processes, state must be coordinated in a shared store.

### 16.2. Do not use LongAdder.sumThenReset for "accounting cutoffs"

`sumThenReset` is useful only when an application accepts its sampling/reset semantics and understands its limits under concurrent updates. It **does not** replace a strict quota window with atomic resets and versioning. Especially if requests are admitted using a racy `sum` snapshot while resetting concurrently, it is very hard to prove the cap is never exceeded.

### 16.3. Exact physical durations vs. calendar boundaries?

If the requirement is "per day in local time", days can change length across DST transitions, and boundaries must rely on a regional `ZoneId`. If the requirement is "in the last 24 hours" or a sliding window, that is a **different** algorithm from a fixed daily quota. Never just add `Thread.sleep(24h)` or reset at UTC midnight when the contract specifies a regional local day.

This does not make `LongAdder` better for admission; it highlights that **window definitions and transactions** are the core of quota design.

## 17. Side effects and retries: there must be a single decision boundary

Another issue beyond counters is **real-world actions**. Suppose an app succeeds at CAS and then calls a payment API. If the API times out, it is unknown whether the charge happened, and retries may occur.

- **`AtomicLong` CAS** only confirms a local in-memory slot was claimed. It does not roll back charges or bookings if the request fails later.
- If **refunding quota** when downstream reports failure, avoid refunding twice for the same request; use idempotency or tracked reservation states.
- If the backend succeeded yet the client missed the response, retries must recognize the request ID to avoid granting two slots.
- In multi-server apps, never rely on a local `AtomicLong` to decide a database-confirmed booking.

Never place side effects inside `AtomicLong.updateAndGet` or `AtomicReference.updateAndGet` callbacks: functions can be re-evaluated under contention. Likewise, `ConcurrentHashMap.compute` callbacks should stay short without recursive map updates or long blocking I/O.

**Mental model:** Separate "admission decision" (appropriately scoped atomic state), "side-effect execution" (idempotent/transactional), and "processed statistics" (`LongAdder`/metrics). The three may cooperate, yet never replace one another.

## 18. Testing concurrency properly

A single-threaded test:

```java
LongAdder adder = new LongAdder();

if (adder.sum() < 1) {
    adder.increment();
}

System.out.println(adder.sum()); // 1 in single-threaded run
```

does not prove a quota algorithm is safe; it shows only one favorable interleaving. Concurrency tests must exercise **at least two requests stepping across the one-slot-remaining boundary together**.

### 18.1. Which invariants should be asserted?

| Requirement | Invariant / assertion |
| --- | --- |
| Cumulative quota N | `accepted <= N` across all executions; no request marked accepted once quota is full |
| Final quota after 4,000 requests | `accepted == min(totalAttempts,N)` when each request tries once with no other errors |
| Statistical sum after writers stop | `attempts.sum() == actual increment count` |
| Concurrent active tasks N | `active <= N` throughout the entire test, not just at the end |
| Semaphore cleanup | After all tasks finish, `active == 0` and permits return to capacity |
| Multi-field value | `available >= 0`, `reserved >= 0`, `available + reserved == initial` per model |
| Reset/rotation | Old requests are not admitted into the new generation outside policy |
| Multi-process shared store | Hard limit holds when multiple instances update concurrently |
| Exceptions/timeouts | No leaked permits or lost/duplicated reservations |
| Metrics sampling | Reads during updates are not asserted as exact snapshots |

### 18.2. Use latches instead of sleep

`CountDownLatch` precisely sets up the moment two threads have both read before either updates—as in `NaiveLimitRaceDemo`. `Thread.sleep` gives no ordering guarantee and makes tests flaky.

Use `Future.get()` before reading final results:

- Waits for task completion.
- Propagates exceptions from workers.
- Establishes happens-before visibility so `main` observes completed updates.

After `Future.get` on every task and knowing no updates/resets remain, the `LongAdder` total is a **reliable final result**. If a background thread keeps incrementing, this conclusion does not apply.

### 18.3. Do not check only the final total when instantaneous oversell must be prevented

A system could temporarily let 101 requests through and decrement the counter back to 100 afterward. A post-test check sees 100, yet **an action beyond the cap already executed**. For hard caps, measure **how many requests were actually granted permission and executed**, along with point-in-time decision/permit invariants, not only a final post-rollback counter.

That is why `AtomicQuotaDemo` returns `true` only after CAS successfully increments state, and `SemaphoreCapacityDemo` guards the execution block with permits.

## 19. Common mistakes to avoid

1. **Using `LongAdder.sum() < limit` then `increment()` to grant permission:** the read is not an atomic snapshot, and check-then-act is not atomic.
2. **Replacing `LongAdder` with `AtomicLong` while keeping `if(get)<limit; increment`:** still races between the two atomic calls.
3. **Using `LongAccumulator.get()` as a quota condition:** `get` is not an atomic snapshot while accumulating.
4. **Using `DoubleAdder` as an exact monetary ledger:** floating-point rounding and non-atomic snapshots are unsuitable.
5. **Thinking `LongAdder` can lose increments due to contention:** its updates are thread-safe; the issue is concurrent reading, not losing updates.
6. **Reading `LongAdder.sum()` during writes and claiming it is an exact timeline point:** Javadoc does not guarantee a snapshot.
7. **Reading `sum()` after workers complete and still claiming it is "always approximate":** when no updates remain, the sum reflects all completed updates.
8. **Using `sumThenReset` to enforce strict quota cutoffs while writers still run:** reset is not a transaction with other requests.
9. **Assuming `LongAdder.longValue()` is more atomic than `sum()`:** the two methods are equivalent.
10. **Using `AtomicLong.getAndIncrement` without a quota condition:** increments atomically, yet still exceeds the cap if unchecked.
11. **Using `AtomicLong.getAndUpdate` with a side-effecting lambda:** the callback may be reapplied under contention.
12. **Using `updateAndGet` on a saturating function and concluding from the new value whether this call was admitted:** hitting `limit` could mean either taking the last slot or getting rejected.
13. **Returning `true` before CAS succeeds:** a retry may lose the slot, making the return value contradict state.
14. **Performing DB side effects inside a CAS loop:** each retry can create duplicate actions.
15. **Not checking counter overflow:** `AtomicLong` does not throw when an increment wraps `long`.
16. **Calling `Semaphore.release` without acquiring successfully:** extra releases inflate permits and break the cap.
17. **Forgetting `release` in `finally` after an error:** leaks permits and stalls the system.
18. **Using `Semaphore` for a lifetime quota while releasing after each request:** that limits concurrency, not total lifetime count.
19. **Treating `Semaphore.availablePermits()` + `if` + `acquire` as a transaction:** call `tryAcquire`/`acquire` directly.
20. **Reading three `AtomicLong`s and thinking you have an atomic snapshot of all three:** each variable is read separately.
21. **Mutating two independent mutable fields and thinking `AtomicReference` protects them:** reference CAS does not synchronize mutable objects.
22. **Constructing a new `record` state and forgetting CAS:** computing the new state does not publish it atomically.
23. **Using local counters to enforce limits across multiple pods:** each pod has isolated state, with no global limit.
24. **Using scraped/backend metrics as the booking source of truth:** metrics have lag, restarts, sampling, and no linearizability.
25. **Resetting an `AtomicLong` on a timer without window versioning:** stale requests can update the new quota.
26. **Treating per-key quotas as a map-wide quota:** capping the sum across keys requires another mechanism.
27. **Removing a `ConcurrentHashMap<K,AtomicInteger>` mapping while threads hold references:** updates can happen on a detached counter.
28. **Refunding permits twice on retry during rollback:** track ownership and idempotency.
29. **Judging "no oversell" solely by the final counter:** excess requests may have slipped through and been decremented later.
30. **Benchmarking with a single run and claiming `LongAdder` is always faster than `AtomicLong`:** depends on contention and workload.
31. **Forgetting process boundaries** when using `AtomicLong`, `AtomicReference`, `Semaphore`, or `ConcurrentHashMap`.
32. **Assuming `LongAccumulator` with any arbitrary function yields deterministic results:** requires suitable functions without side effects.
33. **Combining statistical counters and control state into one object and resetting it for dashboards:** resetting metrics can corrupt admission conditions.
34. **Putting multi-second network callbacks inside a per-key atomic update:** blocks other writers and makes execution time hard to control.
35. **Returning `Optional`/`Boolean` results detached from the atomic decision instant:** an "accepted" flag may no longer reflect real state.

## 20. Checklist for designing exact control conditions

Before finalizing a quota, rate-limit, inventory, or concurrency-cap feature:

- [ ] Is the requirement **statistics** or a **hard limit**?
- [ ] Is the limit **cumulative lifetime turns**, **concurrent active count**, **per-key**, **time-windowed**, or **cluster-wide**?
- [ ] Does the read value need to be an atomic snapshot, or is statistical sampling sufficient?
- [ ] Have you avoided `if (counter.sum()/get() < limit)` followed by a separate update?
- [ ] For an in-JVM hard cap, is there a CAS loop or a single atomic update returning the right outcome?
- [ ] Is the `getAndUpdate` / CAS callback **side-effect-free** and safe under retry?
- [ ] If capping concurrent tasks, are you using `Semaphore` with `acquire`/`release` inside proper boundaries?
- [ ] Have you avoided extra releases or missed releases on exceptions/interrupts?
- [ ] If multiple fields must stay consistent, is there a single CAS-updated immutable state or proper transaction?
- [ ] If multiple keys or processes participate, is the mechanism actually atomic at the **shared source of truth**?
- [ ] Are quota resets/windows handled via generations/versions/idempotency?
- [ ] Are `LongAdder` statistics separated from decision state, using `sum` purely for observation?
- [ ] Is it clear that `sumThenReset`/`getThenReset` are not transactions amid concurrent writes?
- [ ] Have overflow, changing limits, retried requests, and error cleanup been accounted for?
- [ ] Have you tested the one-slot-remaining race using latches rather than only sequential runs?
- [ ] Have you asserted both actual granted slots and peak concurrent tasks, not just the final counter?
- [ ] Are final statistical totals read only after all tasks finish via `Future.get()`?
- [ ] Are benchmarks/tuning kept separate when targeting throughput, without sacrificing business invariants for metric tricks?

## 21. Self-check questions

1. Does `LongAdder.sum()` guarantee an atomic snapshot while multiple threads call `increment()`?
2. If two threads both see `sum() == 9` with limit 10 and both increment, what can happen?
3. Does replacing `LongAdder` with `AtomicLong` while keeping `get` separate from `incrementAndGet` solve the race?
4. Why can `compareAndSet` issue the single last slot cleanly to two competing threads?
5. When CAS fails due to contention, what should the caller do? Should an email have been sent inside the loop before CAS succeeded?
6. Does `getAndUpdate` return the before or after value? Why is that useful for saturating quota decisions?
7. Why must a `getAndUpdate` lambda be pure?
8. Can `LongAdder.sum()` return an exact final total after all workers have completed `Future.get()`?
9. Is `LongAccumulator.get()` an atomic snapshot while `accumulate` is running?
10. Is `DoubleAdder` suitable for controlling maximum money exact to the smallest unit?
11. To cap blocking HTTP calls running concurrently inside one JVM at three, should you use `LongAdder` or `Semaphore`?
12. Why must `release()` sit inside `finally` and execute only after acquiring a permit?
13. Does `Semaphore` limit **concurrency** or **total lifetime invocations** if permits are always returned?
14. Do two `AtomicInteger`s for `available` and `reserved` form an atomic snapshot of both fields?
15. How does `AtomicReference<ImmutableState>` preserve an invariant across two fields?
16. Why does a quota counter inside one JVM fail to enforce a cluster-wide quota across multiple servers?
17. Can `LongAdder.sumThenReset()` replace a transactional time-window quota reset?
18. Why does a test checking "at most 100 slots granted at the end" not always prove overselling never occurred and rolled back?
19. If an application must grant two quotas A and B in the same transaction, does one CAS on each separate counter guarantee both succeed or fail together?
20. Should a metric and a business source-of-truth state be merged into one variable just because both are named `count`?

**Suggested answers:**
1. No; `sum` is not an atomic snapshot during updates.
2. Both may be admitted, increasing the total to 11.
3. No; check-then-act remains two separate operations.
4. Only one thread can succeed at CAS from the same `expected` value; the other re-reads and sees no slots left.
5. Re-read and retry against the new state; perform no side effects before CAS succeeds.
6. The old value, distinguishing just claiming the last slot from already being full.
7. The function can be re-invoked under contention.
8. Yes, if no writers/resets remain and all increments have completed.
9. No.
10. No; floating-point arithmetic and non-atomic snapshots do not suit strict financial accounting.
11. `Semaphore`.
12. To avoid leaking permits or corrupting permit counts upon exceptions.
13. Concurrency.
14. No.
15. CAS swaps the entire immutable value as a single state.
16. Separate JVMs do not share the same `AtomicLong`/`AtomicReference`.
17. Not while writers continue running.
18. It may have over-admitted and later decremented state; the real-world action already occurred.
19. No; an appropriate transaction/coordinator is required.
20. No; metrics are for observation, while state/transactions are for decisions.

**Conclusion:** `LongAdder`, `DoubleAdder`, and `Accumulator` classes are excellent tools for **concurrent statistics collection**, yet **their `sum`/`get` aggregations must never be used as exact control conditions**. When a hard quota is needed, combine checking and granting into one atomic decision via `AtomicLong`/`AtomicInteger.compareAndSet` or `getAndUpdate`; when capping active concurrent tasks, use `Semaphore` with proper permit management; when multiple fields participate, CAS an immutable state; when multiple processes and persisted business data participate, use transactions or atomic primitives in the shared store. Separate **observational metrics** from **admission state**, test dangerous interleavings, and define synchronization scope explicitly to avoid overselling, exceeding quotas, or triggering duplicate actions.

## Official documentation — still-applicable Java APIs

- `LongAdder` — contended statistics, `sum()` not an atomic snapshot, `sumThenReset()`, and usage with `ConcurrentHashMap`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- `DoubleAdder` — floating-point sums and read behavior under concurrent updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAdder.html
- `LongAccumulator` — accumulation function, identity, and `get()` limits: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html
- `DoubleAccumulator` — functional floating-point accumulation: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/DoubleAccumulator.html
- `AtomicLong` — `compareAndSet`, `getAndUpdate`, `incrementAndGet`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- `AtomicInteger` — integer limits and atomic updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html
- `AtomicReference` — CAS on object references: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html
- `Semaphore` — permits, `acquire`/`release`, and controlling concurrent task counts: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Semaphore.html
- `ConcurrentHashMap` — frequency maps, per-key atomicity, and limits of multi-key updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html
- `CountDownLatch` / `Future` — coordinating and awaiting tasks in concurrency unit tests: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html