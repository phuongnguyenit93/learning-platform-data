# StampedLock: `ReadWriteLock` Views and Lock Contracts

## 1. Objective and use cases

`java.util.concurrent.locks.StampedLock` is a lock with **read mode**, **write mode**, and **optimistic read mode**, introduced in Java 8 and still supported in modern JDKs. Its native API operates with a **`long` stamp**: `readLock()` and `writeLock()` issue stamps; `unlockRead(stamp)` and `unlockWrite(stamp)` use stamps to release access.

However, many libraries, frameworks, or domain classes are designed around two standard interfaces:

- `java.util.concurrent.locks.Lock`: provides `lock()`, `unlock()`, `tryLock()`, `lockInterruptibly()`, etc.
- `java.util.concurrent.locks.ReadWriteLock`: provides **a `Lock` for readers** and **a `Lock` for writers** via `readLock()` and `writeLock()`.

When you want to keep the `StampedLock` mechanism while consuming APIs only understand those two standard interfaces, you can create **views (adapters)**:

```java
StampedLock stamped = new StampedLock();
ReadWriteLock view = stamped.asReadWriteLock();

Lock read = view.readLock();
Lock write = view.writeLock();
```

From here on, callers can use `read.lock()` and `read.unlock()` without **directly managing a `long stamp`**. Likewise, `write.lock()` and `write.unlock()` wrap write-mode functionality.

Yet sharing the same interface **does not give every implementation the same properties**. This `ReadWriteLock` view still relies on **the underlying `StampedLock`** and retains key limitations:

- **Non-reentrant**: must not be understood as a `ReentrantReadWriteLock`.
- **No `Condition` support** on either the read view or the write view.
- **No per-thread ownership** like most reentrant lock implementations.
- **No fairness/FIFO guarantee** for readers/writers.
- Provides no **optimistic read** or **stamp-based mode conversion** through the `ReadWriteLock` interface.
- Must still ensure **`unlock()` in `finally`** and unlock only after the lock was successfully acquired.

This is the exact topic of **"`ReadWriteLock` Views and Lock Contracts"** under the **"`StampedLock`"** module: understanding what the adapters do, what the interfaces actually promise, and what differences must be understood before using them in production code.

After this lesson, you will be able to write and verify a Java 17+ program testing two concurrent readers, an exclusive writer, timed/interruptible acquisitions, unsupported `Condition`, shared state between raw `StampedLock` and its views, and safe unlocking.

## 2. Three official view-creation methods

The public methods provided by `StampedLock`:

```java
Lock asReadLock();
Lock asWriteLock();
ReadWriteLock asReadWriteLock();
```

Explanation:

| Method on `StampedLock` | Return type | Function |
| --- | --- | --- |
| `asReadLock()` | `Lock` | View in **read mode**; `Lock.lock()` corresponds to `StampedLock.readLock()` |
| `asWriteLock()` | `Lock` | View in **write mode**; `Lock.lock()` corresponds to `StampedLock.writeLock()` |
| `asReadWriteLock()` | `ReadWriteLock` | Paired view; `readLock()` maps to read view, `writeLock()` maps to write view |

Simple usage:

```java
StampedLock core = new StampedLock();

Lock directRead = core.asReadLock();
Lock directWrite = core.asWriteLock();

ReadWriteLock pair = core.asReadWriteLock();
Lock pairRead = pair.readLock();
Lock pairWrite = pair.writeLock();
```

**All views derived from `core` coordinate through the exact same state of `StampedLock core`.** They **do not** create four independent locks. If `pairWrite` holds the write lock, calling `directRead.tryLock()` will not be granted a read lock either.

This facilitates integration: one module can use the `ReadWriteLock` view while code owning the `StampedLock` still knows the native methods. However, **you should not mix lock-management styles inside the same critical section** just for convenience.

### 2.1. "View" means adapter, not copy

Diagram:

```text
                        One StampedLock core
                         /        |        \
                        /         |         \
                 asReadLock   asWriteLock   asReadWriteLock
                     |            |            /       \
                    Lock         Lock        Lock       Lock
                  read view    write view   read view  write view
                        \         |          /          /
                         \________|_________/__________/
                                      |
                           SAME lock state of core
```

Only when you create two **new `StampedLock` instances** with `new StampedLock()` do you get two independent locks. Multiple views derived from **the same `StampedLock`** still govern the same resource.

### 2.2. Do not rely on view object identity

The contract guarantees **mapped behavior** and binding to the `StampedLock`, not that code should depend on `core.asReadLock() == core.asReadWriteLock().readLock()` or how many adapter instances are cached. Even if a current JVM returns the same object, identity details must never be used as business conditions.

Store views in final fields when needed:

```java
private final StampedLock stamped = new StampedLock();
private final ReadWriteLock view = stamped.asReadWriteLock();
```

Then access `view.readLock()` and `view.writeLock()` inside methods. Never confuse **the identity of a Java adapter object** with **the lock state it guards**.

## 3. Contract of `ReadWriteLock`: a reader-side `Lock` and a writer-side `Lock`

`ReadWriteLock` is an **interface**, not an implementation with default fairness or reentrancy. It defines:

```java
public interface ReadWriteLock {
    Lock readLock();
    Lock writeLock();
}
```

This is a condensed form for visualizing the interface; there is no need to re-implement it in your application.

Per the contract:

- **The read lock can be held concurrently by multiple readers** provided no writer holds a conflicting write lock.
- **The write lock is exclusive** with respect to threads using the same lock pair.
- After a writer releases the write lock, a subsequent reader successfully acquiring the read lock must observe prior updates per the interface's memory synchronization guarantees.

Diagram:

```text
Reader A: [ ---- read ---- ]
Reader B:    [ ---- read -------- ]
Writer C:             (waiting)    [ ----- write ----- ]
Reader D:                                    (waiting)   [read]
```

This is a **mode-compatibility model**, not a promise that threads are always scheduled in the exact order shown.

### 3.1. Memory synchronization ordering

`ReadWriteLock` requires the memory effects of write lock/release to be meaningful for the corresponding read lock. In other words, once a writer updates state under the write view and releases, a reader acquiring the matching read view sees changes published under the protocol.

Yet this guarantee helps only when **all relevant read and write paths actually use the same lock**. Another method mutating a field directly outside the lock can still create a data race.

### 3.2. The interface does not dictate fairness or reentrancy

`ReadWriteLock` does not require every implementation to be reentrant; `StampedLock.asReadWriteLock()` is **not reentrant**. `ReentrantReadWriteLock` is a different implementation with reentrant semantics. Two objects implementing/returning `ReadWriteLock` **are not fully interchangeable** if code depends on extra properties such as reentrancy, ownership, fairness, or `Condition`.

If a library accepts `ReadWriteLock` yet **implicitly requires a reentrant lock**, verify the library's contract before passing a `StampedLock` view.

## 4. Contract of `Lock`: standard operations and return types

A `Lock` provides these primary APIs:

| `Lock` API | Return type | Meaning when it is a `StampedLock` view |
| --- | --- | --- |
| `lock()` | `void` | Waits then acquires the corresponding read/write mode |
| `unlock()` | `void` | Releases one hold of the corresponding read/write mode; **takes no stamp** |
| `tryLock()` | `boolean` | Non-blocking attempt; `true` if acquired, `false` otherwise |
| `tryLock(time,unit)` | `boolean` | Timed attempt; `true` if acquired, `false` if deadline expires |
| `lockInterruptibly()` | `void` | Waits to acquire the lock while allowing interruption via `InterruptedException` |
| `newCondition()` | `Condition` | **Unsupported**; throws `UnsupportedOperationException` |

