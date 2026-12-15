# StampedLock — Falling Back to a Read Lock When Validation Fails (Java 8+)

## 1. Problem statement and key takeaway

A Java object stores fields **x** and **y** that must be observed as a consistent pair. Writers modify them under **StampedLock.writeLock()**, while readers want fast reads via **tryOptimisticRead()**. Optimistic reading does not hold a read lock: a writer can intervene between the two reads.

When **validate(optimisticStamp) returns false** or when `tryOptimisticRead` returns **0**, the optimistic read path has insufficient grounds to use the data. At that point you must:

1. Discard the unvalidated optimistic values.
2. Acquire a real **readLock()** (which may block waiting for a writer).
3. **Re-read all fields that must be consistent** while holding the read lock.
4. Release via **unlockRead(readStamp)** inside **finally**.
5. Only then compute, publish, or return the result.

The critical bug to avoid is **acquiring the read lock yet still using local variables read before acquiring the lock**. Locks have no retroactive effect, so they cannot make stale values consistent.

All APIs in this lesson remain in current Java SE; **StampedLock was introduced in Java 8** and is not a legacy API. The lesson includes a Java 17 program and a runnable example targeting Java 8 source.

## 2. Three modes of StampedLock and the meaning of a stamp

**java.util.concurrent.locks.StampedLock** supports:

| Mode | Entry method | Access | How to finish |
| --- | --- | --- | --- |
| Write lock | writeLock() | Exclusive; blocks other readers/writers trying to hold a lock | unlockWrite(writeStamp) |
| Read lock | readLock() | Shared with other readers, excludes writers | unlockRead(readStamp) |
| Optimistic read | tryOptimisticRead() | **Does not hold a real read lock** | validate(stamp); **no unlock** |

Lock-granting methods return a **long stamp** representing state and mode. A nonzero optimistic stamp only represents an observation baseline **that a writer can invalidate**; it does not mean the data is locked.

**tryOptimisticRead()** returns **0** if a write lock is currently held. **validate(0)** is always false. Given a nonzero optimistic stamp, **validate(stamp)** checks whether any writer acquired a write lock invalidating the stamp since the stamp was issued.

**Distinction:** a read stamp has acquired a real read lock; an optimistic stamp has not acquired any lock. Never call `unlockRead` on an optimistic stamp or on the value 0.

## 3. Standard recipe: optimistic read, validate, then fallback

This is an illustrative method belonging to a class with **int x, y** and **final StampedLock lock**:

~~~java
int readSum() {
    long optimistic = lock.tryOptimisticRead();
    int localX = 0;
    int localY = 0;

    if (optimistic != 0L) {
        localX = x;
        localY = y;
    }

    if (optimistic == 0L || !lock.validate(optimistic)) {
        long readStamp = lock.readLock();
        try {
            localX = x;
            localY = y;
        } finally {
            lock.unlockRead(readStamp);
        }
    }

    return localX + localY;
}
~~~

**Step-by-step:**

- Copy optimistic fields into locals only when the stamp is nonzero.
- Do not use locals for side effects prior to validation.
- Either stamp 0 or `validate` false enters the fallback.
- **readLock() may block**, but once acquired, writers using the same `StampedLock` cannot modify `x,y` while the reader holds the read lock.
- Re-read **both fields** under the read lock; never mix a new `x` with an old `y`.
- **finally** releases the lock even if the read logic throws an error.
- An optimistic stamp needs no unlock on the success branch.

**Normal read paths do not need an infinite retry loop.** After validation fails, switching straight to a read lock is a simple way to avoid busy-spinning under writer contention.

## 4. Timeline: why can a data pair become logically torn?

Suppose writers always set the pair satisfying **y = x × 10**:

~~~text
Reader                           Writer
------                           ------
stamp = tryOptimisticRead()
localX = x     // sees x=1
                                 writeLock()
                                 x = 2
                                 y = 20
                                 unlockWrite()
localY = y     // sees y=20
validate(stamp) == false
readStamp = readLock()
localX = x     // 2
localY = y     // 20
unlockRead(readStamp)
return (2,20)
~~~

