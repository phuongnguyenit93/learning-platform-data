# Tracking Exclusive Ownership in Custom Synchronizers

## 1. Why does an exclusive synchronizer need to know the owner?

An exclusive synchronizer allows only one thread to hold access at a time. Besides state indicating whether access is free or held, many synchronizers also need to know **which thread owns that access**.

AbstractQueuedSynchronizer (AQS) extends AbstractOwnableSynchronizer, a class that provides metadata about the exclusive owner through two protected methods:

- `setExclusiveOwnerThread(Thread)`: records the thread that currently owns exclusive access.
- `getExclusiveOwnerThread()`: retrieves the thread recorded as owner, or null if not set.

This metadata helps subclasses check lock-release permission, determine whether the current thread holds the synchronizer, and implement ConditionObject. It does not replace AQS state. State determines whether acquisition succeeds; owner records the thread permitted to perform exclusive operations.

This topic belongs to the concurrency foundation since Java 5 and remains relevant in modern Java. In typical applications, prefer ReentrantLock and built-in synchronizers. Managing owner directly is only necessary when building a specialized synchronization primitive.

After this lesson, you will be able to:

- Distinguish AQS state from exclusive owner metadata.
- Record the owner after a successful acquire and clear the owner upon full release.
- Check whether the thread calling unlock is the owner.
- Manage the hold count of a reentrant lock.
- Understand the role of isHeldExclusively() for ConditionObject.
- Avoid using owner metadata as an independent synchronization mechanism.

## 2. State and owner represent two different aspects

AQS provides an integer state along with read, write, and CAS operations. The subclass decides what state means. For a simple mutex, state typically represents:

| State | Meaning |
| --- | --- |
| 0 | Lock is not held |
| 1 | Lock is currently held |

Owner answers a different question: which thread acquired exclusive access? When the lock is held, the owner is typically a specific thread. When the lock is completely released, the owner is set to null.

| Component | Role | Question answered |
| --- | --- | --- |
| AQS state | Synchronization state, used in the acquire/release algorithm | Is the lock currently held? |
| Exclusive owner | Metadata of the thread owning exclusive access | Which thread is allowed to release the lock? |
| Wait queue | Threads waiting to acquire access | Which threads need to retry acquiring? |

Do not infer the owner solely from a state value if the subclass has not defined such a rule. Conversely, checking only the owner does not replace CAS on state: two threads could both observe owner as null if there is no atomic state transition guarding acquisition.

## 3. Owner management methods in AQS

The relevant methods are inherited from AbstractOwnableSynchronizer:

| Method | Visibility | Purpose |
| --- | --- | --- |
| `setExclusiveOwnerThread(Thread)` | protected final | Record the exclusive owner |
| `getExclusiveOwnerThread()` | protected final | Read the recorded exclusive owner |

They are not APIs for external business code to arbitrarily read or modify the owner. AQS subclasses use them to enforce the synchronizer's ownership policy.

A typical sequence on acquire:

1. Read state.
2. If state permits acquisition, use CAS or an equivalent atomic operation to claim access.
3. Only after successfully claiming access, record the current thread as owner.
4. Return success for the acquire operation.

A typical sequence on complete release:

1. Check whether the current thread is the owner.
2. Compute the post-release state.
3. If access is completely released, clear the owner.
4. Publish the released state.
5. Return true so AQS knows the release can allow waiters to proceed.

With a reentrant lock, a partial release does not clear the owner and does not wake waiters as if the lock were free.

## 4. Why should owner only be written after a successful acquire?

Suppose two threads A and B both try to acquire a free mutex. If both simply write owner without winning state via an atomic operation, both may think they have acquired access.

Conceptually wrong pattern:

```java
// Không dùng cách này để acquire độc quyền.
if (getExclusiveOwnerThread() == null) {
    setExclusiveOwnerThread(Thread.currentThread());
}
```

Checking owner and writing owner are two separate operations. Without CAS on state, they do not form an atomic acquire.

The right pattern uses state as the mechanism to claim access:

```java
if (compareAndSetState(0, 1)) {
    setExclusiveOwnerThread(Thread.currentThread());
    return true;
}
return false;
```

Only the thread that wins CAS is recorded as owner. Threads that lose CAS must wait or return failure according to the API provided by the synchronizer.

In the brief window between CAS succeeding and writing owner, state already reflects that the lock is held. Other threads cannot acquire by CASing from 0 to 1. Thus, state remains the authority for exclusive access; owner is supplementary information for verifying thread identity.

## 5. Non-reentrant mutex example