Comparison with direct API:

```text
Raw StampedLock:
  long stamp = stamped.readLock();
  stamped.unlockRead(stamp);

Lock view:
  Lock read = stamped.asReadLock();
  read.lock();
  read.unlock();
```

Key differences:

- With **raw `StampedLock`**, `readLock()` returns `long stamp`; `tryReadLock()` returns **0L on failure**.
- With a **Lock view**, `lock()` returns no stamp; `tryLock()` returns **boolean**, not `long`.
- With **raw `StampedLock`**, the caller manages tokens; with a **view**, the caller must pair `lock()/unlock()` and mode properly but **never sees a stamp**.
- **There is no `validate(stamp)` method on `Lock`**, because optimistic reads are not part of the `Lock`/`ReadWriteLock` contract.

Do not mix the two return types in an example:

```java
// Type error: tryLock on Lock returns boolean, not a stamp.
Lock view = new StampedLock().asReadLock();
// long stamp = view.tryLock();  // Compile error.
```

## 5. Correct pattern: `Lock` view for a read-only operation

Inside a class holding state:

```java
private final StampedLock stamped = new StampedLock();
private final ReadWriteLock view = stamped.asReadWriteLock();
private int left;
private int right;

Snapshot snapshot() {
    Lock read = view.readLock();
    read.lock();
    try {
        return new Snapshot(left, right);
    } finally {
        read.unlock();
    }
}
```

This is a **snippet inside a class**, assuming `record Snapshot(int left, int right) {}` is declared. The complete program in Section 16 contains all necessary declarations.

Structure:

1. Obtain the `Lock read` reference from the view rather than creating a `new StampedLock`.
2. Call `read.lock()` **before `try`**; returning normally means the lock was acquired.
3. Read all state requiring consistency **inside `try`**.
4. `finally` calls `read.unlock()` exactly once.
5. Return an immutable snapshot rather than exposing a protected mutable reference.

### 5.1. Why is `finally` still mandatory even without a stamp?

Not managing a `long stamp` **does not make the lock release itself**. Code like:

```java
read.lock();
return new Snapshot(left, right);
// read.unlock() never executes.
```

is an anti-pattern: it holds the read lock indefinitely unless released elsewhere, potentially causing write locks to wait forever.

`finally` runs even on `return` inside `try` or when the body throws an exception. The proper locking template for the interface remains the traditional `Lock` pattern:

```java
lock.lock();
try {
    protectedWork();
} finally {
    lock.unlock();
}
```

`protectedWork()` is an illustrative method and this snippet needs a `Lock lock` available in scope. **Never** place `unlock()` outside `finally` as best-effort cleanup that can easily be skipped.

### 5.2. Do not write inside a read critical section

Read locks permit concurrent readers. If you put `left++` inside a read section, two readers can mutate the field together and break invariants. When a method modifies shared state, use the write view or an appropriate atomic mechanism.

## 6. Correct pattern: `Lock` view for a write operation

```java
void addBoth(int delta) {
    Lock write = view.writeLock();
    write.lock();
    try {
        left += delta;
        right += delta;
    } finally {
        write.unlock();
    }
}
```

When all methods use the same `StampedLock`:

- Writers update both fields inside an exclusive critical section.
- Readers acquiring the read view never see a writer halfway through updating.
- Two writers cannot simultaneously hold exclusive mode.
- `finally` still releases the lock if the body throws an exception.

### 6.1. `finally` is not transaction/rollback

Suppose:

```java
write.lock();
try {
    left += 1;
    riskyOperation(); // May throw an exception.
    right += 1;
} finally {
    write.unlock();
}
```

This is an anti-pattern if `left == right` is required and `riskyOperation` can throw mid-way. `finally` **only ensures unlocking**, without restoring the already-incremented `left`.

Design **validation before mutation**, or prepare a new immutable state and commit under the write lock; for multi-resource transactions, use an explicit protocol. Proper lock lifecycle is a **necessary condition**, not sufficient on its own for every data invariant.

### 6.2. Encapsulate access rights

Never hand out references to mutable fields to external code while only locking inside other methods. Access paths that can bypass the view break synchronization guarantees. Keep state `private`, expose methods like `snapshot()`/`addBoth()`, and maintain clear conventions on returned data.

## 7. Two different ways to obtain views, yet one single lock

`asReadLock()`/`asWriteLock()` and `asReadWriteLock()` produce views over **the same `StampedLock`**.

```java
StampedLock stamped = new StampedLock();
ReadWriteLock combined = stamped.asReadWriteLock();

Lock pairRead = combined.readLock();
Lock pairWrite = combined.writeLock();
Lock directRead = stamped.asReadLock();
Lock directWrite = stamped.asWriteLock();
```

If `pairRead.lock()` holds read mode, then:

```java
pairRead.lock();
try {
    boolean canWrite = directWrite.tryLock();
    // false: write mode is blocked by the currently held read mode.
} finally {
    pairRead.unlock();
}
```

If `pairWrite.lock()` holds write mode, then:

```java
pairWrite.lock();
try {
    boolean canRead = directRead.tryLock();
    // false: read mode cannot be granted while write mode is held.
} finally {
    pairWrite.unlock();
}
```

Both snippets **are deterministic single-thread probes**; because `StampedLock` is non-reentrant, there is no "same thread may re-enter" allowance as in some other implementations.

### 7.1. Raw lock still sees the exact same state

While the read view holds the lock:

```java
Lock read = stamped.asReadLock();
read.lock();
try {
    long rawWriteStamp = stamped.tryWriteLock();
    // rawWriteStamp == 0L.
} finally {
    read.unlock();
}
```

This proves views are just adapters. Still, never acquire via a view and attempt to release via raw `unlockRead(stamp)` because you **do not possess a stamp from the view acquisition**. For code using views, stick consistently to the `Lock` `lock()/unlock()` pair.

### 7.2. Same `StampedLock`, not independent protection zones

If one method uses `asReadLock` to read field A and another uses `asWriteLock` to modify field B, they still synchronize on the same lock. To protect correctly, all shared fields must be clearly documented under the same protocol; if distinct state sets are truly independent under high contention, separate locks with clear protection boundaries can be chosen.

## 8. Non-reentrant: the most serious risk when swapping implementations

`StampedLock` is **not reentrant**. A thread holding the write view **has no special privilege** to acquire the write view a second time. This differs sharply from `ReentrantReadWriteLock`.

Example:

```java
Lock write = stamped.asReadWriteLock().writeLock();

write.lock();
try {
    boolean acquiredAgain = write.tryLock();
    // false in current state; no reentrant hold count.
} finally {
    write.unlock();
}
```

The test snippet uses non-blocking `tryLock()` to avoid self-deadlock. Replacing `tryLock()` with `lock()` while holding the write lock can cause the thread to block on itself forever.

### 8.1. Nested methods cause self-blocking

Common scenario:

```java
void outerUpdate() {
    Lock write = view.writeLock();
    write.lock();
    try {
        innerUpdate(); // innerUpdate also calls write.lock()!
    } finally {
        write.unlock();
    }
}
```

If `innerUpdate` tries to acquire the same write view, the caller holding the exclusive lock waits for a new acquisition that non-reentrant `StampedLock` will not grant. The program can deadlock with no other thread involved.

**Fix:** split into public acquiring methods and internal **non-locking** helpers, such as `updateUnderWriteLock`. Callers invoke internal helpers only when already holding the write lock.

### 8.2. Acquiring a read lock under a write lock is also unsafe