If you skip validation or still return `(1,20)`, the reader can output a pair that was never published by any writer as a valid state.

Even if the writer **already unlocked** before `validate`, the optimistic stamp is still invalidated. `validate` does not just ask "is a writer currently holding the lock"; it checks whether a write acquisition occurred since the stamp was issued.

An optimistic read should be **short** to narrow the window in which a writer can intervene. Even when short, however, the fallback branch must still be correct.

## 5. Never use unvalidated optimistic data

Wrong pattern:

~~~java
long stamp = lock.tryOptimisticRead();
int a = x;
int b = y;

if (!lock.validate(stamp)) {
    long readStamp = lock.readLock();
    try {
        return a + b; // Wrong: still using stale locals.
    } finally {
        lock.unlockRead(readStamp);
    }
}
return a + b;
~~~

This is a snippet inside a class with `lock`, `x`, `y`.

The **correct pattern** re-assigns both `a` and `b` inside the read lock's critical section:

~~~java
if (!lock.validate(stamp)) {
    long readStamp = lock.readLock();
    try {
        a = x;
        b = y;
    } finally {
        lock.unlockRead(readStamp);
    }
}
return a + b;
~~~

Specifically avoid:

- Sending events or logging business values from optimistic locals before `validate`.
- Taking a state-changing branch based on unvalidated data.
- Using a racy reference read to traverse a mutable `ArrayList`/map being modified by a writer hoping `validate` will prevent exceptions.
- Re-reading only some fields and keeping the remaining optimistic fields.

**A false `validate` cannot undo prior side effects or exceptions.** The optimistic path should only read simple fields into local variables, and process values only after `validate`.

## 6. Why acquire `readLock` only after `validate` is false?

The optimistic path helps when writers are infrequent: a reader reads a few fields without waiting concurrently; when `validate` is true, the data can be used per contract.

When writers are present, retrying optimistic reads repeatedly can fail over and over. **readLock()** gives the reader explicit protection: reading while no writer can hold the write lock concurrently.

**Benefit:** avoids unbounded retry loops and makes it straightforward to keep multi-field data consistent with invariants.

**Trade-off:** `readLock` is a blocking lock; it promises no completion time. When a writer holds the lock for a long time, readers may have to wait. `StampedLock` also **makes no guarantee of reader/writer priority or fairness** according to a fixed schedule.

If tight deadlines are required, consider **tryReadLock(timeout,unit)** or **readLockInterruptibly()**, combined with an error/rejection policy when the lock cannot be acquired. Never return an invalid optimistic snapshot as a "time-saving" measure.

## 7. Case where `tryOptimisticRead()` returns 0

If a writer holds the write lock, `tryOptimisticRead` returns 0 and `validate(0L)` is false. It is best **not to attempt copying unprotected data** in that situation:

~~~java
long stamp = lock.tryOptimisticRead();
if (stamp == 0L) {
    long readStamp = lock.readLock();
    try {
        return x + y;
    } finally {
        lock.unlockRead(readStamp);
    }
}
~~~

This is an illustrative branch; when the stamp is nonzero, there must be a corresponding optimistic read + `validate` branch.

**validate(0L) is always false.** Do not "unlock" 0 because 0 does not represent an acquired lock. In the test program in Section 13, we intentionally call `tryOptimisticRead` while already holding the write lock to demonstrate the 0 return, and we **do not** call `readLock` again on the same thread holding the write lock.

## 8. Managing stamps and unlocking safely

| Stamp | Created by | Is it a real lock? | Appropriate unlock |
| --- | --- | --- | --- |
| optimistic | tryOptimisticRead | No | Do not unlock |
| readStamp | successful readLock/tryReadLock | Yes | unlockRead(readStamp) |
| writeStamp | successful writeLock/tryWriteLock | Yes | unlockWrite(writeStamp) |

Writer example:

~~~java
void set(int nextX, int nextY) {
    long writeStamp = lock.writeLock();
    try {
        x = nextX;
        y = nextY;
    } finally {
        lock.unlockWrite(writeStamp);
    }
}
~~~

