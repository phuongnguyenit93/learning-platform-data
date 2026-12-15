# StampedLock: `tryOptimisticRead`, Copying Data, and `validate`

`StampedLock` belongs to `java.util.concurrent.locks`, was introduced in **Java 8**, and remains supported in current Java. Besides `readLock()` and `writeLock()`, it offers an **optimistic read** mechanism via `tryOptimisticRead()` and `validate(stamp)`, aimed at reducing locking overhead when there are many short reads and few writes.

However, optimistic reading is **not "lock-free reading that is always safe"**. The proper workflow is: **obtain stamp → copy all required fields into local variables → validate → use only validated copies**; if validation fails, **discard all old values, acquire a read lock, re-copy, and unlock in `finally`**.

This lesson focuses specifically on `tryOptimisticRead`, copying data, and `validate`: Javadoc contracts, multi-field consistency, memory visibility, mutable objects and arrays, immutable snapshots, writer protocols, interleaving tests, real-world pitfalls, and seven standalone Java 17+ programs with verified stdout. Core `StampedLock` APIs have existed since Java 8; examples using `record` explicitly note the Java 17 requirement.

## 1. A pair of values can be read "torn"

Suppose an application stores coordinates `x` and `y`. A writer updates the pair on each move; a reader wants to compute the distance from **an actual position**. If both variables are simply read without synchronization, the reader can observe:

```text
Before write: (x=1, y=1)
Reader reads x=1
Writer updates (x=9, y=9)
Reader reads y=9
Result held by reader: (1,9) — a pair that was never published
```

For logical state spanning multiple fields, **each individual field read** is not a transaction. Even if the individual fields are primitives or `volatile`, you cannot infer that their combination represents the same point in time.

This can be solved with `readLock`: the reader holds the lock while copying, and writers wait. But when reads occur densely and writes are rare, repeatedly acquiring and releasing read locks can create unnecessary contention. `tryOptimisticRead` enables a faster path **if the obtained copy actually passes `validate`**.

## 2. Three modes of `StampedLock`

| Mode | Acquired via | Actually holds a lock? | Completion |
| --- | --- | --- | --- |
| Write | `writeLock()` | Yes, exclusive | `unlockWrite(writeStamp)` |
| Read | `readLock()` | Yes, non-exclusive among readers | `unlockRead(readStamp)` |
| Optimistic read | `tryOptimisticRead()` | **No**; writers can still enter | No unlock; call `validate(stamp)` |

All three modes use a `long` value called a **stamp**. It is a lock/observation token, **not a UTC timestamp, thread ID, business version number, or cryptographic key**. Never store stamps in a database or pass them to a different `StampedLock` for validation.

`StampedLock` is a utility for thread-safe components and is **non-reentrant**. It does not promise a fixed fairness policy between readers/writers and does not directly implement `Lock`/`ReadWriteLock`. Views `asReadLock()`, `asWriteLock()`, and `asReadWriteLock()` exist if only the corresponding lock operations are needed.

## 3. Contract of `tryOptimisticRead()`

```java
long stamp = lock.tryOptimisticRead();
```

- Returns `0L` if a write lock is currently held at the time of the call.
- Returns a nonzero stamp for later checking if no writer holds the write lock at that moment.
- Does not block waiting like `readLock()`.
- Does not **prevent** another writer from acquiring the write lock immediately afterward.
- Does not guarantee subsequent field reads are consistent prior to validation.
- Does not grant a read stamp that can be passed to `unlockRead`.

Counterexample:

```java
long stamp = lock.tryOptimisticRead();
return new Snapshot(x, y); // No validate: WRONG!
```

This snippet is inside a class declaring `lock`, `x`, `y`, and type `Snapshot`. A nonzero stamp only means **at the moment the stamp was issued** no write lock was held; the reads can overlap an update.

## 4. Copy data **before** validating

Standard pattern for two primitive fields:

```java
long stamp = lock.tryOptimisticRead();
double a = x;
double b = y;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        a = x;
        b = y;
    } finally {
        lock.unlockRead(stamp);
    }
}

return new Snapshot(a, b);
```

This is an illustrative method body. Only when `validate` is true may **the local copies `a` and `b` captured before `validate`** be used. If false, **discard both `a` and `b`**; re-read all fields under the read lock rather than keeping part of the earlier data.

You can even skip loading fields when the stamp is already zero:

```java
long stamp = lock.tryOptimisticRead();
double a = 0.0, b = 0.0;

if (stamp != 0L) {
    a = x;
    b = y;
}
if (stamp == 0L || !lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        a = x;
        b = y;
    } finally {
        lock.unlockRead(stamp);
    }
}
// Use a, b only after one of the two paths succeeds.
```

The initial zeros are only temporary locals; they must never be returned before validation succeeds.