In `ReentrantReadWriteLock`, a writer can acquire a read lock under certain downgrading rules. **Never carry that expectation over to `StampedLock` views**.

```java
Lock write = view.writeLock();
Lock read = view.readLock();

write.lock();
try {
    boolean acquiredRead = read.tryLock();
    // false while the write view is still held.
} finally {
    write.unlock();
}
```

Never call `read.lock()` here, as it may wait on the write lock held by the current thread itself.

### 8.3. Read → write upgrade is not automatically supported

If holding the read view and calling the write view:

```java
Lock read = view.readLock();
Lock write = view.writeLock();

read.lock();
try {
    boolean upgraded = write.tryLock();
    // false while the read lock is still held.
} finally {
    read.unlock();
}
```

`tryLock` here is not a **mode upgrade**; it is an attempt to acquire a new write lock. Using blocking `write.lock()` risks blocking for a long time (or forever). Through the `ReadWriteLock` interface, **there is no API to retrieve a stamp to call `tryConvertToWriteLock`**.

If business logic requires an upgrade, redesign the protocol:

1. Release the read view.
2. Acquire the write view.
3. **Re-check the business condition** after acquiring the write lock, as state may have changed in between.
4. Or use the raw stamped API with conversion in a **separate consistently designed flow**, without mixing tokens and views.

### 8.4. Non-reentrant does not mean every nested read immediately blocks

Do not oversimplify to "two read locks on the same thread always fail": read mode permits multiple readers, and behavior can also depend on waiting writers. What matters is **there is no reentrancy guarantee**, so never build flows relying on nested acquisitions. Keep critical sections short and never invoke arbitrary methods capable of re-acquiring the same `StampedLock`.

## 9. `Condition` is not supported

`Lock.newCondition()` exists on the interface, yet **neither the read view nor the write view** of `StampedLock` supports a `Condition`. Calling it throws:

```java
UnsupportedOperationException
```

Self-contained snippet inside a method:

```java
ReadWriteLock rw = new StampedLock().asReadWriteLock();

try {
    rw.writeLock().newCondition();
} catch (UnsupportedOperationException expected) {
    System.out.println("not supported");
}
```

In `ReentrantReadWriteLock`, **the write lock** supports `Condition`, whereas the read lock does not. This is a critical capability difference when migrating code. A library accepting only `ReadWriteLock` may assume write `newCondition()` is supported because it previously used `ReentrantReadWriteLock`; substituting a `StampedLock` view will fail at runtime if it calls this API.

### 9.1. What to use instead of `Condition`?

- If a waiting data queue is needed, consider `BlockingQueue`.
- If a completion flag/phase is needed, consider `CountDownLatch`, `Phaser`, or `CompletableFuture` depending on the workflow.
- If a condition tightly bound to a reentrant lock is needed, consider `ReentrantLock` or `ReentrantReadWriteLock.WriteLock` if suitable.
- If only short-scoped state reads/writes are needed, `Condition` may be unnecessary.

Never use `Object.wait()`/`notify()` directly on a `StampedLock` view as if it were a `synchronized` monitor. `Lock` and `Condition` have their own contracts, and you cannot "cast a `Condition` into existence" from an unsupported adapter.

### 9.2. Check capabilities by implementation, not by interface name

Java permits a `Lock` implementation not to support `newCondition`; that method is allowed to throw `UnsupportedOperationException`. Therefore, when a library accepts an external `Lock`/`ReadWriteLock`, determine **the capability requirements**: only `lock`/`unlock`, timeouts, interruption, or `Condition`?

A shared interface enables syntactic interoperability, not identical optional behaviors.

## 10. `tryLock`: boolean type and explicit failure paths

`Lock.tryLock()` returns:

- `true`: acquisition succeeded; **the caller is responsible for calling `unlock`**.
- `false`: lock could not be acquired immediately; **must not unlock**.

Correct pattern:

```java
Lock read = view.readLock();

if (!read.tryLock()) {
    return Optional.empty();
}
try {
    return Optional.of(new Snapshot(left, right));
} finally {
    read.unlock();
}
```

This snippet sits inside a method returning `Optional<Snapshot>`, with required fields and record. The `return` on failure is **outside** `try/finally`. With views, there is no **`stamp=0L` concept** exposed to the caller; the control variable is `boolean`.

Wrong:

```java
Lock read = view.readLock();
boolean acquired = read.tryLock();
try {
    return inspectState(); // May read without holding a lock.
} finally {
    read.unlock();         // May unlock even when acquired=false.
}
```

This is an **anti-pattern**. If `tryLock` fails, the code still accesses protected state and calls an unmatched `unlock`. Never ignore the boolean return.

### 10.1. Do not treat `tryLock` as a fairness mechanism

`StampedLock` promises no reader/writer FIFO; `try` methods are best effort. A `tryLock` returning `false` does not prove the system is deadlocked, nor does it confirm how many threads are waiting. It only states the current acquisition attempt failed under current conditions/implementation.

If acquisition fails, define an explicit policy: return "busy", bounded retry, timed `tryLock`, record metrics, or take another path. Never spin infinitely with `while(!tryLock()) {}`, which wastes CPU and can worsen contention.

### 10.2. Avoid unlocking twice when trying to acquire

Wrong:

```java
if (write.tryLock()) {
    try {
        mutate();
        write.unlock(); // Wrong: already unlocked in body.
    } finally {
        write.unlock(); // Second unlock.
    }
}
```

The correct pattern is **unlocking exactly once inside `finally`**, even when the body has multiple return/catch branches.

## 11. `tryLock(timeout, unit)` and interruption

Timed API form on `Lock`:

```java
boolean acquired = read.tryLock(200, TimeUnit.MILLISECONDS);
```

- Can **wait up to** the deadline per API.
- Returns `true` if acquired, `false` if not acquired before the deadline.
- Can throw `InterruptedException` if the thread is interrupted while waiting (and depending on state at call time).
- Protected work and `unlock()` are allowed only if `acquired == true`.

Pattern:

```java
boolean acquired = write.tryLock(200, TimeUnit.MILLISECONDS);
if (!acquired) {
    return false;
}
try {
    updateState();
    return true;
} finally {
    write.unlock();
}
```

This snippet sits inside a method declaring `throws InterruptedException` with `write` and `updateState` already defined.

### 11.1. If interrupted before acquisition

If `tryLock(time,unit)` or `lockInterruptibly()` throws `InterruptedException` **before acquiring the lock**, the caller **must not unlock** as if acquisition occurred. Normally, propagate the interrupt up to the coordinating layer. If caught without rethrowing, typically call `Thread.currentThread().interrupt()` per application policy.

Never catch `InterruptedException` and fabricate a "lock acquired successfully" state. That causes subtle access-protection bugs that are very hard to trace.

### 11.2. Timed acquisition is not a timeout on the whole critical section

A thread can acquire the lock in 50 ms yet hold it for 10 seconds executing logic. `tryLock(200ms)` limits only **acquisition wait time**, without automatically stopping code once the lock is granted.

If an operation has an overall deadline, budget processing duration explicitly and avoid slow blocking I/O/network calls while holding the write view.

## 12. `lockInterruptibly`: allowing cancellation of waiting

`Lock.lockInterruptibly()` attempts to acquire the lock while responding to interrupts:

```java
Lock read = view.readLock();

read.lockInterruptibly(); // Throws InterruptedException.
try {
    return readProtectedData();
} finally {
    read.unlock();
}
```

This is a snippet inside a method declaring `throws InterruptedException`, with `readProtectedData` defined in the class.

Key points:

