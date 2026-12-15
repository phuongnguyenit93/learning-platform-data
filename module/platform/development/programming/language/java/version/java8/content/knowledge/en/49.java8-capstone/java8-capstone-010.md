# Verifying Optimistic Reads with StampedLock in Java 8+

> **Parent topic:** Practice. `StampedLock` in `java.util.concurrent.locks` was introduced in Java 8 and supports three modes: read lock, write lock, and optimistic read. Optimistic read lets a reader copy data without acquiring a read lock, then call `validate(stamp)` to check whether a writer intervened. This technique fits short, read-only snapshots on read-heavy structures; a candidate read before validation may be inconsistent and must be discarded if validation fails.

## 1. Learning Objectives

After this lesson, you can:
1. Distinguish read lock, write lock, and optimistic read.
2. Use `tryOptimisticRead()` and `validate(stamp)` properly.
3. Copy fields into local variables and use them only after validation.
4. Fall back to `readLock()` when the stamp is 0 or validation fails.
5. Update under `writeLock()` and release the matching stamp in `finally`.
6. Understand `tryConvertToWriteLock()` as a best-effort conversion that can fail.
7. Handle mutable objects/arrays, stamps, reentrancy, fairness, and ownership.
8. Compare `StampedLock` with `synchronized`, `ReentrantReadWriteLock`, and immutable snapshots.
9. Test a real writer/reader interleaving with latches and verify fallback snapshots.
10. Know benchmarking practices and limitations before using it in production.

## 2. Why Use Optimistic Reads?

A structure may be read by many threads while updated by only a few: coordinates, runtime configuration, display state, or metadata snapshots. Read locks let multiple readers run concurrently, yet a writer still has to wait for active readers to finish.

`StampedLock` adds optimistic reads. A reader obtains a stamp observing the lock state, reads the required values without holding a read lock, and then validates the stamp. If no writer acquired the write lock during that window, the snapshot is accepted. If a writer intervened, the reader discards the candidate and re-reads under a read lock.

| Mode | API | Can Writer Run Concurrently? | Ending |
| --- | --- | --- | --- |
| Read lock | `readLock()` | No | `unlockRead(stamp)` |
| Write lock | `writeLock()` | No other readers or writers | `unlockWrite(stamp)` |
| Optimistic read | `tryOptimisticRead()` | May start at any time | `validate(stamp)`; no unlock |

Optimistic read is **not a lightweight read lock**. It does not hold a lock and does not block writers from starting. The stamp merely detects afterward whether the observation was invalidated by a write lock.

### 2.1. Java 8 API

`StampedLock` was introduced in Java 8. Core methods available in Java 8:
- `tryOptimisticRead()`, `validate(long)`.
- `readLock()`, `writeLock()`, `unlockRead(long)`, `unlockWrite(long)`, `unlock(long)`.
- `tryReadLock()`, `tryWriteLock()`, and timeout overloads.
- `tryConvertToReadLock(long)`, `tryConvertToWriteLock(long)`, `tryConvertToOptimisticRead(long)`.
- `readLockInterruptibly()` and `writeLockInterruptibly()`.

The helper methods `StampedLock.isReadLockStamp`, `isWriteLockStamp`, `isLockStamp`, and `isOptimisticReadStamp` were added in Java 10. The Java 8 example in this lesson does not use them.

## 3. What Is a Stamp?

Every successful acquire or conversion returns a `long` value called a *stamp*. The stamp represents the lock state/mode produced by that operation. When unlocking or converting, pass the matching stamp.

```java
StampedLock lock = new StampedLock();

long stamp = lock.writeLock();
try {
    updateSharedState();
} finally {
    lock.unlockWrite(stamp);
}
```