## 5. What does `validate(stamp)` actually check?

For a valid optimistic stamp issued by **that exact `StampedLock`**, `validate` returns true if **no write lock has been acquired since the stamp was issued**. It **is always false** for stamp 0.

| Scenario | Can the optimistic snapshot be used? |
| --- | --- |
| No writer acquired a write lock during the read, `validate` is true | Yes, use the loaded copies |
| A writer acquired **and already released** the write lock before `validate` | No: `validate` is false |
| A writer currently holds the write lock at `validate` | No: `validate` is false |
| Initial stamp was zero | No: `validate` is false |
| A new writer appears **after** validation succeeded | The prior copy remains a validated result; shared fields may continue changing |

Crucial point: `validate` does not merely ask "is a writer holding the lock **right now**?". A writer intervening between the stamp and `validate` invalidates the stamp **even if it has already released the write lock**.

**Validation is not business validation** like "`x >= 0`" or "is price allowed to be negative". If inputs are invalid by business rules, check that separately after obtaining a valid snapshot.

## 6. Memory visibility and happens-before

Javadoc describes the synchronization contract of `StampedLock`. Appropriate lock/unlock operations have memory effects like Java locks. For optimistic reads, actions occurring prior to a related write-lock release are guaranteed an appropriate happens-before relationship with actions after `tryOptimisticRead` **when `validate` succeeds**.

```text
Writer:
  writeLock -> update x,y -> unlockWrite
                                   |
Reader:
  tryOptimisticRead -> copy x,y -> validate == true
                                   |
                               use local data
```

This illustrates API logic, not a strict CPU instruction ordering description. If `validate` is false, **unlocked copies have no consistency guarantee** and must be discarded or handled via another proven protocol.

**All writers must obey the same lock.** A thread mutating `x` or `y` **without acquiring that object's `writeLock`** will not be detected as a writer by `validate` under this protocol, even if you add `volatile` variables.

## 7. Mistake: validating first, then reading

Counterexample:

```java
long stamp = lock.tryOptimisticRead();
if (lock.validate(stamp)) {
    return new Snapshot(x, y); // WRONG
}
```

If a writer enters **after** `validate` and before the reader loads both `x`/`y`, the copy can be torn. Validation examines only the **past** interval.

Second counterexample:

```java
long stamp = lock.tryOptimisticRead();
double a = x, b = y;
if (lock.validate(stamp)) {
    return Math.hypot(x, y); // WRONG: reading shared fields again.
}
```

The right way is `Math.hypot(a,b)`. After `validate`, use local values or an immutable snapshot; **never re-read shared fields** as if `validate` created a read lock for the future.

If computation is heavy, perform it **after validation** so you do not compute only to discard when a writer intervenes. Avoid I/O, logging, and side-effecting callbacks inside an unvalidated optimistic region.

## 8. Complete example: `Point` reading coordinates optimistically

Create `PointSnapshotDemo.java`:

```java
import java.util.concurrent.locks.StampedLock;

public class PointSnapshotDemo {
    record Snapshot(double x, double y, boolean optimistic) {}

    static final class Point {
        private final StampedLock lock = new StampedLock();
        private double x;
        private double y;

        Point(double x, double y) {
            this.x = x;
            this.y = y;
        }

        void set(double a, double b) {
            long stamp = lock.writeLock();
            try {
                x = a;
                y = b;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        Snapshot snapshot() {
            long stamp = lock.tryOptimisticRead();
            double localX = x;
            double localY = y;

            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    localX = x;
                    localY = y;
                } finally {
                    lock.unlockRead(stamp);
                }
                return new Snapshot(
                        localX, localY, false);
            }

            return new Snapshot(
                    localX, localY, true);
        }

        double distance() {
            Snapshot s = snapshot();
            return Math.hypot(s.x(), s.y());
        }
    }

    public static void main(String[] args) {
        Point p = new Point(3.0, 4.0);
        Snapshot s = p.snapshot();

        System.out.println(
                "initial = " + s.x() + "," + s.y());
        System.out.println(
                "initial optimistic = " + s.optimistic());
        System.out.println("distance = " + p.distance());

        p.set(6.0, 8.0);
        Snapshot after = p.snapshot();

        System.out.println(
                "after move = " +
                        after.x() + "," + after.y());
        System.out.println(
                "after distance = " + p.distance());
    }
}
```

```bash
javac -encoding UTF-8 PointSnapshotDemo.java
java PointSnapshotDemo
```

```text
initial = 3.0,4.0
initial optimistic = true
distance = 5.0
after move = 6.0,8.0
after distance = 10.0
```

This example has no concurrent writers, so optimistic reading succeeds. In practice, the fallback path must be expected. `distance` computes only from the validated `Snapshot`.