- If acquisition succeeds, the body runs and `finally` unlocks.
- If interrupted **while waiting**, the method can throw `InterruptedException`; because it is outside `try`, it does not unlock an unacquired lock.
- If the thread is interrupted **after acquiring the lock**, releasing remains `finally`'s responsibility; Java does not auto-close a `Lock` view when a thread is interrupted.

### 12.1. Testing without `sleep`

To test interrupting a waiting reader:

1. `main` thread acquires the write view first.
2. Spawn a secondary thread that calls `read.lockInterruptibly()`.
3. Use `CountDownLatch` to know the secondary thread has started its attempt.
4. Interrupt the secondary thread before `main` releases write.
5. `join` the secondary thread with a timeout.
6. Assert the secondary thread was interrupted and **never acquired the read lock**.
7. `main` unlocks write in `finally`.

The complete program in Section 16 implements this exact test. Never use `Thread.sleep(100)` to guess whether the reader is waiting; that easily flakes on CI.

### 12.2. Difference from non-interruptible `lock()`

`Lock.lock()` does not share `lockInterruptibly()`'s interrupt-response contract. When workflows need clean cancellation, use the interruptible or timed methods. Be aware: Java interruption is a cooperative signal and does not guarantee external I/O operations abort instantly.

## 13. No per-thread notion of ownership

`StampedLock` Javadoc states it **does not track an owner thread** the way many standard lock implementations do: a lock acquired in one thread **can be released or converted from another thread**, provided the protocol/stamp is valid. This property must still be kept in mind when using views.

Put differently, the `ReadWriteLock` view **does not suddenly become a `ReentrantReadWriteLock` with per-thread hold counts**. Never assume:

- "Java's `Lock` interface guarantees only the locking thread can unlock."
- "The current thread already holds the write view, so locking the write view again will definitely succeed."
- "If the current thread never acquired the read view, `unlock()` will definitely fail an owner-thread check like `ReentrantLock`."

**Production recommendation:** even though `StampedLock` supports cross-thread release, keep **acquisition and release within the same lexical scope and the same thread** unless a special requirement dictates otherwise. This makes code easy to review, test, and debug, and prevents accidentally releasing another caller's access.

### 13.1. Do not use lack of ownership to "rescue" a lifecycle bug

Never write a watchdog thread calling `view.writeLock().unlock()` when the system looks slow to forcibly release another task's lock. It does not know whether the owning task finished updating state and can corrupt invariants.

If a task might hang long, design cancellable operations and short critical sections from the start; never use "unlocking from another thread" as a generic timeout mechanism.

### 13.2. Do not expose `Lock` views to uncontrolled external code

If a domain class returns `ReadWriteLock` for external plugins to call `lock`/`unlock` themselves, it extends synchronization control outside the component. A buggy caller can hold the lock too long, unlock wrongly, or violate the protocol.

Prefer encapsulated behavioral APIs like `snapshot()`, `update(...)`, or `withReadLock(...)`/`withWriteLock(...)` with strict scope limits if callbacks are truly needed. For external callbacks, still consider reentrancy and exception risks.

## 14. Key differences from `ReentrantReadWriteLock`

`ReentrantReadWriteLock` and `StampedLock` views both implement `ReadWriteLock`, yet their behavior differs in several respects:

| Property | `new ReentrantReadWriteLock()` | `new StampedLock().asReadWriteLock()` |
| --- | --- | --- |
| External type | `ReadWriteLock` | `ReadWriteLock` |
| Multiple concurrent readers | Yes | Yes |
| Single exclusive writer | Yes | Yes |
| Reentrant write | **Yes** | **No** |
| Reentrant read | Yes per implementation rules | **No reentrancy guarantee** |
| Writer holding write then acquiring read | Can allow downgrading per rules | **No** reentrant-style acquisition |
| `Condition` on write lock | **Yes** | **No** |
| `Condition` on read lock | No | No |
| Optional fairness | Fairness constructor available | No equivalent fairness guarantee |
| Per-thread ownership tracking | Yes | No per `StampedLock` |
| Direct optimistic read API | No | Native `StampedLock` has it, but **view does not expose it** |
| Raw stamps for conversion | No | Native `StampedLock` has them, but **view returns no stamps** |
| Timed/interruptible `Lock` methods | Yes | Yes |

### 14.1. When can `ReentrantReadWriteLock` be replaced with a view?

You can consider it if the code:

- Uses only `readLock().lock()/unlock()` and `writeLock().lock()/unlock()`.
- Has no nested acquisitions relying on reentrancy.
- Never calls `newCondition()`.
- Does not rely on per-thread ownership/hold counts.
- Does not require specific fairness guarantees.
- Has been benchmarked on real workloads where gains outweigh understanding the new characteristics.

**Do not swap mechanically** just because the interface matches. In particular, an outer method holding write and calling an inner method that acquires read/write can work under `ReentrantReadWriteLock` yet self-deadlock with a `StampedLock` view.

### 14.2. Why does `ReentrantReadWriteLock`'s Javadoc mention `StampedLock`?

`ReentrantReadWriteLock` Javadoc suggests `StampedLock.asReadWriteLock()` can offer performance benefits when **reentrancy is not relied upon**. This is not a promise that views are always faster; concurrency benchmarks must reflect actual read/write ratios, hold times, and contention.

### 14.3. If `Condition` or per-thread ownership is needed

Choose an implementation that fulfills those needs. `ReentrantLock` or `ReentrantReadWriteLock` may fit better if code needs those features. Changing locks must accompany reviewing assumptions about fairness, interruption, reentrancy, upgrade/downgrade, and mutable state.

## 15. Testing the contract: focus on promised properties

Concurrency tests easily become flaky when relying on scheduler order or sleep durations. For `ReadWriteLock` views, test:

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Writer updates | `write.lock()`, update two fields | Subsequent snapshot contains both new fields |
| Reader reads consistently | `read.lock()`, read state pair | Sees no writer interleaving under the same protocol |
| Two concurrent readers | Two tasks holding read view via latch | Both readers hold lock simultaneously |
| Writer while readers active | While two readers have not released | `write.tryLock() == false` |
| Raw `StampedLock` while view holds read | `stamped.tryWriteLock()` | `0L` — same underlying state |
| Reader while view holds write | `read.tryLock()` | `false` |
| Direct read view while combined write held | `stamped.asReadLock().tryLock()` | `false` |
| Timed `tryLock` while write held | `read.tryLock(time,unit)` | `false` when expired |
| Interruptible acquisition | Thread waiting on read, interrupted | `InterruptedException`, never acquired |
| `newCondition()` on read view | Direct call | `UnsupportedOperationException` |
| `newCondition()` on write view | Direct call | `UnsupportedOperationException` |
| Acquiring write twice | Hold write then `write.tryLock()` | `false`, non-reentrant |
| Read while holding write | Hold write then `read.tryLock()` | `false` |
| Double unlock write | Lock → unlock → unlock again | Rejected via exception |
| Release after readers | Readers release, write retries | Writer acquires lock |
| Shutdown executor | Tasks complete | Pool stops, no hung readers |

### 15.1. Use latches instead of `sleep`

`CountDownLatch` lets the test verify the exact moment "reader has acquired". Reader threads call `ready.countDown()` **after `read.lock()` succeeds**, not immediately when the task starts.

The `main` thread waits on `ready.await()` and then tries `write.tryLock()`. Instead of "probabilistically hoping readers ran within 50 ms", it is **guaranteed that both acquisitions occurred before probing the writer**.

### 15.2. Do not assert ordering between two readers

Both read tasks may be scheduled in any order. The test need not assert Reader A arrived before B; only assert **both can hold the read lock concurrently** and write `tryLock` fails while neither has released.