**Use the exact stamp from the matching acquisition.** A stamp that does not match the mode/state can cause `unlockRead`/`unlockWrite` to throw **IllegalMonitorStateException**.

Never write a single `finally` block that always calls `unlockRead(stamp)` for both optimistic and read branches. On the optimistic branch, there is no read lock to return.

Name variables **optimisticStamp**, **readStamp**, and **writeStamp** where possible to eliminate confusion.

## 9. `tryConvertToReadLock`: when useful and when it fails

**tryConvertToReadLock(long stamp)** is a current API used to **attempt mode conversion** if the stamp still matches the lock:

- If the stamp holds a **write lock**, it can atomically downgrade write → read.
- If holding a **read lock**, it returns a valid read stamp.
- If it is a **still-valid optimistic stamp**, it can acquire a read lock without waiting if available.
- If the stamp is stale or conversion cannot be performed immediately, the result is **0**.

Therefore, when **validate(optimistic) is already false due to an intervening writer**, do not treat `tryConvertToReadLock` as a way to rescue the old stamp. It cannot turn stale optimistic data into valid data. With a mismatched stamp, the method returns 0.

~~~java
long optimistic = lock.tryOptimisticRead();
// Writer updates data before validation.
if (!lock.validate(optimistic)) {
    long readStamp = lock.readLock();
    try {
        // MUST re-read the data.
    } finally {
        lock.unlockRead(readStamp);
    }
}
~~~

If you intentionally use conversion, **check whether the result is nonzero**. When conversion succeeds, use the **new stamp** to unlock in the right mode; when it returns 0, no new lock was obtained and you must not call `unlockRead(0)`.

**Converting write → read** is a different downgrade problem and should not be confused with falling back from a failed optimistic read.

## 10. `StampedLock` is non-reentrant

**`StampedLock` does not support reentrancy the way `ReentrantLock`/`ReentrantReadWriteLock` do.** A method holding a write lock that calls another method attempting to acquire `readLock` or `writeLock` on the same `StampedLock` can cause self-deadlock.

Similarly, a method holding a read lock that invokes logic needing a write lock cannot simply wait on `writeLock()` while still holding the read lock and expect an upgrade.

If read → write conversion is needed, the **tryConvertToWriteLock** API exists with its own success conditions; if it fails, you must explicitly release the read stamp and acquire a new write lock, while re-checking invariants under the write lock.

**In the fallback taught here, do not upgrade locks.** We transition from an optimistic observation (unlocked) to a fresh read lock when validation is false, re-read, and release. Keeping the flow minimal makes correctness easier to prove.

## 11. Writers must obey the same `StampedLock`

A read lock protects only against **writers using the same `StampedLock` properly**. If a code path assigns `x` or `y` directly without holding the write lock, it can still modify data while a reader holds a read lock.

~~~java
void updateBoth(int nextX, int nextY) {
    long writeStamp = lock.writeLock();
    try {
        x = nextX;
        y = nextY;
    } finally {
        lock.unlockWrite(writeStamp);
    }
}
~~~

Readers must choose one of two paths:

- Hold the read lock across the entire reading of the fields.
- Or read optimistically **shortly and safely**, then validate successfully; otherwise fall back and **re-read** while holding the read lock.

**You cannot expect object A's lock to protect an invariant spanning data in object B with a different lock**, unless a higher-level synchronization protocol has been built.

If values belong to a mutable object graph, evaluate every dereference and operation: optimistic reading does not automatically make `ArrayList`, `HashMap`, or mutable objects safe for racy reads.

## 12. Java Memory Model and why `validate` matters

Oracle documentation describes that in optimistic reading, actions prior to the most recent write-mode unlock have an appropriate happens-before relationship with actions after `tryOptimisticRead` **if a subsequent `validate` returns true**. When validation is false, there is no consistent-snapshot guarantee for reads performed between `tryOptimisticRead` and `validate`.

This is not just a matter of "a version number changed"; it concerns **memory ordering and publication**.

Read locks have the synchronization effect of lock acquisition. Once the fallback acquires the read lock, the reader is entitled to read fields updated by writers under the same lock without another writer interleaving in between.