**Versions:** `record` is a Java 16+ feature; the example is written for Java 17+. On Java 8, replace the record with an immutable class with `final` fields and getters; `StampedLock` and the copy/validate protocol are already available.

## 9. A writer intervening between two field reads

To observe the difference, fix the sequence:

1. Reader obtains a stamp and reads `x=1`.
2. Writer runs under `writeLock`, changing both `x` and `y` to 9.
3. Reader waits for the writer to finish and then reads `y=9`.
4. The optimistic copy becomes `(1,9)`.
5. `validate(stamp)` returns false.
6. Reader acquires `readLock` and re-copies `(9,9)`.

The program uses `Future.get(timeout)` to ensure the writer has finished before the reader reads `y`. Never use `Thread.sleep(100)` to guess scheduling. This is a **deterministic interleaving test**, complementing randomized stress tests.

## 10. Complete example: invalidation then fallback

Create `WriterInterferenceDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.StampedLock;

public class WriterInterferenceDemo {
    static final class Pair {
        final StampedLock lock = new StampedLock();
        int x = 1;
        int y = 1;

        void write(int value) {
            long stamp = lock.writeLock();
            try {
                x = value;
                y = value;
            } finally {
                lock.unlockWrite(stamp);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Pair p = new Pair();
        ExecutorService pool =
                Executors.newSingleThreadExecutor();

        try {
            long stamp = p.lock.tryOptimisticRead();
            int localX = p.x;

            Future<?> write =
                    pool.submit(() -> p.write(9));
            write.get(2, TimeUnit.SECONDS);

            int localY = p.y;
            boolean valid = p.lock.validate(stamp);

            System.out.println(
                    "unvalidated pair = " +
                            localX + "," + localY);
            System.out.println(
                    "optimistic valid = " + valid);

            if (!valid) {
                long r = p.lock.readLock();
                try {
                    localX = p.x;
                    localY = p.y;
                } finally {
                    p.lock.unlockRead(r);
                }
            }

            System.out.println(
                    "validated pair = " +
                            localX + "," + localY);
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 WriterInterferenceDemo.java
java WriterInterferenceDemo
```

```text
unvalidated pair = 1,9
optimistic valid = false
validated pair = 9,9
```

`unvalidated pair` appears only in an **illustrative error-demonstration snippet**, not as a value allowed to be published in a real application. Operations like logging, service calls, or side-effecting computations **must never use an unvalidated copy**. If validation fails, the copy must be completely discarded.

Note that the writer **already released** `writeLock` before `validate`, yet the stamp is still invalid. The `validate` contract checks any write lock acquired since the stamp was issued.

## 11. Zero stamp: a normal case

If a writer holds the write lock, `tryOptimisticRead()` returns 0 and `validate(0L)` is false. Do not do:

```java
long stamp;
while ((stamp = lock.tryOptimisticRead()) == 0L) {
    // ANTI-PATTERN: busy-spin, no progress guarantee.
}
```

This is a snippet in a method with `StampedLock lock`. If a snapshot is needed, falling back to `readLock()` is usually better. If blocking is disallowed, choose a design with deadlines/`tryReadLock` or separate immutable snapshots.

Never call `unlockRead(0L)` or `unlockRead(optimisticStamp)`. No read lock is held by `tryOptimisticRead`.

## 12. Complete example: zero stamp and `readLock`

Create `ZeroStampDemo.java`:

```java
import java.util.concurrent.locks.StampedLock;

public class ZeroStampDemo {
    public static void main(String[] args) {
        StampedLock lock = new StampedLock();

        long writeStamp = lock.writeLock();
        long optimistic;

        try {
            optimistic = lock.tryOptimisticRead();

            System.out.println(
                    "stamp zero while writer holds = " +
                            (optimistic == 0L));
            System.out.println(
                    "validate zero = " +
                            lock.validate(optimistic));
        } finally {
            lock.unlockWrite(writeStamp);
        }

        long r = lock.readLock();
        try {
            System.out.println(
                    "fallback read acquired = " + (r != 0L));
        } finally {
            lock.unlockRead(r);
        }

        long optimisticAfter = lock.tryOptimisticRead();

        System.out.println(
                "stamp nonzero afterwards = " +
                        (optimisticAfter != 0L));
        System.out.println(
                "validate afterwards = " +
                        lock.validate(optimisticAfter));
    }
}
```

```bash
javac -encoding UTF-8 ZeroStampDemo.java
java ZeroStampDemo
```

```text
stamp zero while writer holds = true
validate zero = false
fallback read acquired = true
stamp nonzero afterwards = true
validate afterwards = true
```

The program holds `writeLock` and only **tries optimistic** on the same thread (non-blocking). It then releases `writeLock` before acquiring `readLock`; trying to acquire `readLock` while still holding `writeLock` on the same thread could self-deadlock because `StampedLock` is **non-reentrant**.