### 15.3. `Condition` and double-unlock tests must catch exact exception types

Never compare exception message strings because they can vary across versions/JVMs. Tests should verify:

- `UnsupportedOperationException` for `newCondition()`.
- `IllegalMonitorStateException` for invalid unlock in the fixture.
- `InterruptedException` for `lockInterruptibly` cancelled while waiting.

Never swallow broad `Exception` and treat it as a pass; an unrelated `NullPointerException` or `AssertionError` is not an expected result.

## 16. Complete Java 17+ example: `ReadWriteLock` views and lock contracts

The following program uses **a single `StampedLock`**, exposes a `ReadWriteLock` view, and demonstrates the behaviors to remember. It creates no external files and makes no network calls; output is deterministic by controlling ordering with latches, independent of which thread runs first.

Create the file **`ReadWriteLockViewDemo.java`**:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.*;

public class ReadWriteLockViewDemo {
    record Snapshot(int left, int right) {}

    static final class Ledger {
        final StampedLock stamped = new StampedLock();
        final ReadWriteLock view = stamped.asReadWriteLock();

        private int left, right;

        void add(int delta) {
            Lock write = view.writeLock();
            write.lock();
            try {
                left += delta;
                right += delta;
            } finally {
                write.unlock();
            }
        }

        Snapshot snapshot() {
            Lock read = view.readLock();
            read.lock();
            try {
                return new Snapshot(left, right);
            } finally {
                read.unlock();
            }
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError(what);
        }
    }

    static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    static void sharedRead(
            Lock read,
            CountDownLatch ready,
            CountDownLatch release) {
        read.lock();
        try {
            ready.countDown();
            await(release);
        } finally {
            read.unlock();
        }
    }

    public static void main(String[] args) throws Exception {
        Ledger ledger = new Ledger();
        ledger.add(3);
        System.out.println("initial=" + ledger.snapshot());

        Lock read = ledger.view.readLock();
        Lock write = ledger.view.writeLock();

        // Condition is NOT supported on EITHER view.
        boolean readConditionUnsupported = false;
        boolean writeConditionUnsupported = false;
        try {
            read.newCondition();
        } catch (UnsupportedOperationException error) {
            readConditionUnsupported = true;
        }
        try {
            write.newCondition();
        } catch (UnsupportedOperationException error) {
            writeConditionUnsupported = true;
        }
        check(readConditionUnsupported && writeConditionUnsupported,
                "conditions unavailable");
        System.out.println("readConditionUnsupported="
                + readConditionUnsupported);
        System.out.println("writeConditionUnsupported="
                + writeConditionUnsupported);

        // Two read views held across two threads simultaneously.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        try {
            CompletableFuture<Void> ra =
                    CompletableFuture.runAsync(
                            () -> sharedRead(read, ready, release),
                            pool);
            CompletableFuture<Void> rb =
                    CompletableFuture.runAsync(
                            () -> sharedRead(read, ready, release),
                            pool);

            await(ready);
            System.out.println("twoConcurrentReaders="
                    + (ledger.stamped.getReadLockCount() == 2));

            boolean blocked = !write.tryLock();
            check(blocked, "writer not allowed when readers active");
            System.out.println("writerBlockedByViewReaders=" + blocked);

            long rawWrite = ledger.stamped.tryWriteLock();
            check(rawWrite == 0L, "raw write shares state");
            System.out.println("rawWriterBlockedByViewReaders="
                    + (rawWrite == 0L));

            release.countDown();
            CompletableFuture.allOf(ra, rb).join();
        } finally {
            release.countDown();
            pool.shutdown();
            check(pool.awaitTermination(
                    5, TimeUnit.SECONDS), "reader pool shutdown");
        }

        ledger.add(2);
        System.out.println("afterReaders=" + ledger.snapshot());

        // Write view held; nested acquisitions are rejected.
        write.lock();
        try {
            boolean nestedWriteRejected = !write.tryLock();
            boolean nestedReadRejected = !read.tryLock();
            boolean directReadRejected =
                    !ledger.stamped.asReadLock().tryLock();
            boolean timedReadRejected =
                    !read.tryLock(10, TimeUnit.MILLISECONDS);

            check(nestedWriteRejected && nestedReadRejected
                    && directReadRejected && timedReadRejected,
                    "exclusive");

            System.out.println("writeViewHeld="
                    + ledger.stamped.isWriteLocked());
            System.out.println("secondWriteTryRejected="
                    + nestedWriteRejected);
            System.out.println("readTryRejectedByViewWriter="
                    + nestedReadRejected);
            System.out.println("directReadTryRejectedByViewWriter="
                    + directReadRejected);
            System.out.println("timedReadTryRejected="
                    + timedReadRejected);

            // Secondary thread waits for read lock then gets interrupted.
            CountDownLatch started = new CountDownLatch(1);
            AtomicBoolean interrupted = new AtomicBoolean(false);
            AtomicBoolean acquired = new AtomicBoolean(false);
            AtomicReference<Throwable> failure =
                    new AtomicReference<>();

            Thread waiter = new Thread(() -> {
                started.countDown();
                try {
                    read.lockInterruptibly();
                    acquired.set(true);
                    try {
                        // Assume reading protected data.
                    } finally {
                        read.unlock();
                    }
                } catch (InterruptedException error) {
                    interrupted.set(true);
                } catch (Throwable error) {
                    failure.set(error);
                }
            }, "interruptible-view-waiter");

            waiter.start();
            await(started);
            waiter.interrupt();
            waiter.join(5_000);

            check(!waiter.isAlive()
                    && interrupted.get()
                    && !acquired.get()
                    && failure.get() == null,
                    "interruptible read");

            System.out.println("interruptibleReadInterrupted="
                    + interrupted.get());
            System.out.println("interruptibleReadNeverAcquired="
                    + !acquired.get());
        } finally {
            write.unlock();
        }

        // Direct view and combined view share the same underlying lock.
        read.lock();
        try {
            boolean directWriteRejected =
                    !ledger.stamped.asWriteLock().tryLock();
            check(directWriteRejected, "direct write shares lock");
            System.out.println("directWriterBlockedByViewReader="
                    + directWriteRejected);
        } finally {
            read.unlock();
        }

        boolean adapterWriteAcquired =
                ledger.stamped.asWriteLock().tryLock();
        check(adapterWriteAcquired,
                "adapter write acquired after release");
        try {
            System.out.println("directWriteAfterRelease="
                    + adapterWriteAcquired);
        } finally {
            ledger.stamped.asWriteLock().unlock();
        }

        // Cannot unlock a write view when no longer locked.
        write.lock();
        write.unlock();
        boolean doubleUnlockRejected = false;
        try {
            write.unlock();
        } catch (IllegalMonitorStateException error) {
            doubleUnlockRejected = true;
        }
        check(doubleUnlockRejected, "double unlock");
        System.out.println("doubleUnlockRejected="
                + doubleUnlockRejected);

