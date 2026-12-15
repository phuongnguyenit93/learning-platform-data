# Non-Reentrant Limits and Deadlock Risks with `StampedLock`

`java.util.concurrent.locks.StampedLock` is a synchronization tool introduced in Java 8 and still supported in current JDKs. It provides an **exclusive write lock**, a **shared read lock**, and a **validatable optimistic read**. Unlike `ReentrantLock`, however, `StampedLock` is **non-reentrant**: a thread already holding access must not assume it can re-acquire the same lock from a nested method on the call stack.

A classic mistake is an updater acquiring the write lock and calling a getter that acquires a read lock, or a reader waiting for a write lock while still holding an old read lock. In both cases, the release call sits behind a blocked call, creating **self-deadlock**. Another risk is acquiring multiple locks in inconsistent orders, causing two threads to wait circularly in an AB–BA deadlock.

Objectives: understand **why it is non-reentrant**, avoid self-acquisition in helpers/callbacks, convert read→write properly using `tryConvertToWriteLock`, manage stamps, define lock ordering, bound wait times, test without hanging the program, and diagnose issues across multiple threads. The lesson includes a complete **JDK 17+** Java program verifying these outcomes without triggering an actual deadlock.

## 1. What does non-reentrant mean?

A reentrant lock recognizes the thread owning it and allows that thread to re-acquire the same lock, such as `ReentrantLock`. `StampedLock` provides no such owner hold-count mechanism. Every call to `writeLock()` or `readLock()` is a fresh acquisition request.

~~~text
Thread T:
  public update()
    -> writeLock()       [write access held]
    -> helper()
        -> writeLock()   [waits for the very write lock held above]
    -> unlockWrite()     [cannot be reached while helper is stuck]
~~~

If using a blocking acquisition method, the thread can hang forever. The `finally` below `helper` cannot run before the blocking call resolves. This is a **structural** bug, not a thread-pool shortage.

### 1.1. `StampedLock` has no owner thread

Oracle documentation describes `StampedLock` as a **capability-based lock**: acquiring access returns a **`long` stamp** used for unlocking or conversion. The lock does not tightly bind ownership to a thread like most standard `Lock` implementations. A stamp can even be released by another thread in special coordination protocols.

This **does not mean reentrant**. `StampedLock` does not rely on thread identity to privilege a second acquisition. While write is held, no new read or write lock is granted just because the caller is the same thread.

| Property | `StampedLock` | `ReentrantLock` |
|---|---|---|
| Permits write re-entry by owner | No | Yes |
| Typical owner hold count | No | Yes |
| Access acquired via | Stamp by mode/version | Owner and lock state |
| Unlock | `unlockWrite(stamp)` or `unlockRead(stamp)` | `unlock()` |
| Optimistic read | Yes | No |
| Mode conversion via stamp | Yes | No equivalent API |

**A stamp is not a thread ID or security token.** Never hardcode stamp numbers, use them to synchronize across processes, or assume they are permanently immutable versions.

### 1.2. Nested read locks are not reentrancy

Multiple readers can hold read locks simultaneously, so calling `readLock()` again may appear to succeed. Yet that is an independent acquisition with its own stamp to unlock; there is no owner-based reentrancy guarantee. When lock state or scheduling changes, requesting another read lock can block. Do not build nested helpers relying on luck that two reads always pass.

## 2. Self-deadlock when holding write and requesting write again

Counterexample:

~~~java
class Counter {
    private final StampedLock lock = new StampedLock();
    private int value;

    public void add(int delta) {
        long s = lock.writeLock();
        try { value += delta; }
        finally { lock.unlockWrite(s); }
    }

    public int addAndGet(int delta) {
        long s = lock.writeLock();
        try {
            add(delta); // Wrong: requests the same write lock again!
            return value;
        } finally {
            lock.unlockWrite(s);
        }
    }
}
~~~

This code is **intentionally wrong; do not run it**. Calling `add(delta)` tries to acquire a new write lock while `addAndGet` still holds the old write lock. The thread waits on access that it itself cannot yet release. Adding retries or more workers does not fix the logic.