## 13. Why are mutable objects/arrays more dangerous than primitives?

`StampedLock` Javadoc warns that unvalidated optimistic reads can observe **wildly inconsistent** data. If you read an object reference and dereference into a field/method or array element, an error can happen **before `validate`**:

```java
long stamp = lock.tryOptimisticRead();
Node local = head;
int nextValue = local.next.value; // DANGEROUS!
if (lock.validate(stamp)) {
    return nextValue;
}
```

This is a counterexample with `Node` and `head` belonging to a class. A writer can replace `head`/`next` while the reader is traversing, causing a `NullPointerException` or a temporarily invalid structural state. If an exception happens before `validate`, a false `validate` cannot "retract" the exception.

Similarly, calling `list.size()` then `list.get(index)` on a mutable `ArrayList` inside an optimistic region can be unsafe when a writer mutates the list. Never assume "`validate` afterward will fix it".

Solutions:
- **Optimistically copy only a single reference to an immutable snapshot**, validate, and only then access its contents.
- **Hold a real read lock** while cloning/traversing mutable arrays, lists, maps, or object graphs.
- Use optimistic techniques on complex structures only when you have proven each operation can tolerate inconsistent states.

## 14. Immutable snapshot: copy reference then validate

A useful pattern is having the writer create an object that is **immutable after publication** and swap the reference inside `writeLock`:

```java
record Config(String name, int lower, int upper) {}

Config snapshot() {
    long stamp = lock.tryOptimisticRead();
    Config local = current;

    if (!lock.validate(stamp)) {
        stamp = lock.readLock();
        try {
            local = current;
        } finally {
            lock.unlockRead(stamp);
        }
    }
    return local;
}
```

This snippet belongs to a class with `Config current` and `StampedLock lock`. In the optimistic region, only **copy the reference**; do not invoke methods on the object. After validation succeeds, using fields of the immutable `Config` is safe against future updates because the old object is never mutated again.

**Important condition:** if `Config` has a mutable array/list member and lets it escape, the record is only shallowly immutable. You need defensive copies or truly immutable types.

If the entire state is swapped via **a single immutable reference** and no other operations need locking together, `volatile Config current` or `AtomicReference<Config>` can be a simpler solution than `StampedLock`.

## 15. Complete example: published immutable `Config`

Create `ImmutableConfigDemo.java`:

```java
import java.util.Objects;
import java.util.concurrent.locks.StampedLock;

public class ImmutableConfigDemo {
    record Config(String name, int lower, int upper) {}

    static final class Store {
        private final StampedLock lock =
                new StampedLock();
        private Config current =
                new Config("v1", 1, 3);

        Config snapshot() {
            long stamp = lock.tryOptimisticRead();
            Config local = current;

            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    local = current;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return local;
        }

        void publish(Config next) {
            Objects.requireNonNull(next);
            long stamp = lock.writeLock();
            try {
                current = next;
            } finally {
                lock.unlockWrite(stamp);
            }
        }
    }

    public static void main(String[] args) {
        Store s = new Store();
        Config old = s.snapshot();
        s.publish(new Config("v2", 2, 6));
        Config current = s.snapshot();

        System.out.println(
                "old = " + old.name() + ":" +
                        old.lower() + ".." + old.upper());
        System.out.println(
                "current = " + current.name() + ":" +
                        current.lower() + ".." + current.upper());
        System.out.println(
                "old unchanged = " +
                        old.name().equals("v1"));
        System.out.println(
                "new object = " + (old != current));
    }
}
```

```bash
javac -encoding UTF-8 ImmutableConfigDemo.java
java ImmutableConfigDemo
```

```text
old = v1:1..3
current = v2:2..6
old unchanged = true
new object = true
```

`old` and `current` coexist: the writer swaps the reference rather than mutating the old object. Java 17 `record` is simply a concise syntax; on Java 8 use a `final` class and `final` fields with the same discipline. Do not invoke getters of mutable objects inside an optimistic section prior to `validate`.

## 16. Copying arrays: copy **contents**, not just the reference

Wrong:

```java
long stamp = lock.tryOptimisticRead();
int[] copy = values;
if (lock.validate(stamp)) {
    return copy; // Exposes internal array!
}
```

`int[] copy = values` copies only the reference, not the elements. If the caller mutates the returned array, they alter state **without going through `writeLock`**, breaking all `StampedLock` assumptions. Even if `validate` is true, a writer can mutate the array after `validate`.

For a mutable array, the easiest approach to verify is copying **under a read lock**:

```java
int[] safeCopy() {
    long stamp = lock.readLock();
    try {
        return values.clone();
    } finally {
        lock.unlockRead(stamp);
    }
}
```