**Never replace `validate` with sleeping a few milliseconds, printing a timestamp, or checking an arbitrary flag**. Those tricks do not provide the exact memory visibility contract of `StampedLock`.

## 13. Complete Java 17 program: fast path, fallback, and contention

The program **StampedLockFallbackDemo.java** uses Java 17's **Snapshot** record. To test the fallback branch deterministically, the **testForcedInvalidation** method intentionally triggers a write between the optimistic copy and `validate`. This **is only a test hook**, not how production threads should be structured. The final part uses 1 writer and 3 readers truly running concurrently, checking the invariant **y = x × 10**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.StampedLock;

public class StampedLockFallbackDemo {
    record Snapshot(int x, int y, boolean fallback) {}

    static final class Point {
        private final StampedLock lock = new StampedLock();
        private int x;
        private int y;

        Point(int x, int y) {
            this.x = x;
            this.y = y;
        }

        void set(int nx, int ny) {
            long writeStamp = lock.writeLock();
            try {
                x = nx;
                y = ny;
            } finally {
                lock.unlockWrite(writeStamp);
            }
        }

        Snapshot readConsistently() {
            long optimistic = lock.tryOptimisticRead();
            int localX = 0;
            int localY = 0;
            if (optimistic != 0L) {
                localX = x;
                localY = y;
            }
            if (optimistic == 0L || !lock.validate(optimistic)) {
                long readStamp = lock.readLock();
                try {
                    localX = x;
                    localY = y;
                } finally {
                    lock.unlockRead(readStamp);
                }
                return new Snapshot(localX, localY, true);
            }
            return new Snapshot(localX, localY, false);
        }

        Snapshot testForcedInvalidation(int nx, int ny) {
            long stamp = lock.tryOptimisticRead();
            int localX = x;
            int localY = y;
            set(nx, ny);
            boolean stillValid = lock.validate(stamp);
            System.out.println("validate after intervening write: " + stillValid);
            if (!stillValid) {
                long readStamp = lock.readLock();
                try {
                    localX = x;
                    localY = y;
                } finally {
                    lock.unlockRead(readStamp);
                }
                return new Snapshot(localX, localY, true);
            }
            return new Snapshot(localX, localY, false);
        }

        boolean invalidStampConversionFails() {
            long oldStamp = lock.tryOptimisticRead();
            set(3, 30);
            return lock.tryConvertToReadLock(oldStamp) == 0L;
        }