### 2.1. Holding write then calling a getter that acquires `readLock`

~~~java
long s = lock.writeLock();
try {
    int current = getValue(); // Getter also calls readLock on the same lock.
    applyUpdate(current);
} finally {
    lock.unlockWrite(s);
}
~~~

This is a counterexample snippet with hypothetical application methods. A thread holding write **can read protected fields directly**, whereas calling an API that requests a new read lock is a separate acquisition. While write is held, read cannot be granted immediately; using blocking `readLock()` risks hanging.

### 2.2. Listeners/serializers can also call back in

~~~java
long s = lock.writeLock();
try {
    updateState();
    notifyListeners(); // Listener calls back into a locked public getter.
} finally {
    lock.unlockWrite(s);
}
~~~

The risk lies not only in helpers but also in uncontrolled external code: event listeners, logging formatters, serializers, plugins, `toString()`, or interceptors can call back into the locked API. Whenever business logic allows, **create an immutable event/snapshot under the lock, release the lock, and only then invoke callbacks**.

## 3. Holding read then waiting for write can also self-block

~~~java
long r = lock.readLock();
try {
    if (mustUpdate()) {
        long w = lock.writeLock(); // Wrong: still holding r.
        try { update(); }
        finally { lock.unlockWrite(w); }
    }
} finally {
    lock.unlockRead(r);
}
~~~

This is a counterexample—**do not run**. A writer requires exclusivity, and the currently held read stamp `r` is itself a reader blocking that exclusivity. `writeLock()` waits for read to be released, yet the read release sits behind the blocked write call.

Do not treat calling `tryWriteLock(timeout)` while still holding read as a valid upgrade either. It will merely wait until timeout and return zero.

### 3.1. When does `tryConvertToWriteLock` help?

`tryConvertToWriteLock(readStamp)` attempts to convert read access to write access **immediately**, without waiting. When the read stamp is valid and no other readers interfere, conversion can release read and acquire write in one atomic operation. If conversion fails, it returns `0L` and **the old read stamp remains held**.

~~~java
long stamp = lock.readLock();
try {
    long converted = lock.tryConvertToWriteLock(stamp);
    if (converted != 0L) {
        stamp = converted;
        updateProtectedState();
    }
} finally {
    lock.unlock(stamp);
}
~~~

This snippet uses application-supplied `lock` and `updateProtectedState`. `unlock(stamp)` releases the appropriate mode for the current stamp: read if unconverted, write if converted.

### 3.2. Never overwrite the stamp with zero

Wrong:

~~~java
stamp = lock.tryConvertToWriteLock(stamp);
if (stamp == 0L) {
    return false;
}
~~~

This is a counterexample snippet. If conversion fails, `stamp` is assigned zero even though **the initial read lock is still held**, leaving `finally` without a valid handle to release. Use a separate `converted` variable and assign only when nonzero.

### 3.3. Fallback must release read, acquire write, and re-check

~~~java
long stamp = lock.readLock();
try {
    while (available > 0) {
        long converted = lock.tryConvertToWriteLock(stamp);
        if (converted != 0L) {
            stamp = converted;
            available--;
            return true;
        }
        lock.unlockRead(stamp);
        stamp = 0L;
        stamp = lock.writeLock();
        // Loop back to top of while: check available again under write lock.
    }
    return false;
} finally {
    if (stamp != 0L) lock.unlock(stamp);
}
~~~

This fragment sits inside a boolean method where `available` is protected by `lock`. Releasing read then acquiring write opens a **gap** where another thread can modify `available`. You must re-check under write so you do not update based on a stale condition.

Never busy-spin `tryConvertToWriteLock` infinitely while holding read. If another reader exists, you continue holding access that hinders write acquisition and waste CPU without guaranteed progress.

## 4. Design solution: lock once at the boundary

The safe approach is having **public methods manage acquisition**, while **private helpers called under the lock do not re-acquire locks**.

~~~java
final class SafeCounter {
    private final StampedLock lock = new StampedLock();
    private int value;

    private void addUnderWriteLock(int delta) {
        value += delta;
    }