This is an illustrative method with fields `lock`/`values`. You should also defensively copy when **receiving** an array from a caller; otherwise the caller retains a reference and can mutate internal state externally.

An array of primitives clones each element value. For an array containing mutable objects, `clone` is only a **shallow copy**, still requiring immutable elements, deep copying, or another protocol.

## 17. Complete example: two-way defensive copy

Create `DefensiveArrayDemo.java`:

```java
import java.util.Arrays;
import java.util.concurrent.locks.StampedLock;

public class DefensiveArrayDemo {
    static final class Store {
        private final StampedLock lock = new StampedLock();
        private int[] nums = {1, 2, 3};

        int[] copy() {
            long stamp = lock.readLock();
            try {
                return nums.clone();
            } finally {
                lock.unlockRead(stamp);
            }
        }

        void replace(int[] values) {
            int[] safe = values.clone();
            long stamp = lock.writeLock();
            try {
                nums = safe;
            } finally {
                lock.unlockWrite(stamp);
            }
        }
    }

    public static void main(String[] args) {
        Store s = new Store();
        int[] snap = s.copy();
        snap[0] = 99;

        System.out.println(
                "caller copy = " + Arrays.toString(snap));
        System.out.println(
                "internal after edit = " +
                        Arrays.toString(s.copy()));

        int[] src = {5, 6};
        s.replace(src);
        src[0] = 77;

        System.out.println(
                "internal after source edit = " +
                        Arrays.toString(s.copy()));
    }
}
```

```bash
javac -encoding UTF-8 DefensiveArrayDemo.java
java DefensiveArrayDemo
```

```text
caller copy = [99, 2, 3]
internal after edit = [1, 2, 3]
internal after source edit = [5, 6]
```

Choosing `readLock` for `clone` is deliberate. **Do not force optimistic reads onto every structure**: if dereferencing a mutable array or traversing a collection before `validate` cannot tolerate intermediate states, `readLock` is clearer and safer.

## 18. A true `validate` does not protect dereferencing **afterward**

Counterexample:

```java
long stamp = lock.tryOptimisticRead();
List<Item> local = sharedList;

if (lock.validate(stamp)) {
    return local.get(0); // May race with a writer AFTER validate.
}
```

This is a non-standalone snippet with `Item` and `sharedList` belonging to a class. A true `validate` checks only that **before `validate`** no writer acquired `writeLock`. A writer can still mutate the list **immediately after `validate`**; calling `list.get(0)` is no longer protected.

Therefore, only:
- Primitive copies taken before `validate`.
- References to **truly immutable** objects published under the proper protocol.
- Data protected by an actively held read lock or its own thread-safety mechanism.

are appropriate for snapshot results. Never confuse "checked the reference" with "every subsequent operation on the mutable object is safe".

## 19. Writers must update the full invariant within **one** write lock

Correct pattern:

```java
void updatePair(int nextX, int nextY) {
    long stamp = lock.writeLock();
    try {
        x = nextX;
        y = nextY;
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

This is an illustrative method. If a writer acquires `writeLock` to update `x`, **releases**, and acquires `writeLock` a second time to update `y`, a reader can obtain an optimistic stamp **between the two locks**. At that instant, state is only half-updated, yet `validate` returns true if no new `writeLock` intervenes during the reader's observation.

Thus, `StampedLock` protects **designed critical sections**, without knowing which business invariants need atomicity. All logically coupled updates must be grouped into a single write-lock section.

Likewise, never let any code path mutate `x`/`y` directly outside the lock; validation cannot protect against off-protocol writers.

## 20. Concurrency tests should verify invariants, not just throughput

A useful test should:
- Have a writer update two fields under the same `writeLock`.
- Have two or more readers try optimistic snapshots with fallback.
- Assert every returned snapshot satisfies the invariant, e.g., `a == b`.
- Await tasks with `Future.get` so worker exceptions are not missed.
- Not assert fixed counts of `validate` successes/fallbacks because scheduling varies.

Stress tests increase bug-finding odds, but are **not formal proofs** of all interleavings. A test like `WriterInterferenceDemo` is also essential because it forces the writer to intervene inside the target window rather than relying on chance.

## 21. Complete example: one writer and two readers

Create `ConcurrentInvariantDemo.java`:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.locks.StampedLock;

public class ConcurrentInvariantDemo {
    static final class Pair {
        private final StampedLock lock = new StampedLock();
        private int a;
        private int b;

        void update(int n) {
            long stamp = lock.writeLock();
            try {
                a = n;
                b = n;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        int[] snapshot() {
            long stamp = lock.tryOptimisticRead();
            int a0 = a;
            int b0 = b;

            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    a0 = a;
                    b0 = b;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return new int[] {a0, b0};
        }
    }

    public static void main(String[] args) throws Exception {
        Pair p = new Pair();
        ExecutorService pool =
                Executors.newFixedThreadPool(3);
        CountDownLatch go = new CountDownLatch(1);
        AtomicInteger invalid = new AtomicInteger();

        try {
            Future<?> writer = pool.submit(() -> {
                try {
                    go.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new RuntimeException(ex);
                }

                for (int i = 1; i <= 10_000; i++) {
                    p.update(i);
                }
            });

            List<Future<?>> readers = new ArrayList<>();

            for (int j = 0; j < 2; j++) {
                readers.add(pool.submit(() -> {
                    try {
                        go.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(ex);
                    }

                    for (int i = 0; i < 15_000; i++) {
                        int[] v = p.snapshot();

                        if (v[0] != v[1]) {
                            invalid.incrementAndGet();
                        }
                    }
                }));
            }

            go.countDown();
            writer.get(5, TimeUnit.SECONDS);

            for (Future<?> reader : readers) {
                reader.get(5, TimeUnit.SECONDS);
            }

            System.out.println(
                    "invariant violations = " +
                            invalid.get());

            int[] last = p.snapshot();
            System.out.println(
                    "final values = " +
                            last[0] + "," + last[1]);
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 ConcurrentInvariantDemo.java
java ConcurrentInvariantDemo
```