Rules:
- `readLock()` and `writeLock()` return a stamp used to release the lock.
- `tryReadLock()`/`tryWriteLock()` return 0 if they cannot acquire immediately.
- `tryOptimisticRead()` returns a non-zero stamp if no writer currently holds the write lock; if a writer holds the lock, it returns 0.
- `validate(0)` is always `false`.
- Optimistic read does not acquire a read lock, so never call `unlockRead` or `unlock` on an optimistic stamp.
- Never fabricate stamps, store stamps as long-lived business tokens, or use them for security authentication.

Stamps are not thread IDs or proof of ownership. `StampedLock` does not track owning threads; one thread can unlock a lock using a stamp acquired by another thread. Keep stamps local to each operation to avoid misuse.

## 4. The Optimistic Read Flow

Correct steps:

1. Call `tryOptimisticRead()`.
2. Copy required fields into local variables.
3. Call `validate(stamp)`.
4. If `true`, use the local values. If `false`, discard them and re-copy under `readLock()`.

```text
Reader                                  Writer
  |                                       |
  |-- tryOptimisticRead() ----------------|
  |-- copy x, y to locals                 |-- writeLock()
  |                                       |-- update x, y
  |-- validate(stamp)                     |-- unlockWrite()
  |   false                               |
  |-- discard candidate                   |
  |-- readLock() -------------------------|
  |   wait for writer to finish           |
  |-- copy x, y again                     |
  |-- unlockRead()                        |
  |-- use validated snapshot              |
```

A writer may update between the reader copying the two fields. The reader can transiently see old `x` and new `y`. When validation fails, the candidate must be discarded; fall back to acquiring the read lock, wait for the writer to finish, and copy again.

### 4.1. Code pattern

```java
long stamp = lock.tryOptimisticRead();

double currentX = x;
double currentY = y;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        currentX = x;
        currentY = y;
    } finally {
        lock.unlockRead(stamp);
    }
}

return new Snapshot(currentX, currentY);
```

If a writer already holds the write lock when `tryOptimisticRead()` is called, the stamp is 0. The reader may copy candidate values into locals, but `validate(0)` returns `false`, forcing fallback. If a writer starts after the stamp is issued, validation also fails.

### 4.2. What does validation guarantee?

`validate(stamp)` returns `true` if the lock has not been acquired in write mode since the stamp was issued. When validation succeeds, operations prior to the most recent write unlock have a happens-before relationship with actions after `tryOptimisticRead()` under the API's memory-consistency contract.

Validation **does not hold a lock into the future**. A writer can start immediately after `validate` returns `true`. Copied local primitives will not change, whereas a reference to a mutable object can still point to an object mutated later. Copy all needed data or use immutable objects.

### 4.3. Do not compute on an unvalidated candidate

The following is flawed by design:

```java
long stamp = lock.tryOptimisticRead();
double distance = Math.hypot(x, y);
if (!lock.validate(stamp)) {
    // distance was computed from data that may mix versions.
}
```

Instead, copy locals, validate, fall back if needed, and only then compute:

```java
long stamp = lock.tryOptimisticRead();
double currentX = x;
double currentY = y;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        currentX = x;
        currentY = y;
    } finally {
        lock.unlockRead(stamp);
    }
}
double distance = Math.hypot(currentX, currentY);
```

Never invoke callbacks, I/O, arbitrary external methods, or side effects inside an optimistic section. Only read and store local candidates until validation completes.

## 5. Object References, Arrays, and Mutable Data

Things get trickier when a field holds a reference:

```java
Config config = currentConfig;
int timeout = config.getTimeout();
String endpoint = config.getEndpoint();
```

If a writer can mutate the object or its internal fields, the reader can observe mixed versions. A single `validate` does not make a mutable object immutable.

Safe options:

1. **Immutable snapshot:** writer constructs a complete new immutable configuration object and publishes the reference under the write lock; reader copies the reference, validates, then uses the immutable object.
2. **Copy fields:** reader copies all needed fields into locals, validates, and re-reads under the read lock on failure.
3. **Read lock:** if iterating a collection, calling methods on mutable objects, or traversing a multi-level object graph, hold the read lock across the entire read.
4. **Specialized structures:** use immutable data structures or an `AtomicReference` if the update model fits.