    public int addAndGet(int delta) {
        long s = lock.writeLock();
        try {
            addUnderWriteLock(delta);
            return value;
        } finally {
            lock.unlockWrite(s);
        }
    }
}
~~~

The illustrative class above requires importing `StampedLock`; the full program below uses a similar structure.

From the name `addUnderWriteLock`, reviewers immediately see the precondition: the caller must already hold a suitable write stamp. This is a **design convention** rather than something Java proves in the type system. Never expose that helper to external callers.

### 4.1. Recommended layering

| Layer | Responsibility | What not to do |
|---|---|---|
| Public operation | Acquire, validate, call helpers, `finally` unlock | Call another public method that acquires the same lock |
| Private under-lock helper | Manipulate protected fields | Re-lock or dispatch callbacks |
| Snapshot logic | Copy fields to locals, validate/fallback | Unsafely traverse racy mutable graphs |
| External callback | Execute after releasing lock | Implicitly call back into API under lock |
| Multi-resource coordinator | Define lock order | Acquire locks in caller-dependent order |

Keep critical sections short. If network or DB calls are required, typically copy needed data under the lock, release the lock, execute I/O outside, and then **re-check state/version** if further updates are needed. This does not automatically create an atomic transaction with remote services; business logic needs its own transaction/outbox pattern for stronger guarantees.

## 5. Using `try` methods to verify risks without hanging tests

`tryWriteLock()`, `tryReadLock()`, and `tryOptimisticRead()` do not wait. While a write stamp is held, they cannot grant new access:

~~~java
StampedLock lock = new StampedLock();
long write = lock.writeLock();
try {
    boolean noSecondWrite = lock.tryWriteLock() == 0L;
    boolean noRead = lock.tryReadLock() == 0L;
    boolean noOptimistic = lock.tryOptimisticRead() == 0L;
} finally {
    lock.unlockWrite(write);
}
~~~

This snippet belongs inside a method; boolean variables verify expected behavior. Replacing them with a second `writeLock()` would hang the test; therefore, never run a blocking counterexample merely to prove self-deadlock is possible.

| Scenario | Call to probe | Expected result |
|---|---|---|
| Write held | `tryWriteLock()` | 0 |
| Write held | `tryReadLock()` | 0 |
| Write held | `tryOptimisticRead()` | 0 |
| Read held | `tryWriteLock()` | 0 |
| Sole reader | `tryConvertToWriteLock(readStamp)` | May succeed |
| Two readers holding | `tryConvertToWriteLock(readStamp)` | 0 |
| Writer just changed data | `validate(optimisticStamp)` | `false` for the invalidated stamp |

A zero return from a `try` call provides no thread identity, does not mean the lock stays in that state afterward, and does not prove deadlock. It only states **at the moment of the attempt, permission was not granted**.

## 6. Two different locks and AB–BA deadlock

Another bug does not involve acquiring the same lock twice. Two threads can acquire two locks in opposite order:

~~~text
T1: holds lock A, waits for lock B
T2: holds lock B, waits for lock A
Both wait for each other in a cycle.
~~~

In a money transfer, if T1 transfers A→B and T2 transfers B→A, acquiring `from` then `to` creates an AB–BA hazard. This is a genuine **circular wait**, not solved merely by using `StampedLock` instead of `synchronized`.

### 6.1. Lock ordering breaks the cycle

All code must acquire locks in a **global order** such as ascending resource ID, regardless of transfer direction:

~~~java
Account first = from.id < to.id ? from : to;
Account second = from.id < to.id ? to : from;

long s1 = first.lock.writeLock();
try {
    long s2 = second.lock.writeLock();
    try {
        // Update both protected fields.
    } finally {
        second.lock.unlockWrite(s2);
    }
} finally {
    first.lock.unlockWrite(s1);
}
~~~

This is an illustrative snippet; `Account` is in the complete program. IDs must be **unique and immutable**. If two distinct `Account` objects share the same ID, comparison fails to form a total order; reject that or provide an appropriate tie-breaker.