```text
invariant violations = 0
final values = 10000,10000
```

The writer updates from 1 to 10000. Two readers take 15000 snapshots each. The number of fallbacks is non-deterministic, yet both paths return data consistent with the lock contract. Final output is deterministic after awaiting all futures.

The return value is `new int[]{a0,b0}` — a fresh array from locals, not exposing a shared mutable array. To optimize allocations, an immutable result `record` could be used instead of an array without changing the protocol.

## 22. Managing read/write stamps properly

`readLock()` and `writeLock()` return stamps of different modes. Locks must be released in `finally`:

```java
long readStamp = lock.readLock();
try {
    // Read fields under lock.
} finally {
    lock.unlockRead(readStamp);
}
```

```java
long writeStamp = lock.writeLock();
try {
    // Mutate all related fields.
} finally {
    lock.unlockWrite(writeStamp);
}
```

These are snippets inside methods. **Optimistic stamps do not need unlocking**; `validate` does not act as an unlock because no read lock is held. Never pass an optimistic stamp to `unlockRead`.

Even though `StampedLock` lacks per-thread ownership like some other locks, applications must still follow stamp and lifecycle rules. Never reuse an unlocked stamp, fabricate stamps, or pass stamps between locks.

## 23. Non-reentrant: avoiding self-deadlock

**`StampedLock` is non-reentrant**, meaning it **cannot be re-entered**. A method holding a write lock that calls another method also acquiring `writeLock` on the same object can block on itself forever. A thread holding `readLock` and calling `writeLock` directly also risks self-deadlock.

`tryConvertToWriteLock(stamp)` exists to **attempt** converting from read/optimistic to write mode under current conditions. If conversion is not possible, the method returns zero. When holding `readLock` and needing to write, one pattern is to attempt conversion; if it fails, release the read lock, acquire `writeLock`, and **re-check the business condition** because state may have changed between the two locks.

Do not run callbacks, arbitrary logging, or methods that might acquire locks themselves inside a lock-holding region. For simple snapshot functionality, **lock conversion is unnecessary**; use only optimistic `validate`/fallback.

## 24. Complete example: unlocking in `finally` and converting

Create `StampReleaseDemo.java`:

```java
import java.util.concurrent.locks.StampedLock;

public class StampReleaseDemo {
    static final class Counter {
        final StampedLock lock = new StampedLock();
        int count = 2;

        int readEvenOnError() {
            long stamp = lock.readLock();
            try {
                throw new IllegalArgumentException("bad");
            } finally {
                lock.unlockRead(stamp);
            }
        }

        void setAtLeast(int min) {
            long stamp = lock.readLock();
            try {
                while (count < min) {
                    long next =
                            lock.tryConvertToWriteLock(stamp);

                    if (next != 0L) {
                        stamp = next;
                        count = min;
                        break;
                    }

                    lock.unlockRead(stamp);
                    stamp = lock.writeLock();
                }
            } finally {
                lock.unlock(stamp);
            }
        }
    }

    public static void main(String[] args) {
        Counter c = new Counter();

        try {
            c.readEvenOnError();
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "exception = " +
                            ex.getClass().getSimpleName());
        }

        System.out.println(
                "read lock released = " +
                        !c.lock.isReadLocked());

        c.setAtLeast(5);
        c.setAtLeast(3);

        System.out.println("counter = " + c.count);
        System.out.println(
                "write lock released = " +
                        !c.lock.isWriteLocked());
    }
}
```