Never iterate mutable arrays or collections inside an optimistic section if traversal depends on consistency or bounds. If you cannot safely copy and validate before use, use a read lock.

**Never assume fields read during an optimistic section are consistent.** The API docs warn they can be transiently inconsistent; use optimistic reads only when you understand the representation and how to validate it.

## 6. Writing Data with the Write Lock

Every writer of the same structure must use the same `StampedLock`. The write lock is exclusive:

```java
final class Point {
    private final StampedLock lock = new StampedLock();
    private double x;
    private double y;

    void move(double dx, double dy) {
        long stamp = lock.writeLock();
        try {
            x += dx;
            y += dy;
        } finally {
            lock.unlockWrite(stamp);
        }
    }
}
```

`writeLock()` can block. Always release with the matching stamp in `finally`. If an exception occurs between two updates, `finally` releases the lock **without rolling back** already-mutated fields. If invariants must hold even on failure, compute new state beforehand and publish once, or use an immutable state object.

### 6.1. No writer may bypass the lock

If any method writes `x` or `y` without acquiring the write lock, `validate` will not detect that write. Stamps reflect only the state of that **specific `StampedLock`**, not all heap writes. Never mix writers using `StampedLock` with writers using a separate `synchronized` lock unless governed by a higher-level protocol.

### 6.2. Non-reentrant

`StampedLock` is **not reentrant**. A thread holding the write lock must never call another method that attempts to acquire the same lock; it can deadlock waiting on itself. Avoid invoking callbacks or unknown external code inside critical sections. You can separate public lock-acquiring/releasing methods from clearly named private helpers called only when the lock is already held.

## 7. Falling Back to the Read Lock

Fallback is mandatory. If the stamp is 0 or `validate` returns `false`, acquire the read lock and copy all needed data again.

```java
Snapshot snapshot() {
    long stamp = lock.tryOptimisticRead();
    double currentX = x;
    double currentY = y;

    if (!lock.validate(stamp)) {
        stamp = lock.readLock();
        try {
            currentX = x;
            currentY = y;
        } finally {
            lock.unlockRead(stamp);
        }
    }
    return new Snapshot(currentX, currentY);
}
```

Never spin endlessly retrying lockless reads in an infinite loop. If a writer updates continuously, optimistic reads can fail repeatedly. Falling back to a read lock creates a protected read section; note however that `StampedLock` makes no strict fairness guarantee between readers and writers.

You may skip the optimistic copy when the stamp is 0:

```java
long stamp = lock.tryOptimisticRead();
double currentX;
double currentY;

if (stamp == 0L) {
    stamp = lock.readLock();
    try {
        currentX = x;
        currentY = y;
    } finally {
        lock.unlockRead(stamp);
    }
} else {
    currentX = x;
    currentY = y;
    if (!lock.validate(stamp)) {
        stamp = lock.readLock();
        try {
            currentX = x;
            currentY = y;
        } finally {
            lock.unlockRead(stamp);
        }
    }
}
```

The pattern that copies locals first and validates afterward is also valid as long as every candidate is discarded when the stamp is 0. Pick one consistent pattern that is easy to review.

### 7.1. Returning an immutable snapshot

```java
static final class Snapshot {
    final double x;
    final double y;

    Snapshot(double x, double y) {
        this.x = x;
        this.y = y;
    }
}
```

Callers can use the two values independently of future `Point` updates. Returning a reference to a shared mutable object defeats the meaning of a snapshot.

## 8. Converting Between Modes

`StampedLock` provides `tryConvertTo...` methods. These are **best-effort, non-blocking** conversions; if immediate conversion fails, they return 0.

| Method | Meaning |
| --- | --- |
| `tryConvertToWriteLock(stamp)` | Attempt to upgrade a stamp to a write lock |
| `tryConvertToReadLock(stamp)` | Attempt to convert to a read lock |
| `tryConvertToOptimisticRead(stamp)` | Attempt to release any held lock and convert to an optimistic observation |