Passing the same `Account` as both `from` and `to` must be handled so the same write lock is not acquired twice; the example program rejects it.

### 6.2. Consistency of lock ordering

- Apply the exact same rule on **every** path, not just the transfer method.
- Never let a deep helper acquire a third lock in a different order.
- Release locks in reverse acquisition order in `finally` for auditability.
- Do not use `System.identityHashCode` assuming it never collides; hash collisions must be handled.
- When mixing lock types, inspect the entire lock graph, including `synchronized` and other `Lock` instances.

## 7. Timed waiting and interruption

`writeLock()` / `readLock()` can block when access is unavailable. If the system has deadlines/cancellations, consider:

- `tryWriteLock()` / `tryReadLock()`: immediate attempt, returns stamp or zero.
- `tryWriteLock(timeout,unit)` / `tryReadLock(timeout,unit)`: bounded wait, can throw `InterruptedException`.
- `writeLockInterruptibly()` / `readLockInterruptibly()`: interruptible wait.
- `tryConvertToWriteLock(stamp)`: immediate mode conversion, no timeout overload.

~~~java
long stamp = lock.tryWriteLock(200, TimeUnit.MILLISECONDS);
if (stamp == 0L) return false;
try {
    performUpdate();
    return true;
} finally {
    lock.unlockWrite(stamp);
}
~~~

This fragment belongs in a method declaring `throws InterruptedException`, with `lock` and `performUpdate` application-defined. Timeouts do not make a lock reentrant. If you still hold read and call timed write on the same lock, that read still blocks the write; you have only bounded how long a broken structure waits.

If catching `InterruptedException` and unable to rethrow, typically restore the interrupt flag per policy; never swallow interrupts and keep waiting indefinitely.

## 8. Stamp lifecycle and unlocking in the right mode

A stamp represents access bound to **the exact lock instance and current state**, not a durable ID.

~~~text
readLock() -> read stamp -> unlockRead(read stamp)
writeLock() -> write stamp -> unlockWrite(write stamp)

read stamp -> tryConvertToWriteLock succeeds -> new write stamp
                                             -> release only new write stamp
~~~

Common errors:

- Unlocking the read stamp after converting to write: wrong mode.
- Unlocking a write stamp with `unlockRead`: wrong mode.
- Releasing the same stamp twice: capability no longer valid; may throw `IllegalMonitorStateException`.
- Overwriting read stamp with zero on failed conversion: read hold leaked.
- Unlocking an optimistic stamp: optimistic holds no read/write lock.
- Using a stamp from one `StampedLock` to unlock another `StampedLock` instance.

`unlock(stamp)` is useful when the current stamp variable may hold either read or write, provided it is a **valid lock stamp**. Methods `isReadLockStamp` / `isWriteLockStamp` exist since Java 10 to classify stamp formats; they do not verify thread ownership or that the stamp is unreleased.

## 9. Optimistic reads do not solve reentrancy

~~~java
long stamp = lock.tryOptimisticRead();
int localX = x;
int localY = y;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        localX = x;
        localY = y;
    } finally {
        lock.unlockRead(stamp);
    }
}
return localX + localY;
~~~

This fragment sits in a method where `x`/`y` are consistently protected fields. Copy fields to locals then validate; on failure, re-read under a read lock.

`tryOptimisticRead()` returns zero when a writer holds access. `validate(stamp) == true` only confirms the optimistic contract at the moment of the check; it **holds no lock** and **grants no write access**. A writer can enter right after `validate`.

Do not use optimistic reads to traverse a mutable `ArrayList` being modified by a writer if racy reads can throw exceptions or observe inconsistent structures **before `validate`**. For complex data, a read lock or immutable snapshot is more reliable.

## 10. Lock views remain non-reentrant

`asReadLock()`, `asWriteLock()`, and `asReadWriteLock()` provide adapters to `Lock`/`ReadWriteLock` APIs, yet **the underlying `StampedLock` remains non-reentrant**. Changing the interface type does not turn it into a `ReentrantLock`.