```bash
javac -encoding UTF-8 StampReleaseDemo.java
java StampReleaseDemo
```

```text
exception = IllegalArgumentException
read lock released = true
counter = 5
write lock released = true
```

When `tryConvertToWriteLock` succeeds, the new stamp must be stored in `stamp` so it unlocks in the right mode. When it fails, the code releases the read lock before acquiring the write lock and re-checks the `while` loop condition.

When a critical section throws an exception, `finally` still runs to release the lock. Production code must additionally analyze interruption/deadlines/ownership; this example demonstrates only the stamp API.

## 25. `volatile`, snapshot consistency, and writer discipline

`volatile int x` and `volatile int y` guarantee certain **per-field** visibility conditions, but do not form an **atomic pair snapshot**. A writer can still update `x` then `y`, with a reader observing them at two different times.

Conversely, if all writers use `writeLock` and readers use optimistic `validate` or `readLock` as described, **it is not mandatory to mark every primitive field `volatile`** solely for the pattern to have proper memory visibility. `StampedLock`'s own synchronization contract provides that when used correctly.

Never skip `writeLock` on a code path hoping `validate` will detect it anyway. `validate`'s condition concerns **write lock acquisition**, not arbitrary memory writes happening off-protocol.

If state is just a single immutable reference, consider `AtomicReference`/`volatile` instead to reduce complexity, while ensuring the underlying object is **truly immutable**.

## 26. Blocking fallback and performance

`tryOptimisticRead` does not block, but **the `readLock()` fallback can wait** when a writer holds the write lock. If code runs on an event loop or a thread that must not block:
- Design a quick-try API returning a "busy" status.
- Use `tryReadLock(timeout, TimeUnit)` with a valid timeout.
- Use `readLockInterruptibly()` if waiting must respond to interruption.
- Prefer an immutable snapshot reference if the model fits.
- Do not retry/spin infinitely when writers are continuously active.

`StampedLock` makes no specific fairness guarantee; tasks may wait depending on scheduling. Define performance goals and benchmark rather than assuming optimistic is always better.

Compare realistically against `synchronized`, `ReentrantReadWriteLock`, `AtomicReference`, or a concurrent collection. Measure latency, throughput, fallback rate, CPU, and read/write contention under a representative workload. For JVM microbenchmarks, use JMH to avoid misleading results from JIT warm-up, dead-code elimination, and scheduling.

## 27. Common mistakes

| Mistake | Consequence | Right way |
| --- | --- | --- |
| Copy `x/y` then return without `validate` | Data can be torn | Copy → `validate` |
| `validate` before copying | Writer can appear after `validate` | `validate` **after** final copy |
| `validate` true then re-read shared `x/y` | Future reads are unlocked | Use locals only |
| `validate` false yet keep one old field | Mixed snapshot | Re-copy **everything** inside `readLock` |
| Stamp zero yet still use optimistic data | No valid stamp | Fall back |
| Call `unlockRead` on optimistic stamp | No read lock held | Never unlock optimistic |
| Use stamp from another `StampedLock` | No contract | Stamp must match same lock |
| Dereference mutable `Node` before `validate` | Possible NPE / inconsistent state | `readLock` or immutable object |
| Copy array reference thinking it copies data | Array remains mutable | Clone under `readLock` |
| Return internal mutable list/array to caller | Caller bypasses lock | Defensive copy |
| Trust a `record` containing `int[]` is fully immutable | Mutable member unprotected | Copy member / make immutable |
| `validate` true then access mutable object | Writer may mutate immediately after | Immutable ref or hold read lock |
| One writer mutates field outside lock | `validate` misses it | Use same `writeLock` |
| Writer updates invariant across two critical sections | Reader can validate half-updated state | Update group under one `writeLock` |
| Assume `volatile x/y` gives an atomic snapshot | Each field is independent | Lock / immutable aggregate |
| Forget unlock in `finally` | Exception leaves lock held | `try/finally` |
| Reentrant call into `StampedLock` | Can self-deadlock | No re-entry, convert appropriately |
| Busy-spin until stamp nonzero | Wastes CPU, can hang | Fallback or bounded policy |
| Use `StampedLock` for every object | High complexity, uncertain gain | Compare benchmarks |
| Single-threaded testing only | Misses writer interference | Controlled interleaving tests |
| Assert fixed fallback counts in stress tests | Thread schedules vary | Assert invariants |
| Log/I/O before `validate` | Side effects cannot be rolled back | Use data only after validation |

## 28. Code review checklist