### 8.1. Optimistic read followed by an update

```java
long stamp = lock.tryOptimisticRead();
double currentX = x;
double currentY = y;

if (!lock.validate(stamp)) {
    return; // Invalid candidate: re-read or restart.
}

if (currentX == 0.0 && currentY == 0.0) {
    long writeStamp = lock.tryConvertToWriteLock(stamp);
    if (writeStamp != 0L) {
        try {
            x = 1.0;
            y = 1.0;
        } finally {
            lock.unlockWrite(writeStamp);
        }
    } else {
        long retryStamp = lock.writeLock();
        try {
            // Initial condition may have changed by now.
            if (x == 0.0 && y == 0.0) {
                x = 1.0;
                y = 1.0;
            }
        } finally {
            lock.unlockWrite(retryStamp);
        }
    }
}
```

If conversion fails, the returned stamp is 0 and no write lock was granted. When acquiring the write lock along the fallback path, the original condition may have changed; recheck it under the write lock before writing.

### 8.2. Upgrading a read lock to a write lock

Never block waiting for a write lock while holding a read lock; two readers trying to upgrade simultaneously would deadlock each other. Try conversion first; if it fails, release the read lock, acquire the write lock, and recheck:

```java
long stamp = lock.readLock();
try {
    while (conditionStillTrue()) {
        long writeStamp = lock.tryConvertToWriteLock(stamp);
        if (writeStamp != 0L) {
            stamp = writeStamp;
            updateWhileWriteLocked();
            break;
        }

        lock.unlockRead(stamp);
        stamp = lock.writeLock();
        // Loop rechecks the condition under the write lock.
    }
} finally {
    lock.unlock(stamp);
}
```

Use this pattern only when you track precisely which mode `stamp` currently represents. Never call `writeLock()` while still holding a read lock.

## 9. Comparison with Other Mechanisms

| Mechanism | Concurrent Reads | Optimistic Read | Reentrant | Fairness |
| --- | --- | --- | --- | --- |
| `synchronized` | One thread in monitor | No | Yes | No fairness option |
| `ReentrantReadWriteLock` | Multiple readers | No optimistic stamp | Yes | Optional fair mode constructor |
| `StampedLock` | Multiple readers | Yes | No | No priority guarantee for readers/writers |

`StampedLock` does not implement `Lock` or `ReadWriteLock` directly because it requires stamps for acquire/release/conversion. It exposes `asReadLock()`, `asWriteLock()`, and `asReadWriteLock()` views when a `Lock`-style API is needed, though it does not offer all `ReentrantReadWriteLock` capabilities—for example, `Condition` is unsupported.

### 9.1. When is it worth using?

Consider it when the workload is clearly read-heavy, the optimistic section is short, only a few values are copied, validation/fallback is straightforward, and benchmarks show real contention reduction. Never pick it merely because "optimistic" sounds faster. If writers frequently invalidate readers or snapshots are complex, retries can cost more than a read lock.

### 9.2. When to choose another approach?

- `synchronized` for small critical sections and simple code.
- `ReentrantReadWriteLock` when reentrancy or fairness mode is needed.
- Immutable snapshots + `AtomicReference` when writers build a new state object and publish a single reference.
- Concurrent collections when the problem belongs to a collection rather than multi-field invariants.

## 10. Limitations and Caveats

- **Non-reentrant:** avoid nested acquisition on the same instance.
- **No ownership:** stamps are not bound to threads.
- **No fairness guarantee:** scheduling does not consistently favor readers or writers; try-methods are best-effort.
- **Not a security token:** stamps are finite, not cryptographically secure, and can wrap/repeat after long uptime.
- **Does not guard writers bypassing the lock:** every write must use the same lock instance.
- **Do not hold stamps long:** use for one short operation then validate/unlock/convert.
- **No side effects in optimistic reads:** never emit external data or mutate state from an unvalidated candidate.
- **Do not use monitoring methods for synchronization:** `isReadLocked()`, `isWriteLocked()`, `getReadLockCount()`, and `toString()` only reflect instantaneous observation; never substitute them for real acquire/validate.