~~~java
Lock writeView = stamped.asWriteLock();
writeView.lock();
try {
    // Do not call writeView.lock() again inside this block.
} finally {
    writeView.unlock();
}
~~~

This is an illustrative snippet with `stamped` already defined, requiring `import Lock`. Views do not support `newCondition()`; calling it throws `UnsupportedOperationException`.

If code requires reentrancy, `Condition`, or fair scheduling options, consider `ReentrantLock` / `ReentrantReadWriteLock`. Remember, however, that **reentrancy does not eliminate deadlocks across multiple distinct locks**. Nor does `ReentrantReadWriteLock` offer read→write upgrades like `StampedLock`'s `tryConvertToWriteLock`.

## 11. Complete verified standalone Java program

Save as **`StampedDeadlockSafetyDemo.java`**. The example targets JDK 17+ (due to `record Snapshot`) with no external libraries. The `StampedLock` APIs demonstrated have existed since Java 8 and remain valid.

The program performs five tasks:

1. Public method `addAndGet` acquires the write lock once and calls private helper `addUnderWriteLock` without re-acquiring.
2. `selfAcquisitionChecks` uses `try` rather than blocking calls to verify re-entry is denied.
3. `tryConvertToWriteLock` upgrades read→write under uncontended conditions.
4. `secondReaderStopsUpgrade` uses `CountDownLatch` to ensure a second reader is present; conversion returns zero and cleanup leaks no read hold.
5. Two `Account` instances follow ID ordering across 2,000 reverse-direction transfers, checking final balances after `Future.get`.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.locks.StampedLock;

public class StampedDeadlockSafetyDemo {
    record Snapshot(int value, int updates) {}

    static final class SafeCounter {
        private final StampedLock lock = new StampedLock();
        private int value, updates;

        private void addUnderWriteLock(int delta) {
            value += delta;
            updates++;
        }