1. Which fields belong to **one** logical snapshot?
2. Does any writer bypass `writeLock`?
3. Do writers update the entire invariant **inside one write lock**?
4. Is the stamp obtained before copying?
5. Are all necessary fields copied **before `validate`**?
6. Are stamp 0 and `validate` false handled?
7. Are **all** fields re-read in the `readLock` fallback?
8. Is there a `try/finally` to release the read lock?
9. Are shared fields ever read again after `validate`?
10. Are mutable objects/arrays dereferenced **before** `validate`?
11. Are internal mutable objects/arrays returned to callers?
12. If using an immutable reference, is the object truly deeply immutable or defensively copied?
13. Is there any risk of reentrant calls to the same `StampedLock`?
14. Are the right stamp and right unlock mode used?
15. If fallback can block, is there an appropriate deadline/interruption policy?
16. Is there a deterministic test for writer interference between reads?
17. Are there multi-reader/multi-writer invariant stress tests?
18. Were the benefits benchmarked against simpler alternatives?

If the answer regarding structure/object graphs is unclear, **choose `readLock` or immutable publication** instead of trying to optimize with optimistic traversal.

## 29. Self-check questions

**1. Does `tryOptimisticRead` hold a read lock?** No. It only issues an observation stamp.

**2. What does stamp 0 mean?** A writer held the write lock at the time of the attempt; no valid optimistic stamp is available.

**3. Is a nonzero stamp enough to use `x/y` immediately?** No. You must call `validate` **after** copying all fields.

**4. Does a writer acquiring and releasing `writeLock` between stamp and `validate` make `validate` false?** Yes, even if the writer no longer holds the lock when the reader calls `validate`.

**5. Is it safe to read `y` directly after `validate` returns true?** No. A writer can intervene after `validate`; use only the previously loaded local copies.

**6. What must be done when validation fails?** Discard all optimistic data and re-copy under `readLock`.

**7. Does an optimistic stamp need unlocking?** No, it is not a read stamp.

**8. Why is dereferencing a mutable `Node` before `validate` dangerous?** It can throw exceptions or hit an intermediate structure before you can discard the copy.

**9. Is copying a reference to `int[]` an element snapshot?** No; a defensive copy inside a suitable protected region is required.

**10. Is a `record` containing an array guaranteed immutable?** No; records are shallowly immutable, and the array can still be mutated.

**11. When is copying a `Config` reference sufficient?** When `Config` is truly immutable, published under the proper protocol, and dereferenced only after `validate`.

**12. Is updating `x` and `y` under two separate `writeLock` acquisitions safe for an invariant?** No. A reader can observe a lock-valid half-updated state.

**13. Do `volatile x, y` form an atomic snapshot of the pair?** No, each field is separate.

**14. Can you acquire `writeLock` while holding `readLock`?** You should not; `StampedLock` is non-reentrant—convert or release/recheck instead.

**15. Why is `readLock` still needed when optimistic read exists?** It serves as the fallback when validation fails and is the safe way to traverse/copy mutable structures.

**16. Should you busy-spin until the optimistic stamp is nonzero?** No; it wastes CPU and does not guarantee progress.

**17. Which test output shows a torn pair?** `unvalidated pair = 1,9`, `validate` false, fallback receiving `validated pair = 9,9`.

**18. Should stress tests assert a specific number of optimistic successes?** No, that depends on the scheduler; assert invariants and final state.

**19. Is `StampedLock` needed if all state is a single immutable reference?** Probably not; `AtomicReference`/a `volatile` reference is simpler.

**20. Since which version has `StampedLock` existed?** Java 8; its core methods remain current.

## 30. Summary

- `tryOptimisticRead()` **does not hold a read lock**; it returns an optimistic stamp that can be validated.
- **Copy into locals → `validate` → use those exact locals**. Do not re-read shared fields after validation.
- If `stamp == 0` or `validate(stamp)` is false, **re-read all data under `readLock`** and release the lock in `finally`.
- Be cautious with mutable object graphs, arrays, and collections: **do not dereference inconsistent state before `validate`**; use `readLock` or an appropriate immutable snapshot.
- Copying a reference is not copying array contents. Never expose mutable internal state.
- All writers must use the same `writeLock` and update the full invariant in one critical section.
- `StampedLock` is **non-reentrant**; optimistic stamps are never unlocked, and read/write stamps must be released in the right mode.
- Successful validation does not protect **future reads**; it validates the copy already read.
- Do not optimize before benchmarking. For much immutable state, a simpler `AtomicReference` may be preferable.
- This is API knowledge from **Java 8** that remains fully applicable today.

### Official documentation

- [Oracle Java SE 26 — StampedLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): optimistic read, validate, memory synchronization, read/write locks, and conversion.
- [Oracle Java SE 8 — StampedLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html): confirms API availability since Java 8.
- [Oracle Java SE 26 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): traditional read/write lock.
- [Oracle Java SE 26 — AtomicReference](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): immutable snapshot publication.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html) and [Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): synchronization and multi-threaded testing.