The following example builds a non-reentrant exclusive mutex. A thread that already holds the lock calling lock() again will not acquire it again; if lock() is called repeatedly on the same thread, it will wait on its own lock. Therefore, this API only illustrates basic ownership and should not be used in place of ReentrantLock.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class OwnedMutex {
    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public void unlock() {
        sync.release(1);
    }

    public boolean isLocked() {
        return sync.isLocked();
    }

    public boolean isHeldByCurrentThread() {
        return sync.isHeldByCurrentThread();
    }

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException("acquires must be 1");
            }

            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(Thread.currentThread());
                return true;
            }
            return false;
        }

        protected boolean tryRelease(int releases) {
            if (releases != 1) {
                throw new IllegalArgumentException("releases must be 1");
            }
            if (getState() == 0
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException(
                        "Current thread does not own the mutex");
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        boolean isLocked() {
            return getState() != 0;
        }

        boolean isHeldByCurrentThread() {
            return isHeldExclusively();
        }
    }
}
```

Here:

- compareAndSetState(0, 1) selects exactly one thread to win the mutex.
- setExclusiveOwnerThread() is called only after CAS succeeds.
- tryRelease() refuses to release the lock if state is free or the caller is not the owner.
- Owner is cleared before state returns to 0, after which AQS can wake waiters so they can try to acquire.
- isHeldExclusively() accurately describes whether the current thread owns the mutex.

tryRelease() returns true because the mutex has only one hold level and each valid release moves state from 1 to 0. AQS uses this result to perform waiter coordination.

## 6. Reentrant locks: owner stays unchanged across multiple acquires

With a reentrant lock, the same thread is allowed to re-acquire a lock it already owns. State typically represents the lock hold count rather than just 0 or 1:

| State | Meaning |
| --- | --- |
| 0 | No owner |
| 1 | Owner has acquired once |
| 2 | Same owner has acquired twice |
| n | Current owner has n unreleased holds |

When the current owner acquires again:

- State increases.
- Owner does not change.
- There is no need to place the thread into the wait queue.

When the owner releases:

- State decreases by the release count.
- If state is still greater than 0, the owner continues holding the lock.
- Only when state reaches 0 is the owner cleared and waiters allowed to contend for access.

### 6.1. Acquire hook for a reentrant lock

Condensed pattern:

```java
protected boolean tryAcquire(int acquires) {
    if (acquires <= 0) {
        throw new IllegalArgumentException("acquires must be positive");
    }

    Thread current = Thread.currentThread();
    int state = getState();

    if (state == 0) {
        if (compareAndSetState(0, acquires)) {
            setExclusiveOwnerThread(current);
            return true;
        }
        return false;
    }

    if (current == getExclusiveOwnerThread()) {
        int nextState = state + acquires;
        if (nextState < 0) {
            throw new Error("Maximum hold count exceeded");
        }
        setState(nextState);
        return true;
    }

    return false;
}
```

This snippet illustrates two cases:

1. State equals 0: the thread must win CAS before becoming the owner.
2. State is nonzero: only the current owner is allowed to increment the hold count.

Other threads cannot increment the owner's hold count. It returns false so AQS's acquire mechanism queues and waits.

### 6.2. Release hook for a reentrant lock

```java
protected boolean tryRelease(int releases) {
    if (releases <= 0) {
        throw new IllegalArgumentException("releases must be positive");
    }
    if (getExclusiveOwnerThread() != Thread.currentThread()) {
        throw new IllegalMonitorStateException();
    }

    int nextState = getState() - releases;
    if (nextState < 0) {
        throw new IllegalMonitorStateException(
                "Release count exceeds hold count");
    }

    boolean fullyReleased = nextState == 0;
    if (fullyReleased) {
        setExclusiveOwnerThread(null);
    }
    setState(nextState);
    return fullyReleased;
}
```

The return value is crucial:

- false: the lock still has holds; other waiters cannot acquire yet.
- true: the lock has been completely released; AQS can wake waiters.

Owner is cleared only when the hold count reaches 0. If owner were cleared on the first release while state is still greater than 0, metadata would no longer reflect the thread holding the lock.

## 7. Owner and ConditionObject

AQS provides ConditionObject for exclusive synchronizers. When a thread calls await() on a condition, the synchronizer must completely release exclusive access so another thread can modify the predicate. When signaled, the waiting thread reacquires access before await() returns.

ConditionObject relies on the isHeldExclusively() hook to verify whether the caller owns the synchronizer. It uses AQS's release/acquire rules to release and restore the lock hold state.

A reentrant lock needs to properly support the hold count while waiting:

1. A thread with hold count 2 calls await().
2. Condition releases both holds so another thread can take the lock.
3. After being signaled, the waiting thread reacquires with the saved hold count.
4. await() returns only after the thread has reacquired the lock.

API-side usage example:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyResource();
} finally {
    lock.unlock();
}
```

The synchronizer implementation must ensure:

- isHeldExclusively() returns true only when the current thread owns the lock.
- tryRelease() can release the entire hold count passed in by the wait process.
- tryAcquire() can restore the saved hold count.
- Callers invoke signal() or signalAll() while holding the right synchronizer.

Do not create a ConditionObject if the synchronizer does not yet have accurate exclusive ownership and release/reacquire semantics.

## 8. Owner metadata does not replace state or memory ordering

The owner thread is stored to support ownership policy. It is not an atomic lock-claiming mechanism and should not be used as a standalone synchronization flag.

Important principles:

- Use state and CAS to decide which thread wins access.
- Update owner only after acquire succeeds.
- Clear owner only when access is completely released.
- Use the same state/owner rules across all acquire and release paths.
- Rely on the public synchronizer's memory consistency contract to publish protected data.

With Lock, a successful unlock operation has a happens-before relationship with the next successful lock on the same lock. This guarantee comes from Lock's contract and synchronization implementation, not because another thread happened to read the owner field.

The owner methods are protected and serve subclasses. Do not use them as an API for accurately observing state from external code. An observed owner value is merely metadata at the moment of reading; lock state must be evaluated through public APIs and corresponding synchronization rules.

## 9. Exclusive owner and shared synchronizers

An owner thread has a natural meaning for exclusive synchronizers: only one thread is allowed to hold access at a time. Examples:

- Mutex.
- ReentrantLock.
- Write lock of ReentrantReadWriteLock.

Shared synchronizers can allow multiple threads to acquire concurrently. For example, a semaphore grants permits to multiple threads. A permit does not necessarily belong to the thread that acquired it; another thread can release a permit under Semaphore's contract. Thus, total shared ownership cannot be modeled by a single exclusive owner.

When building a shared synchronizer, design state to represent the count of access rights or shared limits. Do not use setExclusiveOwnerThread() as if it were a list of readers.

## 10. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Writing owner before winning state | Multiple threads may simultaneously think they own the lock | CAS state first, write owner after success |
| Checking only owner to acquire | Checking and writing owner are not atomic | Use state with CAS or an atomic mechanism |
| Allowing another thread to call release | Breaks ownership and lock invariants | Compare current thread with owner |
| Clearing owner on a partial release | Incorrect metadata while state is still held | Clear owner only when state reaches 0 |
| Returning true on a partial reentrant release | AQS may wake waiters prematurely | Return true only when access is completely released |
| Not checking for negative hold count | State can enter an invalid range | Check that release count does not exceed hold count |
| Forgetting isHeldExclusively() | ConditionObject cannot verify ownership properly | Implement the hook based on owner and state |
| Using owner metadata for shared mode | One owner cannot represent multiple readers/permit holders | Encode shared access count in state |
| Treating the owner field as a visibility mechanism | May read stale metadata or bypass synchronization | Rely on acquire/release and memory contracts |

## 11. Self-check exercises

1. Distinguish the roles of getState() and getExclusiveOwnerThread() in a mutex.
2. Why must compareAndSetState(0, 1) be used before recording the owner?
3. If thread A owns the mutex and thread B calls unlock(), how should the synchronizer react?
4. For a reentrant lock, what does state equal to 3 represent? After one release, is the owner cleared?
5. Why does tryRelease() return true only when the hold count reaches 0?
6. Describe how ConditionObject.await() releases and reacquires the entire hold count.
7. Which condition operations does isHeldExclusively() protect?
8. Why can owner metadata not replace CAS on state?
9. Why should a semaphore not use a single exclusive owner to represent threads holding permits?
10. A synchronizer allows a different thread to release a permit. How do its ownership rules differ from a mutex?

## 12. Principles for applying in modern Java

- Treat exclusive owner as metadata supporting ownership checks, while state is the foundation of the acquire/release algorithm.
- Record the owner only after the thread has successfully won state.
- Check the owner before releasing exclusive access.
- For reentrant locks, keep the owner until the hold count reaches 0.
- Return true from tryRelease() only when the synchronizer has been completely released.
- Implement isHeldExclusively() accurately if the synchronizer supports ConditionObject.
- Do not use owner metadata to replace CAS, locks, or memory ordering.
- Do not apply exclusive owner to shared synchronizers with multiple permit holders.
- In typical applications, prefer ReentrantLock, Semaphore, and standard JDK synchronizers instead of building custom AQS.

## References

- [Java SE 25 API – AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html) — metadata about the thread owning exclusive access.
- [Java SE 25 API – AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html) — state, acquire/release, ownership hook, and ConditionObject.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — example of a reentrant exclusive synchronizer provided by the JDK.
- [Java SE 25 API – Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html) — wait and signal contract bound to a lock.
- [Java SE 25 API – Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html) — permit-based shared synchronizer.