        int addAndGet(int delta) {
            long stamp = lock.writeLock();
            try {
                addUnderWriteLock(delta);
                return value;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        Snapshot snapshot() {
            long stamp = lock.tryOptimisticRead();
            int v = value;
            int n = updates;
            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    v = value;
                    n = updates;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return new Snapshot(v, n);
        }
    }

    static boolean[] selfAcquisitionChecks() {
        StampedLock lock = new StampedLock();
        boolean[] results = new boolean[5];
        long write = lock.writeLock();
        try {
            results[0] = lock.tryWriteLock() == 0L;
            results[1] = lock.tryReadLock() == 0L;
            results[2] = lock.tryOptimisticRead() == 0L;
        } finally {
            lock.unlockWrite(write);
        }

        long read = lock.readLock();
        try {
            results[3] = lock.tryWriteLock() == 0L;
            long converted = lock.tryConvertToWriteLock(read);
            results[4] = converted != 0L;
            if (converted != 0L) read = converted;
        } finally {
            lock.unlock(read);
        }
        return results;
    }

    static boolean secondReaderStopsUpgrade() throws Exception {
        StampedLock lock = new StampedLock();
        long first = lock.readLock();
        CountDownLatch held = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        Future<?> other = executor.submit(() -> {
            long second = lock.readLock();
            try {
                held.countDown();
                if (!release.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("reader timeout");
                }
            } finally {
                lock.unlockRead(second);
            }
            return null;
        });
        try {
            if (!held.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("reader not ready");
            }
            return lock.tryConvertToWriteLock(first) == 0L;
        } finally {
            lock.unlockRead(first);
            release.countDown();
            try {
                other.get(5, TimeUnit.SECONDS);
            } finally {
                executor.shutdownNow();
                executor.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }

    static final class Account {
        final int id;
        final StampedLock lock = new StampedLock();
        int balance;

        Account(int id, int balance) {
            this.id = id;
            this.balance = balance;
        }

        int readBalance() {
            long s = lock.readLock();
            try {
                return balance;
            } finally {
                lock.unlockRead(s);
            }
        }
    }

    static void transfer(Account from, Account to, int amount) {
        if (from == to || from.id == to.id || amount <= 0) {
            throw new IllegalArgumentException("invalid transfer");
        }
        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;
        long one = first.lock.writeLock();
        try {
            long two = second.lock.writeLock();
            try {
                if (from.balance < amount) {
                    throw new IllegalStateException("insufficient balance");
                }
                from.balance -= amount;
                to.balance += amount;
            } finally {
                second.lock.unlockWrite(two);
            }
        } finally {
            first.lock.unlockWrite(one);
        }
    }

    public static void main(String[] args) throws Exception {
        SafeCounter count = new SafeCounter();
        count.addAndGet(5);
        System.out.println("Safe nested helper: " + count.addAndGet(2));
        Snapshot snapshot = count.snapshot();
        System.out.println("Snapshot: " + snapshot.value()
                + " / " + snapshot.updates());

        boolean[] probes = selfAcquisitionChecks();
        System.out.println("Write then write try denied: " + probes[0]);
        System.out.println("Write then read try denied: " + probes[1]);
        System.out.println("Write then optimistic denied: " + probes[2]);
        System.out.println("Read then write try denied: " + probes[3]);
        System.out.println("Read conversion success: " + probes[4]);
        boolean blocked = secondReaderStopsUpgrade();
        if (!blocked) throw new AssertionError("conversion should fail");
        System.out.println("Second reader blocks upgrade: " + blocked);

        Account a = new Account(1, 10_000);
        Account b = new Account(2, 10_000);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<?> f1 = pool.submit(() -> {
                for (int i = 0; i < 1_000; i++) transfer(a, b, 10);
            });
            Future<?> f2 = pool.submit(() -> {
                for (int i = 0; i < 1_000; i++) transfer(b, a, 10);
            });
            f1.get(10, TimeUnit.SECONDS);
            f2.get(10, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
        int aResult = a.readBalance();
        int bResult = b.readBalance();
        if (aResult != 10_000 || bResult != 10_000) {
            throw new AssertionError("balance invariant broken");
        }
        System.out.println("Transfers: 2000");
        System.out.println("Final balances: " + aResult + " / " + bResult);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StampedDeadlockSafetyDemo.java
java StampedDeadlockSafetyDemo
~~~

Verified stdout:

~~~text
Safe nested helper: 7
Snapshot: 7 / 2
Write then write try denied: true
Write then read try denied: true
Write then optimistic denied: true
Read then write try denied: true
Read conversion success: true
Second reader blocks upgrade: true
Transfers: 2000
Final balances: 10000 / 10000
~~~

### 11.1. Reading the output

`Safe nested helper: 7` and `Snapshot: 7 / 2` show two updates succeeded. The lines `Write then ... denied: true` and `Read then write try denied: true` confirm conditions where new access cannot be granted. `Read conversion success: true` shows conversion works when no other readers exist; `Second reader blocks upgrade: true` tests the reproducible failure branch using a latch.

`Transfers: 2000` and `Final balances: 10000 / 10000` show both workers completed while following a total lock order. The test does not print scheduling, nanoseconds, or raw stamps because those values are non-deterministic across runs.

### 11.2. Demo limitations

Each account has a unique ID and initial balance of 10,000; one direction executes at most 1,000 × 10 so even if it runs entirely first, the balance never goes negative. The demo rejects duplicate IDs and same-account transfers to avoid acquiring the same lock twice.

`Future.get` / latch timeouts help tests detect hangs, **but do not promise to cancel** a thread stuck inside non-interruptible `writeLock()`; hence the code never intentionally triggers a real self-deadlock.

## 12. Testing deadlocks and starvation risks

| Test | Approach | Expected |
|---|---|---|
| Write then try write | `tryWriteLock` under write | 0 |
| Write then try read | `tryReadLock` under write | 0 |
| Read then try write | `tryWriteLock` under read | 0 |
| Uncontended conversion | `tryConvertToWriteLock` | May be nonzero |
| Second reader holding | Latch + conversion | Returns zero |
| Helper does not re-enter | Inspect call graph | No nested acquisition |
| Concurrent A→B and B→A | Two workers, ascending lock ID | Completes, balances accurate |
| Exception in critical section | Fault injection | `finally` unlocks |
| Lock timeout | Timed `try` method | Handles zero/interrupt |
| Optimistic invalidated by writer | `validate` | Read fallback |
| Lock leak | Stress/cleanup | No forgotten held stamps |

**Never use `Thread.sleep` to force a race**: it only nudges scheduling and does not guarantee the second reader already holds access. `CountDownLatch` creates an explicit coordination point.

### 12.1. Deadlock vs. starvation

**Deadlock:** a waiting cycle in which participants cannot make progress on their own. Self-deadlock occurs when a single thread waits on access it has not yet released. AB–BA occurs when two threads hold two locks in opposite orders.

**Starvation:** a thread waits a very long time under contention or scheduling without necessarily forming a cycle. `StampedLock` promises no fixed reader/writer priority. A `tryWriteLock` returning zero does not prove deadlock.

**Long critical section:** a thread holds a lock for a long time due to CPU, network, or callbacks; this can make the system very slow while still making progress.

### 12.2. Production debugging

With appropriate JVM admin privileges, capture a thread dump:

~~~bash
jcmd <PID> Thread.print
~~~

This is an illustrative command; replace `<PID>` with the real PID. Inspect threads waiting in `StampedLock.readLock`/`writeLock`, helper call stacks, and other locks. Capture multiple dumps to distinguish brief waits from permanent hangs.

Because `StampedLock` **has no normal owner thread**, automated deadlock detectors may fail to analyze every `StampedLock` cycle. `ThreadMXBean.findDeadlockedThreads` must not be the sole proof that no deadlock exists. Combine call graphs, lock-order graphs, thread dumps, and telemetry.

### 12.3. Metrics to monitor

Measure lock wait times, lock hold times, requested mode, logical resource ID, conversion failure rate, deadlines/interrupts, p95/p99 latency, and queued request counts. Never use raw stamps as metric labels; stamps are not stable business IDs and have high cardinality.

## 13. Checklist when reviewing `StampedLock` code

1. Does any public method holding a stamp call another public method that acquires the same lock?
2. Could getters/callbacks/serializers acquire read/write locks from inside a write critical section?
3. Does any code hold read and wait on `writeLock` on the same `StampedLock`?
4. When conversion returns zero, does the code preserve the old read stamp to unlock?
5. After releasing read and acquiring write, does it **re-check the condition**?
6. After successful conversion, does it use the new stamp and release in the right mode?
7. Do all early returns and exceptions pass through `finally` unlock?
8. Are two or more locks acquired along the same call path?
9. Does the total ordering rule cover all business directions and helpers?
10. Are identifiers used for ordering immutable and unique?
11. Are there callbacks, I/O, or `Future.join` inside critical sections?
12. Are timeouts/interrupts used when requests need bounded waits?
13. Do tests use `try`/latches instead of causing real self-deadlocks?
14. Does the test coordinator use `Future.get(timeout)` to catch worker errors?
15. Do thread dumps/metrics include stage, lock ID, and mode for investigation?

## 14. Common mistakes

**1. Treating `StampedLock` like `ReentrantLock`.** There is no owner recursion count.

**2. Write→write via blocking calls.** The thread can self-deadlock.

**3. Write→read via a getter.** A new read is not automatically granted when write is held.

**4. Read→write via `writeLock` while holding read.** Your own read blocks the write.

**5. Calling a public updater from a locked updater.** Use a private under-write helper.

**6. External callbacks under lock calling back into the API.** Move callbacks outside the lock if policy permits.

**7. Acquiring extra read stamps sometimes succeeding and assuming reentrancy.** Each acquire is independent.

**8. Overwriting read stamp with zero after failed convert.** Causes leaks or wrong unlocks.

**9. Unlocking the old read stamp after successful convert.** Wrong mode / double unlock.

**10. Not re-checking after release-read/acquire-write.** Data may have changed.

**11. Spinning infinitely on mode conversion while holding read.** No progress guarantee.

**12. Acquiring two locks in arbitrary `from→to` direction.** Risks AB–BA deadlock.

**13. Not handling same-object or duplicate IDs.** May acquire the same lock twice or break lock order.

**14. Calling network/database/`Future.join` while holding write.** Causes extended waits or dependency cycles.

**15. Using timed acquisition as a cure for reentrancy.** Timeouts only bound waiting.

**16. Swallowing `InterruptedException` and continuing to spin.** Loses cancellation signals.

**17. Forgetting `finally`.** Exceptions can leak locks.

**18. Unlocking an optimistic stamp.** Optimistic holds no read/write hold.

**19. Treating `validate(true)` as write permission or an eternal invariant guarantee.** Incorrect.

**20. Traversing complex mutable structures inside optimistic reads.** Can be inconsistent before `validate`.

**21. Treating lock views as reentrant.** Adapters do not change underlying semantics.

**22. Trusting a negative deadlock detector report as sufficient.** Ownerless `StampedLock` requires further investigation.

**23. Tests triggering real deadlocks without isolation.** Can hang the test suite.

**24. Measuring throughput while ignoring progress.** Speed in one case does not prove absence of deadlock.

**25. Logging numeric stamps as metric labels.** No durable ID meaning.

## 15. Self-study exercises

1. What does non-reentrant mean?
2. Why is `StampedLock` ownerless yet still non-reentrant?
3. What does `tryWriteLock()` return under a held write lock?
4. What does `tryReadLock()` return when a write lock is active?
5. Why does read→write via blocking `writeLock` risk hanging?
6. Does `tryConvertToWriteLock` wait for other readers to release?
7. When conversion fails, how should the old read stamp be handled?
8. Why must state be re-checked after releasing read then requesting write?
9. How can a callback indirectly create a self-deadlock?
10. How can two threads transferring A→B and B→A create AB–BA?
11. Why must IDs used for lock ordering be unique and immutable?
12. How must same-`Account` `from`/`to` be handled?
13. Can an optimistic stamp be unlocked?
14. Does `validate` returning true grant write access?
15. Does a timeout make a lock reentrant?
16. Why isn't `Thread.sleep` a deterministic race test?
17. In tests, which blocking methods should not be called twice on the same lock?
18. How does `Future.get(timeout)` on the coordinator help?
19. Why doesn't a thread dump detecting no automatic cycle prove safety?
20. When choose `ReentrantReadWriteLock` over `StampedLock`?

**Suggested answers:** (1) Disallows a thread from re-acquiring a lock via owner recursion. (2) Stamps are state-based capabilities without an owner hold count. (3) Zero. (4) Zero. (5) Your own read blocks write while the release sits after the acquire. (6) No, it tries immediately. (7) Keep the handle and release read when no longer needed. (8) State can change in the gap. (9) Listener calls back into a locked getter/updater. (10) T1 holds A waiting for B; T2 holds B waiting for A. (11) Establishes an unambiguous global order. (12) Reject or handle as an appropriate no-op. (13) No. (14) No. (15) No. (16) Does not guarantee interleaving. (17) `writeLock` under write, `readLock` under write, or holding read then `writeLock`. (18) Waits for task completion, surfaces exceptions, and detects timeouts. (19) Ownerless locks may not appear as ownable synchronizers. (20) When needing reentrancy, `Condition`, or code interfaces ill-suited to stamps.

## Summary

`StampedLock` is a **non-reentrant** lock despite supporting both reads and writes. Once write is held, never re-request read/write from helpers; while read is held, never wait on `writeLock` to upgrade. Use private under-lock helpers and `tryConvertToWriteLock` checking results, releasing read and **re-checking** if acquiring write from scratch. With multiple `StampedLock` instances, every thread must follow an immutable lock ordering to avoid AB–BA; handle identical objects and duplicate IDs. Properly manage stamp lifetimes and `finally`. For testing, use `try` methods, latches, timeouts, and call-graph reviews rather than triggering real deadlocks. Monitor deadlocks, starvation, and long hold times rather than looking at a single run's result.

### Official sources still in effect

- [Oracle Java SE 26 — StampedLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Oracle Java SE 26 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Oracle Java SE 26 — jcmd](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