## 11. Complete Java 8 Program

The demo uses a point with invariant `x == y` to construct a deterministic test interleaving. The writer acquires the write lock, updates `x`, and pauses before updating `y`. The reader obtains an optimistic stamp while the writer still holds the lock, copies candidate `(2,1)`, and then fails validation. The reader discards that candidate, waits for the read lock, and copies `(2,2)`.

Save as `StampedLockOptimisticReadDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.StampedLock;

public class StampedLockOptimisticReadDemo {
    static final class Snapshot {
        final double x;
        final double y;
        final boolean retriedUnderReadLock;
        final boolean optimisticStampWasZero;
        final boolean mixedCandidateDiscarded;

        Snapshot(double x, double y, boolean retriedUnderReadLock,
                 boolean optimisticStampWasZero,
                 boolean mixedCandidateDiscarded) {
            this.x = x;
            this.y = y;
            this.retriedUnderReadLock = retriedUnderReadLock;
            this.optimisticStampWasZero = optimisticStampWasZero;
            this.mixedCandidateDiscarded = mixedCandidateDiscarded;
        }

        @Override
        public String toString() {
            return "x=" + x + ", y=" + y;
        }
    }

    static final class Point {
        private final StampedLock lock = new StampedLock();
        private double x;
        private double y;

        Point(double x, double y) {
            this.x = x;
            this.y = y;
        }

        void move(double dx, double dy) {
            long stamp = lock.writeLock();
            try {
                x += dx;
                y += dy;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        Snapshot snapshot() {
            return snapshot(null);
        }

        private Snapshot snapshot(CountDownLatch copiedForTest) {
            long stamp = lock.tryOptimisticRead();
            boolean stampWasZero = stamp == 0L;

            double currentX = x;
            double currentY = y;
            boolean mixedCandidate = copiedForTest != null
                    && currentX != currentY;

            // Test hook: signal after copying, before validation.
            if (copiedForTest != null) {
                copiedForTest.countDown();
            }

            boolean valid = lock.validate(stamp);
            boolean retried = !valid;
            if (!valid) {
                stamp = lock.readLock();
                try {
                    currentX = x;
                    currentY = y;
                } finally {
                    lock.unlockRead(stamp);
                }
            }

            return new Snapshot(currentX, currentY, retried,
                    stampWasZero, mixedCandidate);
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        Point point = new Point(1.0, 1.0);
        Snapshot initial = point.snapshot();

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch writerPaused = new CountDownLatch(1);
        CountDownLatch allowWriterToFinish = new CountDownLatch(1);
        CountDownLatch readerCopied = new CountDownLatch(1);

        Snapshot recovered;
        Future<?> writer = null;
        Future<Snapshot> reader = null;

        try {
            writer = pool.submit(() -> {
                long stamp = point.lock.writeLock();
                try {
                    // The invariant in this demo is x == y.
                    point.x = 2.0;
                    writerPaused.countDown();
                    if (!allowWriterToFinish.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("writer gate timed out");
                    }
                    point.y = 2.0;
                } finally {
                    point.lock.unlockWrite(stamp);
                }
                return null;
            });

            require(writerPaused.await(2, TimeUnit.SECONDS),
                    "writer did not reach the controlled pause");

            reader = pool.submit(() -> point.snapshot(readerCopied));
            require(readerCopied.await(2, TimeUnit.SECONDS),
                    "reader did not copy its optimistic candidate");

            // The reader copied x=2 and y=1 while the writer owns
            // the write lock. Let the writer finish so the reader can
            // fall back to readLock and copy the consistent pair.
            allowWriterToFinish.countDown();

            recovered = reader.get(2, TimeUnit.SECONDS);
            writer.get(2, TimeUnit.SECONDS);
        } finally {
            allowWriterToFinish.countDown();
            pool.shutdownNow();
            if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("executor did not terminate");
            }
        }

        point.move(1.0, 1.0);
        Snapshot afterMove = point.snapshot();

        System.out.println("initial snapshot: " + initial);
        System.out.println("optimistic stamp was zero: "
                + recovered.optimisticStampWasZero);
        System.out.println("mixed candidate was discarded: "
                + recovered.mixedCandidateDiscarded);
        System.out.println("fallback used read lock: "
                + recovered.retriedUnderReadLock);
        System.out.println("validated snapshot: " + recovered);
        System.out.println("after normal write: " + afterMove);

        require(initial.x == 1.0 && initial.y == 1.0,
                "initial snapshot mismatch");
        require(recovered.optimisticStampWasZero,
                "expected zero stamp while writer held the lock");
        require(recovered.mixedCandidateDiscarded,
                "expected a mixed candidate during the controlled write");
        require(recovered.retriedUnderReadLock,
                "reader did not fall back to read lock");
        require(recovered.x == 2.0 && recovered.y == 2.0,
                "fallback did not return a consistent snapshot");
        require(afterMove.x == 3.0 && afterMove.y == 3.0,
                "write lock update was not applied consistently");
        System.out.println("Checks passed.");
    }
}
```