        System.out.println("final=" + ledger.snapshot());
        System.out.println("ALL CHECKS PASSED");
    }
}
```

Run with JDK 17 or newer:

```bash
javac ReadWriteLockViewDemo.java
java ReadWriteLockViewDemo
```

**Exact stdout verified on a modern JDK:**

```text
initial=Snapshot[left=3, right=3]
readConditionUnsupported=true
writeConditionUnsupported=true
twoConcurrentReaders=true
writerBlockedByViewReaders=true
rawWriterBlockedByViewReaders=true
afterReaders=Snapshot[left=5, right=5]
writeViewHeld=true
secondWriteTryRejected=true
readTryRejectedByViewWriter=true
directReadTryRejectedByViewWriter=true
timedReadTryRejected=true
interruptibleReadInterrupted=true
interruptibleReadNeverAcquired=true
directWriterBlockedByViewReader=true
directWriteAfterRelease=true
doubleUnlockRejected=true
final=Snapshot[left=5, right=5]
ALL CHECKS PASSED
```

### 16.1. Explaining the data output

`ledger.add(3)` acquires the write view to increment both fields to 3. `snapshot()` acquires the read view and returns an immutable record. Both methods use **the exact same `StampedLock`**, so the pair is protected consistently.

After both read tasks complete, `ledger.add(2)` updates to 5. The `initial` and `afterReaders`/`final` outputs reflect steady states at points with no intervening writers.

### 16.2. Explaining the `Condition` checks

`read.newCondition()` and `write.newCondition()` both throw `UnsupportedOperationException`. The test checks each exception individually rather than using a blanket `catch(Exception)`.

Do not misunderstand "write lock" on the interface as supporting `Condition` like `ReentrantReadWriteLock.WriteLock`.

### 16.3. Explaining two concurrent readers

Both threads call `read.lock()` and signal `ready.countDown()` after acquiring. `main` continues only after both have acquired, so `getReadLockCount() == 2` in the fixture. Then `write.tryLock()` returns false and raw `stamped.tryWriteLock()` returns 0, showing the views share underlying state.

`getReadLockCount` is used only as an observation in the test, not as a production condition to decide lock access.

### 16.4. Explaining exclusive writer and non-reentrancy

While the write view is held, trying write again, trying the read view, trying the direct read view, and timed `try` read all fail. This reflects **non-reentrancy**, not a writer privileged to re-read or re-write automatically.

The test uses `tryLock` to return immediately instead of calling `lock()`, which would risk self-blocking.

### 16.5. Explaining interruptible reads

The secondary thread calls `read.lockInterruptibly()` while `main` still holds the write view. `main` sends an interrupt; the secondary thread receives `InterruptedException` and never acquired the read lock. It does not call `read.unlock()` on a failed acquisition.

Even when the secondary thread is interrupted, `main` must still call `write.unlock()` in `finally` so the write view is not held forever.

### 16.6. Explaining shared state across views

While the combined read view holds the read lock, `stamped.asWriteLock().tryLock()` also fails. After release, the direct write view acquires the lock. This illustrates two superficially different APIs sharing one `StampedLock`.

### 16.7. Explaining double unlock

After `write.lock(); write.unlock();`, a subsequent `write.unlock()` with no active write hold is rejected with `IllegalMonitorStateException`. Never assert on the exception message.

## 17. If a library requires `ReadWriteLock`, inspect hidden assumptions

Suppose you have a repository interface accepting a lock from the caller:

```java
final class Repository {
    private final ReadWriteLock lock;

    Repository(ReadWriteLock lock) {
        this.lock = Objects.requireNonNull(lock);
    }