        boolean zeroStampWhileWriting() {
            long writeStamp = lock.writeLock();
            try {
                return lock.tryOptimisticRead() == 0L;
            } finally {
                lock.unlockWrite(writeStamp);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Point p = new Point(1, 10);
        System.out.println("fast: " + p.readConsistently());
        System.out.println("fallback: " + p.testForcedInvalidation(2, 20));
        System.out.println("stale conversion fails: " + p.invalidStampConversionFails());
        System.out.println("after stale conversion: " + p.readConsistently());
        System.out.println("zero while writer holds lock: " + p.zeroStampWhileWriting());

        Point shared = new Point(0, 0);
        AtomicBoolean consistent = new AtomicBoolean(true);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(4);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            tasks.add(pool.submit(() -> {
                try {
                    start.await();
                    for (int i = 1; i <= 4000; i++) shared.set(i, i * 10);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }
            }));
            for (int n = 0; n < 3; n++) {
                tasks.add(pool.submit(() -> {
                    try {
                        start.await();
                        for (int i = 0; i < 4000; i++) {
                            Snapshot snap = shared.readConsistently();
                            if (snap.y() != snap.x() * 10) {
                                consistent.set(false);
                            }
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(ex);
                    }
                }));
            }
            start.countDown();
            for (Future<?> future : tasks) future.get(20, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
        }
        System.out.println("concurrent pair invariant: " + consistent.get());
        System.out.println("final snapshot: " + shared.readConsistently());
    }
}
~~~

Compile and run:

~~~bash
javac StampedLockFallbackDemo.java
java StampedLockFallbackDemo
~~~

**Exact stdout verified on a modern JDK targeting Java 17:**

~~~text
fast: Snapshot[x=1, y=10, fallback=false]
validate after intervening write: false
fallback: Snapshot[x=2, y=20, fallback=true]
stale conversion fails: true
after stale conversion: Snapshot[x=3, y=30, fallback=false]
zero while writer holds lock: true
concurrent pair invariant: true
final snapshot: Snapshot[x=4000, y=40000, fallback=false]
~~~

**Interpretation:**

- The fast path with initial values `(1,10)` requires no fallback.
- After an intervening write, `validate` is false; re-reading under the read lock produces `(2,20)`, `fallback=true`.
- A stale stamp cannot convert directly to a read stamp; `tryConvertToReadLock` returns 0.
- `tryOptimisticRead` while a write lock is held returns 0.
- 1 writer updates 4,000 times; 3 readers verify 4,000 snapshots each. All returned snapshots satisfy `y = x × 10`.
- `main` waits for `Future.get` completion before printing the final snapshot. With no remaining writers in the sample, the final result is `(4000,40000)`.

**Deterministic note:** the forced-intervention test is not a random race. The concurrent test at the end asserts only the invariant, not a specific fallback ratio, because JVM scheduling varies.

## 14. Runnable Java 8: fallback without `record`

If a project still targets Java 8 syntax, `StampedLock` already has all the methods covered here. The following example **StampedFallbackJava8Demo.java** compiles with **javac --release 8** and runs successfully:

~~~java
import java.util.concurrent.locks.StampedLock;

public class StampedFallbackJava8Demo {
    static final class Pair {
        private final StampedLock lock = new StampedLock();
        private int a;
        private int b;

        Pair(int a, int b) {
            this.a = a;
            this.b = b;
        }

        void set(int nextA, int nextB) {
            long ws = lock.writeLock();
            try {
                a = nextA;
                b = nextB;
            } finally {
                lock.unlockWrite(ws);
            }
        }

        String read() {
            long s = lock.tryOptimisticRead();
            int first = 0;
            int second = 0;
            if (s != 0L) {
                first = a;
                second = b;
            }
            if (s == 0L || !lock.validate(s)) {
                long rs = lock.readLock();
                try {
                    first = a;
                    second = b;
                } finally {
                    lock.unlockRead(rs);
                }
            }
            return first + "," + second;
        }

        String readWithForcedInterveningWrite() {
            long optimistic = lock.tryOptimisticRead();
            int first = a;
            int second = b;
            set(2, 20);
            boolean valid = lock.validate(optimistic);
            System.out.println("validation fails: " + !valid);
            if (!valid) {
                long rs = lock.readLock();
                try {
                    first = a;
                    second = b;
                } finally {
                    lock.unlockRead(rs);
                }
            }
            return first + "," + second;
        }

        boolean staleConversionFails() {
            long old = lock.tryOptimisticRead();
            set(3, 30);
            return lock.tryConvertToReadLock(old) == 0L;
        }
    }

    public static void main(String[] args) {
        Pair p = new Pair(1, 10);
        System.out.println("before: " + p.read());
        System.out.println("after fallback: " + p.readWithForcedInterveningWrite());
        System.out.println("tryConvert stale fails: " + p.staleConversionFails());
        System.out.println("after conversion failure: " + p.read());
    }
}
~~~

Commands:

~~~bash
javac StampedFallbackJava8Demo.java
java StampedFallbackJava8Demo
~~~

**Stdout:**

~~~text
before: 1,10
validation fails: true
after fallback: 2,20
tryConvert stale fails: true
after conversion failure: 3,30
~~~

The program uses only APIs/syntax available since Java 8. The filename matches the public class name. `readWithForcedInterveningWrite` intentionally inserts a write to verify the fallback; production code should use the standard `read()` method.

## 15. Adding timeout or interruption to the fallback

**readLock() may block**, with no deadline of its own. If handling requests with time limits, consider these current methods:

~~~java
long readStamp = lock.tryReadLock(100, TimeUnit.MILLISECONDS);
if (readStamp == 0L) {
    throw new IllegalStateException("Read lock unavailable");
}
try {
    // Re-read consistent data here.
} finally {
    lock.unlockRead(readStamp);
}
~~~

This is a snippet inside a method with `lock` and `import java.util.concurrent.TimeUnit`. **100 ms is an illustrative number**; real deadlines are determined by business requirements.

Or:

~~~java
long readStamp = lock.readLockInterruptibly();
try {
    // Re-read all fields.
} finally {
    lock.unlockRead(readStamp);
}
~~~

The enclosing method must declare or handle **InterruptedException** per contract. Never mechanically swallow the interrupt signal.

**When a timed `try` returns 0, you do not have a read lock**: do not call `unlockRead(0)`. If the fallback fails, never reuse the unvalidated optimistic values. Return a valid error or fallback policy.

## 16. Common causes of bugs and deadlocks

**Acquiring a read lock without re-reading:** the old optimistic values can still be wrong.

**Calling `unlockRead(optimisticStamp)`:** an optimistic stamp does not represent a read lock.

**Omitting `finally`:** exceptions leak the lock and block writers.

**Writers updating without `writeLock`:** consistency protocol breaks even if readers implement fallback properly.

**Using optimistic data for side effects before `validate`:** cannot be rolled back when the stamp is false.

**Traversing race-intolerant mutable structures:** validation cannot undo exceptions already thrown beforehand.

**Trying to upgrade with `writeLock` while holding `readLock` on the same `StampedLock`:** can cause self-deadlock due to non-reentrancy.

**Calling `readLock` from a method holding `writeLock` on the same `StampedLock`:** can cause self-deadlock.

**Calling `tryConvertToReadLock` on a stale stamp without checking for 0:** no lock is held after a failed conversion.

**Retrying optimistic infinitely while writers update:** wastes CPU; a read-lock fallback is better for guaranteed progress.

**Holding a read lock during network calls, sleep, or waiting on another `Future`:** increases contention and can create wait cycles.

**Assuming `readLock` is always fast:** measure workload, contention rate, and lock-hold duration; `StampedLock` promises no fairness.

## 17. Choosing `StampedLock` or a simpler solution?

**`StampedLock` optimistic read** is helpful when:

- Workload is **read-heavy, write-light**.
- Reads are short, involving a few safely copyable fields.
- Writers use the same lock and invariants are easy to verify.
- Profiling confirms reducing read-lock contention yields a benefit.

**Using `readLock` directly** is often easier to get right when object graphs are complex, reads are long, writers are frequent, or validation fails repeatedly.

**`ReentrantReadWriteLock`** fits where reentrancy and the familiar `Lock`/`ReadWriteLock` model are needed; **`StampedLock` does not directly implement `Lock`/`ReadWriteLock`**, though it offers `asReadLock`/`asWriteLock`/`asReadWriteLock` views when appropriate.

**Immutable snapshot + `AtomicReference`** lets readers read a safely published reference and process unchanging state. That is a different architecture, trading allocation/memory for reduced locking. Never switch based on a single uncontrolled benchmark.

**Do not default to the most complex algorithm.** Reads proven correct under contention matter more than unmeasured micro-optimizations.

## 18. Properly testing the fallback branch

A good test suite should include:

1. **No contention:** nonzero stamp, `validate` true, correct result, no fallback.
2. **Intervening writer:** use latches or a test hook to ensure a write occurs between the optimistic read and `validate`. Assert `validate` is false and the result was **re-read**.
3. **Writer currently holding write lock:** `tryOptimisticRead` returns 0; reader falls back (never acquire `readLock` while holding `writeLock` yourself on the same thread).
4. **Stale stamp:** `tryConvertToReadLock` returns 0 without misleading the program into thinking a read lock is held.
5. **Multiple readers/writers:** assert returned data invariants; never assert fixed fallback counts.
6. **Exception inside read critical section:** after the exception, the lock is released so other writers can proceed.
7. **Timeout/interrupt:** if using timed/interruptible APIs, also test the failure branch where no read stamp is acquired.
8. **Java version constraints:** Java 8 code must not use `record` or Java 10+ stamp inspection helpers.

**Avoid `Thread.sleep` to "guess" a writer intervened.** Use `CountDownLatch`/`Phaser` or active test hooks, with `Future.get(timeout)` in multi-threaded tests to prevent hanging indefinitely on deadlock.

## 19. Production checklist

- **Protocol:** Do all writers of the related fields use `writeLock` on the same `StampedLock`?
- **Optimistic data:** Are only simple fields copied to locals, with no further processing before `validate`?
- **Stamp 0:** Is 0 handled without performing unprotected optimistic reads?
- **Validation:** Is `validate` called **after the reads** and before publishing results?
- **Fallback:** When `validate` is false, are **all** fields re-read under the read lock?
- **Release:** Is `unlockRead` called in `finally` with the exact new read stamp?
- **Conversion:** Is it understood that `tryConvertToReadLock` can return 0 and cannot cure stale data?
- **Non-reentrant:** Could any call graph unexpectedly re-acquire the same lock?
- **Deadlines:** If timeouts/interruption are needed, are APIs with matching policies used?
- **Performance:** Have fallback rate, lock contention, and real latency been measured?
- **Consistency:** Does the read lock protect a single invariant, or is it mistakenly assumed to snapshot across separate objects/locks?
- **Testing:** Are fast path, failed `validate`, `stamp=0`, `conversion=0`, multi-threaded runs, and exception safety covered?

## 20. Exercises and answers

**1.** `validate(optimistic)` is false; can the already-read `x, y` be returned? — **No**; discard the old locals, acquire `readLock`, and re-read.

**2.** `tryOptimisticRead` returns 0; must `unlockRead(0)` be called? — **No**; no read lock was ever acquired.

**3.** Does acquiring `readLock` after reading `x, y` automatically fix a stale pair? — **No**; you must re-read inside the critical section.

**4.** If a writer already unlocked before `validate`, can `validate` still be false? — **Yes**, because a write lock was acquired after the optimistic stamp was issued.

**5.** Why is `finally` needed? — **To call `unlockRead` even if the read logic throws an exception.**

**6.** What does `tryConvertToReadLock(staleStamp)` return? — **0** when the stamp no longer matches; there is no read lock to unlock.

**7.** Does an optimistic read block writers? — **No**; writers can update and invalidate the stamp.

**8.** Is `StampedLock`'s `readLock` reentrant? — **No**; nested calls can deadlock.

**9.** If `y = x × 10` and a reader sees `(2,10)` with `validate` false, what should happen? — **Do not use `(2,10)`**; re-read under the read lock.

**10.** If a result must be returned within 100 ms, does standard `readLock` have a deadline? — **No**; consider timed `tryReadLock` with a policy when the lock is unavailable.

**11.** Should a complex object graph be traversed inside an optimistic section and then validated? — **Not by default**; it can throw errors or cause side effects prior to validation.

**12.** When is `readLock` directly better? — When validation fails often, data is complex, or reviewability is prioritized, backed by real measurements.

## 21. Summary and official documentation

**Decision principle:** an optimistic read is a verifiable guess, not a read lock. When **`validate` is false**, you must **re-read under a read lock**, release the matching stamp, and use only protected results.

**Current Oracle Java SE documentation:**

- **StampedLock Java SE 25** — three modes, `validate`, `tryOptimisticRead`, `readLock`, `unlockRead`, `tryConvertToReadLock`, warnings on racy data, and the official `Point` pattern: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html
- **Lock Java SE 25** — synchronization, interruption, semantics: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html
- **ReentrantReadWriteLock Java SE 25** — alternative following the reentrant read/write lock model: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html
- **Java Language Specification, 17.4** — Java Memory Model and happens-before: https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4

**Versions:** The `StampedLock` APIs used in both programs have existed since Java 8 and remain supported. The Java 17 program uses `record`, whereas the Java 8 program avoids newer APIs/syntax. Utilities like `isReadLockStamp`/`isWriteLockStamp` were added in Java 10 and are not used in Java 8 target code.

**Practical takeaway:** falling back to `readLock` when `validate` fails means performing **a protected re-read**, not keeping stale optimistic results and merely acquiring a lock afterward.