The `snapshot(CountDownLatch)` method is a private test hook solely to notify the test that the reader copied its candidate before allowing the writer to finish. The production API is `snapshot()`; never add latches or waits inside optimistic sections in production code.

### 11.1. Compile and Run

On JDK 9+ use `--release 8` to verify Java 8 source/API compatibility:

```bash
javac --release 8 StampedLockOptimisticReadDemo.java
java StampedLockOptimisticReadDemo
```

On JDK 8 use `javac StampedLockOptimisticReadDemo.java` then `java StampedLockOptimisticReadDemo`.

**Actual stdout verified on JDK 24:**

```text
initial snapshot: x=1.0, y=1.0
optimistic stamp was zero: true
mixed candidate was discarded: true
fallback used read lock: true
validated snapshot: x=2.0, y=2.0
after normal write: x=3.0, y=3.0
Checks passed.
```

### 11.2. Step-by-Step Explanation

1. The initial snapshot gets a valid optimistic stamp and returns `(1,1)`.
2. The writer acquires the write lock, changes `x` to 2, and holds the lock while waiting on the latch; `y` is still 1.
3. The reader calls `tryOptimisticRead()` while the writer holds the lock, receiving stamp 0. The reader copies candidate `(2,1)`.
4. The test opens the latch for the writer to finish; the writer updates `y=2` and unlocks.
5. `validate(0)` returns `false`. The reader discards candidate `(2,1)`, acquires the read lock, and re-copies `(2,2)`.
6. Next, a normal `move(1,1)` produces snapshot `(3,3)`.
7. Assertions confirm both invalidation and fallback occurred; `Checks passed` prints only when every check succeeds.

This is a controlled interleaving test using `CountDownLatch`, rather than relying on `Thread.sleep` or hoping the scheduler hits the race. Both writer and reader run on an executor, and `Future.get` has timeouts so the test never hangs indefinitely.

## 12. Testing `StampedLock` in Applications

| Scenario | Outcome to Verify |
| --- | --- |
| No writer during read | Optimistic stamp validates, snapshot is accurate |
| Writer holds write lock before optimistic read | Stamp 0, validation `false`, read lock fallback |
| Writer starts after stamp acquired | Validation `false`, candidate discarded |
| Writer updates multiple fields in one critical section | Reader never returns a torn/mixed snapshot |
| Writer throws an exception | Write lock still releases in `finally` |
| Optimistic read repeatedly invalidated | Finite fallback/retry or explicit policy |
| Conversion to write lock fails | Never writes without write lock; rechecks after acquiring |
| Many concurrent readers | No data mutated by readers |
| A writer bypasses `StampedLock` | Tests detect broken synchronization protocol |
| Nested lock usage | No deadlock from assuming reentrancy |