    void update() {
        Lock write = lock.writeLock();
        write.lock();
        try {
            // Modify state declared in the class.
        } finally {
            write.unlock();
        }
    }
}
```

This is an illustrative snippet inside a class with `import java.util.Objects;` and `java.util.concurrent.locks.*;`. It uses standard interface operations, yet to genuinely **plug in a `StampedLock` view**, ask yourself:

- Does any method call `update()` while an outer method already holds the write lock?
- Is any callback/observer invoked under the lock that calls back into a `Repository` method?
- Does any method create a `Condition` from `lock.writeLock()`?
- Does any code assume `lock.writeLock()` supports reentrant hold counts or owner-thread debugging?
- Is swapping implementations allowed if fairness requirements are unspecified?
- Is read → write conversion needed without releasing read mode?

If any answer depends on **reentrancy, `Condition`, or ownership**, reconsider before substituting.

### 17.1. Do not expose the entire `ReadWriteLock` if only a few operations are needed

A class exposing:

```java
public ReadWriteLock getLock() {
    return view;
}
```

grants callers the ability to acquire/release themselves. While useful in tightly controlled internal APIs, it usually increases coupling and risks callers holding locks too long or unlocking wrongly.

For domain state needing protection, it is usually safer to expose **behavior**:

```java
Snapshot snapshot();
void update(Command command);
```

These are illustrative signatures requiring domain-defined `Snapshot` and `Command`. The class retains control over lock lifecycle management internally.

## 18. Timeouts, contention, and performance scenarios

### 18.1. Avoid slow I/O while holding the write view

Do not do:

```java
write.lock();
try {
    callRemoteApi(); // May block for many seconds.
    updateState();
} finally {
    write.unlock();
}
```

If the remote call is slow, all readers and writers sharing the same `StampedLock` may have to wait. If a callback from the remote API needs the lock, deadlock is also possible.

Instead:

1. Prepare inputs outside the lock.
2. Invoke I/O outside the lock when appropriate.
3. Acquire the write view.
4. **Re-check** conditions/state/versions, as data may have changed since I/O started.
5. Perform a short commit inside the protected region, unlocking in `finally`.

Not every operation can separate I/O this way; define invariants and transaction boundaries properly.

### 18.2. Do not spin infinitely with `tryLock`

A loop:

```java
while (!write.tryLock()) {
    // Infinite busy spin.
}
```

can burn CPU under contention and make latency unpredictable. Use `lock()` when lock-based waiting is acceptable; use `lockInterruptibly` or timed `tryLock` when cancellation/deadlines are needed. If retrying, add bounds and a clear policy rather than relying on `yield`/`sleep` as fairness guarantees.

### 18.3. Benchmark before choosing views for speed

`StampedLock`'s overhead depends on read/write ratios, critical-section lengths, thread counts, data layout, and the JVM. Just because `StampedLock` has an optimistic mode does not mean **the `ReadWriteLock` view** automatically uses optimistic reads: views only expose **standard read/write locking**.

If throughput testing is needed:

- Use JMH instead of manually timing a small loop.
- Simulate realistic contention, read/write ratios, and workloads.
- Verify correctness before latency.
- Compare against `synchronized` and `ReentrantReadWriteLock` under identical conditions.
- Factor in maintainability cost; an error-prone API can cost more than a small performance gain.

### 18.4. Fairness and starvation

`StampedLock` **promises no consistent priority for readers or writers**. A race in a test might "usually let writers win" on one JVM, yet that is not a contract.

If a system requires fairness/FIFO or has strict starvation SLAs, base lock selection on the official contract, not single-machine observations.

## 19. Common mistakes and fixes

### Mistake 1. Thinking a `ReadWriteLock` view turns `StampedLock` into `ReentrantReadWriteLock`

**Wrong:** same interface, yet different reentrancy, ownership, fairness, and `Condition`. **Fix:** read the implementation contract and audit nested acquisitions.

### Mistake 2. Thinking `asReadWriteLock` creates a new independent lock

**Wrong:** views coordinate through the exact same underlying `StampedLock`. **Fix:** test conflicts across direct views, combined views, and raw operations when integrating.

### Mistake 3. Calling `write.lock()` twice because it is the same thread

**Wrong:** non-reentrant; can self-deadlock. **Fix:** keep critical sections single-layered and extract non-locking under-lock helpers.

### Mistake 4. Calling `read.lock()` while holding the write view to downgrade

**Wrong:** no writer-to-read reentrancy like `ReentrantReadWriteLock`. **Fix:** design separate raw conversion or release/reacquire and recheck.

### Mistake 5. Reading under the read view then calling the write view without unlocking

**Wrong:** no automatic read → write upgrade via the interface. **Fix:** release read, acquire write, re-validate state; or use raw stamp conversion in a separate flow.

### Mistake 6. Calling `write.newCondition()` because the method exists on `Lock`

**Wrong:** `StampedLock` views do not support `Condition`. **Fix:** use an implementation supporting `Condition` or choose another coordination primitive.

### Mistake 7. Assuming `Lock` always tracks the owning thread

**Wrong:** the `Lock` interface does not require identical ownership semantics across implementations; `StampedLock` tracks no owner thread. **Fix:** never rely on `ReentrantLock`-style per-thread hold counts or caller ownership.

### Mistake 8. Forgetting `unlock()` when the body throws an exception

**Wrong:** causes lock leaks and infinite waiting. **Fix:** acquire before `try`, unlock once inside `finally`.

### Mistake 9. `tryLock()` returns `false` yet code still reads/writes protected state

**Wrong:** lock was not acquired. **Fix:** enter the critical section only when boolean is `true`; never call `unlock` on `false`.

### Mistake 10. Calling `unlock` twice

**Wrong:** there is no acquisition matching the second unlock. **Fix:** unlock only in `finally`, never additionally inside `try`.

### Mistake 11. Calling raw `unlockRead(stamp)` after acquiring via a view

**Wrong:** views return no acquisition stamp. **Fix:** keep the same abstraction within a critical section: view `lock()/unlock()` or separate raw stamp acquire/unlock.

### Mistake 12. Expecting `validate(stamp)` as a capability of `ReadWriteLock`

**Wrong:** the interface has no optimistic mode or stamps. **Fix:** if optimistic read is needed, work directly with the underlying `StampedLock` in a controlled flow.

### Mistake 13. Swallowing `InterruptedException` and continuing as if locked

**Wrong:** code may access unprotected state. **Fix:** check acquisition results and propagate/restore interruption per policy.

### Mistake 14. Timed `tryLock` fails yet `finally` still unlocks

**Wrong:** `false` means no valid hold exists. **Fix:** unlock only when `acquired == true`.

### Mistake 15. Treating acquisition timeout as a timeout on the whole operation

**Wrong:** callbacks inside the critical section can run indefinitely after acquiring the lock. **Fix:** extract slow I/O/logic and manage overall deadlines.

### Mistake 16. Wrapping read-only work in the write view

Not necessarily wrong for mutual exclusion, yet hurts concurrency by making readers wait on each other. **Fix:** use the read view for side-effect-free reads when invariants allow.

### Mistake 17. Mutating state inside the read view

**Wrong:** multiple readers can update concurrently, causing data races. **Fix:** use the write view for mutations.

### Mistake 18. Returning a mutable reference after unlocking read

**Wrong:** callers can access mutated data without protection. **Fix:** immutable snapshots or defensive copies inside the protected region.

### Mistake 19. Locking properly while another writer bypasses the lock

**Wrong:** no longer a shared protocol. **Fix:** encapsulate state and audit every write path and direct/raw access.

### Mistake 20. Depending on reader/writer scheduling order

**Wrong:** `StampedLock` promises no consistent fairness. **Fix:** use latches to test deterministic conditions rather than inferring FIFO from one run.

### Mistake 21. Using `isWriteLocked` or `getReadLockCount` as access-control conditions

**Wrong:** these are observational values that can change right after being read. **Fix:** rely on real `lock`/`tryLock` operations to guard state.

### Mistake 22. Using views for multi-field transactions without guarding mid-mutation exceptions

`finally` only releases; it does not roll back. **Fix:** validate before committing or implement a rollback protocol.

### Mistake 23. Trying to "rescue" a hung task by unlocking from another thread

`StampedLock` lacking per-thread ownership does not make unlocking on someone else's behalf safe. **Fix:** design timeouts, clear critical-section boundaries, and cancellation.

### Mistake 24. Using `StampedLock` views for every workload assuming they are always faster

There is no universal performance guarantee. **Fix:** benchmark and compare semantics before deciding.

### Mistake 25. Creating two separate `StampedLock` instances for the same invariant

Views from **two different `StampedLock` instances** do not coordinate with each other. **Fix:** establish shared-state ownership and use one consistent lock/protocol across jointly guarded paths.

## 20. Practice exercises and answers

**Exercise 1.** What type does `StampedLock.asReadWriteLock()` return?

**Answer:** Returns `ReadWriteLock`, exposing two `Lock` instances via `readLock()` and `writeLock()`, both backed by the single underlying `StampedLock`.

**Exercise 2.** What type does `StampedLock.asReadLock()` return, and how does it differ from `StampedLock.readLock()`?

**Answer:** `asReadLock()` returns a `Lock` adapter; `readLock()` on the native `StampedLock` returns a `long stamp` for an acquisition. The two APIs have different unlocking mechanisms.

**Exercise 3.** What does `Lock.tryLock()` return?

**Answer:** `boolean`: `true` if acquired, `false` if not. Unlike raw `StampedLock.tryReadLock()`, which returns a stamp or `0L`.

**Exercise 4.** Can two readers holding `rw.readLock()` coexist?

**Answer:** Yes, read mode is non-exclusive, as long as no writer holds exclusive mode and scheduling permits.

**Exercise 5.** If a reader holds the read view, what can `stamped.tryWriteLock()` return?

**Answer:** `0L` because raw `StampedLock` and the view share the same state; a writer cannot be granted access while read mode is held.

**Exercise 6.** If a thread holds the write view and calls `write.lock()` again, is it guaranteed to succeed?

**Answer:** No. `StampedLock` is non-reentrant and re-acquiring can self-block. Never apply `ReentrantReadWriteLock` assumptions.

**Exercise 7.** While holding the write view, can `rw.readLock().tryLock()` succeed just because it is the same thread?

**Answer:** No. `StampedLock`'s exclusive write mode does not permit new read acquisitions just because the caller is the same thread.

**Exercise 8.** Using the `ReadWriteLock` view, can you obtain an optimistic stamp to validate?

**Answer:** No. `ReadWriteLock` exposes only read/write `Lock` instances. If optimistic reads are needed, use the native `StampedLock` in a separate raw-stamp flow.

**Exercise 9.** Can either the read view or write view create a `Condition`?

**Answer:** No. `newCondition()` on these views throws `UnsupportedOperationException`.

**Exercise 10.** A library previously used `ReentrantReadWriteLock.WriteLock.newCondition()`. Is swapping in a `StampedLock` view safe?

**Answer:** No, if the library actually uses `Condition`. You must keep an implementation that supports it or change the coordination design.

**Exercise 11.** Why must `unlock()` be placed inside `finally`?

**Answer:** To release the lock whether the body returns or throws. Unlike `synchronized` monitors, `Lock` requires explicit release.

**Exercise 12.** `read.tryLock()` returns `false`. Should `read.unlock()` run in `finally`?

**Answer:** No, because no acquisition succeeded. Enter `try/finally` only once the lock has been acquired.

**Exercise 13.** What does `read.tryLock(20,MILLISECONDS)` returning `false` mean?

**Answer:** The lock could not be acquired before the deadline expired on that operation; you may neither read protected state nor call `unlock` for the failed attempt.

**Exercise 14.** `read.lockInterruptibly()` throws `InterruptedException` before acquiring; should `unlock` run afterward?

**Answer:** No. Propagate/handle the interruption without unlocking an acquisition that never succeeded.

**Exercise 15.** Does the `Lock` interface require every implementation to be reentrant and track owner threads?

**Answer:** No. Those properties depend on the implementation; `StampedLock` views lack reentrancy and `StampedLock` does not track owner threads.

**Exercise 16.** Does `asReadWriteLock` make `StampedLock` a fair lock?

**Answer:** No. Adapters do not add FIFO/fairness policies absent from `StampedLock`.

**Exercise 17.** A write method holding the lock calls a read method that also acquires the read view; is this a safe pattern?

**Answer:** No. `StampedLock` views are non-reentrant; nested acquisition risks self-blocking. Extract internal methods executing under the already-held lock.

**Exercise 18.** Can you release the read view and then acquire the write view to upgrade?

**Answer:** Two steps can be performed, **but not atomically**. After acquiring write, you must **re-check the condition** because another thread may have changed state in the gap.

**Exercise 19.** A task reads under a view and returns a reference to an internal `MutableList`. Is the caller protected after the method returns?

**Answer:** No. The lock has been released; use an immutable snapshot or defensive copy.

**Exercise 20.** Can `getReadLockCount()` be used to decide a writer may write without calling `write.lock()`?

**Answer:** No. Counts can change and do not form an atomic check-and-acquire. Use `acquire`/`tryLock` per contract.

**Exercise 21.** When migrating from `ReentrantReadWriteLock` to a view, what must be audited?

**Answer:** Reentrancy/nested calls, `Condition`, per-thread ownership/hold counts, fairness, upgrade/downgrade, interruption, timeouts, release patterns, and all access paths to protected state.

**Exercise 22.** Does obtaining two direct views and one `ReadWriteLock` view from the same `StampedLock` give each view its own state?

**Answer:** No. They are adapters over the exact same underlying state. Only separate `StampedLock` instances have independent lock states.

## 21. Workflow for choosing and integrating adapters in production

**Step 1 — Identify the dependency's contract.** Does the library accept `ReadWriteLock`, `Lock`, or a concrete `ReentrantReadWriteLock`? Does it actually require `Condition`, reentrancy, or ownership?

**Step 2 — Establish a single lock source for the state.** Create `StampedLock stamped = new StampedLock()` inside the data-owning object. Keep `ReadWriteLock view = stamped.asReadWriteLock()`, never creating multiple `StampedLock` instances for the same coordinated invariant.

**Step 3 — Write clear read/write contracts.** Read-only methods use the read view; mutations use the write view. Avoid long side effects/I/O inside critical sections whenever safer designs are possible.

**Step 4 — Guarantee one release per acquisition.** Use `lock(); try {...} finally { unlock(); }`. For `tryLock`, enter the protected region only when `true`. For interruptible/timed methods, unlock only after successful acquisition.

**Step 5 — Inspect the nested call graph.** Never invoke methods capable of re-acquiring the same `StampedLock` from within a critical section. Especially avoid reentrant-style write → read, write → write, and read → write.

**Step 6 — Confirm `Condition` is unnecessary.** If `await`/`signal` is needed, pick another primitive with the right semantics or a lock implementation that supports it.

**Step 7 — Define interrupt/timeout sources.** If cancellation response is needed, use `lockInterruptibly` or timed `tryLock`; never assume `lock()` obeys deadlines.

**Step 8 — Never mix raw stamps and view releases.** A protected region should follow either the view flow or the raw flow completely. If optimistic reads or conversions are needed, design a separate flow with the native `StampedLock` and properly stored stamps.

**Step 9 — Test by contract, not by thread schedule.** Use latches to confirm readers acquired, test writer exclusion, test `Condition` `UnsupportedOperationException`, test interruption, and test controlled double unlock.

**Step 10 — Measure in practice and document limits.** Benchmark under realistic workloads; clearly document non-reentrancy, no `Condition`, no fairness, and no per-thread ownership to prevent regressions when handing code off to another team.

## 22. Production checklist

- [ ] `asReadWriteLock()` is only a **view** of `StampedLock`, not an independent lock.
- [ ] `asReadLock()` and `asWriteLock()` also share the exact same underlying state.
- [ ] Understand that `ReadWriteLock.readLock()/writeLock()` return `Lock`, not `long stamp`.
- [ ] Every successful `Lock.lock()` has exactly one matching `unlock()` in `finally`.
- [ ] `tryLock() == false` means **no lock to unlock**.
- [ ] For timed `tryLock`, unlock only when the boolean return is `true`.
- [ ] For `lockInterruptibly()`, never unlock if `InterruptedException` occurred before acquisition.
- [ ] Verified no nested acquisitions rely on reentrancy.
- [ ] Never upgrade read → write by calling `write.lock()` while holding read.
- [ ] Never downgrade write → read by acquiring the read view inside a write section.
- [ ] Never call `newCondition()` on `StampedLock` views; neither read nor write views support it.
- [ ] Never assume a `Lock` interface always tracks an owner-thread hold count.
- [ ] Never rely on fairness/FIFO in `StampedLock`.
- [ ] Never call raw `unlockRead(stamp)` for an acquisition made via a view.
- [ ] If optimistic reads/conversions are needed, use the native stamped API under a separate protocol.
- [ ] All read/write paths to shared state obey the same lock.
- [ ] Snapshots returned from read critical sections are immutable or defensively copied when required.
- [ ] `finally` releases the lock, while mid-mutation exceptions still require an invariant/rollback strategy.
- [ ] Never use `getReadLockCount`/`isWriteLocked` as access conditions in place of acquiring.
- [ ] Never hold the write view across slow network/DB I/O unnecessarily.
- [ ] Have timeout/cancellation policies if the application cannot wait for locks indefinitely.
- [ ] Tests use `CountDownLatch`/barriers rather than `Thread.sleep`.
- [ ] Verified two concurrent readers, writer exclusion, unsupported `Condition`, timed/interruptible acquisition, and double unlock.
- [ ] Application-owned `ExecutorService`/threads are explicitly shut down and terminated.
- [ ] Evaluated `ReentrantReadWriteLock` when code requires reentrancy, `Condition`, or optional fairness.
- [ ] Used APIs remain supported in modern JDKs without relying on private implementation details.

## 23. Official documentation still applicable

1. [Oracle Java SE 26 — StampedLock: `asReadWriteLock`, `asReadLock`, `asWriteLock`, non-reentrancy, lack of ownership, lock modes, and memory effects](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
2. [Oracle Java SE 26 — ReadWriteLock: `readLock`/`writeLock` interface and memory synchronization](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html)
3. [Oracle Java SE 26 — Lock: `lock`, `unlock`, `tryLock`, timed `tryLock`, `lockInterruptibly`, and `newCondition`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/Lock.html)
4. [Oracle Java SE 26 — ReentrantReadWriteLock: reentrancy, fairness, `Condition`, and suggesting `StampedLock` views when reentrancy is unneeded](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
5. [Oracle Java SE 26 — CountDownLatch: coordinating tasks in concurrency tests](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
6. [Oracle Java SE 26 — CompletableFuture: `runAsync`, `allOf`, and `join` in the example](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
7. [Oracle Java SE 26 — ExecutorService: `shutdown` and `awaitTermination`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
8. [OpenJDK — StampedLock.java: implementation reference source; do not rely on internal fields as API contract](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/util/concurrent/locks/StampedLock.java)

**Final takeaway:** `StampedLock.asReadWriteLock()` presents **the exact same `StampedLock`** behind the `ReadWriteLock` interface so code can call `readLock().lock()/unlock()` and `writeLock().lock()/unlock()`. It aids API integration yet **adds no reentrancy, `Condition`, per-thread ownership, or fairness**. The safe pattern is **acquire → `try` → `finally` unlock**, without re-acquiring, without mixing raw stamps and view releases, and relying solely on properties guaranteed by the Javadoc.