Interleaving tests should use latches/barriers instead of `sleep`. When verifying memory-model behavior across JVMs/CPUs or hunting rare races, use stress testing or JCStress as appropriate. One passing unit test does not prove all interleavings are bug-free.

## 13. Measure Performance Before Choosing

Optimistic reads can lower contention in read-heavy workloads, yet effectiveness depends on read/write ratio, write-lock hold duration, number of fields copied, validation cost, fallback rate, thread count, and snapshot allocation cost.

Benchmark with representative workloads, warm-up, and multiple iterations; JMH is well suited for JVM microbenchmarks. Compare `synchronized`, `ReentrantReadWriteLock`, `StampedLock`, and immutable snapshots/`AtomicReference` when the data model allows. Measure throughput, latency percentiles, fallback rate, and writer wait time. If writers frequently invalidate readers, the optimistic path may bring no benefit.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using candidate before validating | Inconsistent snapshot | Use local values only after validation |
| Thinking `tryOptimisticRead` holds a read lock | Writer still runs concurrently | Stamp is an observation, not a lock |
| Not falling back when stamp is 0 | Unvalidated snapshot | If `validate` is `false`, acquire `readLock` and re-copy |
| Calling `unlockRead` on an optimistic stamp | Corrupt lock state | Optimistic reads need no unlock |
| Reading fields again after validation | Reads can span different versions | Copy all needed fields into locals |
| Reading mutable object and using it after validate | Object can change post-validation | Immutable snapshot or read lock |
| A writer bypasses the same `StampedLock` | `validate` misses that write | Every writer uses the same lock instance |
| Holding locks across I/O or callbacks | Contention, deadlock risk | Keep critical sections short |
| Assuming `StampedLock` is reentrant | Can self-deadlock | Avoid nested acquisition |
| Upgrading read lock via `writeLock` while holding read | Can deadlock | Use `tryConvert` or release/reacquire/recheck |
| Ignoring `tryConvert` return value | Writing without write lock | Check returned stamp is non-zero |
| Not rechecking after reacquiring write lock | Decision based on stale state | Recheck predicate under write lock |
| Using stamp as a security token | Not cryptographically secure | Use real authentication |
| Using `isReadLocked` for synchronization decisions | State can change right after reading | Use real acquire/validate |
| Choosing solely because "optimistic" sounds fast | Can be slower under write contention | Benchmark realistic workloads |

## 15. Java 8 APIs vs. Later Releases

All components in the demo exist in Java 8: `StampedLock`, `tryOptimisticRead`, `validate`, `readLock`, `writeLock`, `unlockRead`, `unlockWrite`, `CountDownLatch`, `ExecutorService`, and `Future.get(timeout)`.

Helper methods `isReadLockStamp`, `isWriteLockStamp`, `isLockStamp`, and `isOptimisticReadStamp` were added in Java 10. Do not use them in source compiled for Java 8. The program above uses only Java 8 APIs.

## 16. Official Documentation

- [Oracle Java SE 8 — StampedLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html): Java 8 API, optimistic read, validate, stamps, and conversions.
- [Oracle Java SE 26 — StampedLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): current semantics, memory synchronization, non-reentrant behavior, scheduling, and stamp limits.
- [Java Language Specification — Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): Java Memory Model and happens-before.
- [Oracle Java SE 26 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): comparison with read/write locking and fair mode.
- [OpenJDK — StampedLock source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/util/concurrent/locks/StampedLock.java): implementation and notes on optimistic reads.

**Key takeaway:** Optimistic reads do not lock writers out. The reader copies data into local variables and validates the stamp; if validation fails or the stamp is 0, it must discard the candidate and re-read under a read lock. Every writer must use the same `StampedLock`. Choose this mechanism for short, read-heavy, verifiable snapshots, and benchmark before adopting in production.