# Documenting State and Invariants Guarded by Each Lock

## 1. Each lock needs a clear protection contract

In a multithreaded program, an object can contain multiple related fields. If one thread updates one field while another thread reads another field, the program may observe an inconsistent state even though each individual assignment looks simple.

`Lock` solves access coordination, but simply using `ReentrantLock` and calling `lock()`/`unlock()` is not enough. Code readers need to know **which lock protects which data, which invariants must hold, and which conditions cause threads to wait**. If that contract is not explicitly documented, a new method may read or modify a field outside the lock, signal the wrong condition, or acquire multiple locks in opposite orders.

With `Lock` and `Condition`, documentation should tie three concepts together:

- **Protected state:** the fields and data structures guarded by the lock.
- **Invariant:** relationships that must always hold among fields when no thread holds the lock.
- **Guard predicate:** the state expression that must be true before an operation proceeds; if false, the thread waits on the corresponding Condition.

For example, a bounded buffer contains an `items` array, indices `putIndex`, `takeIndex`, and `count`. One lock protects all four fields. The invariant is `0 <= count <= items.length`; producers may only add when `count < items.length`; consumers may only take when `count > 0`. These two predicates correspond to the two conditions `notFull` and `notEmpty`.

The Lock/Condition API was introduced in Java 5 and remains the foundation of explicit synchronization in modern Java. This lesson focuses on how to design and document this contract so others can verify correctness when reading, modifying, and extending code.

After this lesson, you can:

- List precisely the data guarded by each lock.
- Write verifiable invariants and guard predicates.
- Bind each Condition to its corresponding lock and predicate.
- Explain why await must reside inside a while loop.
- Place signal after state updates under the same lock.
- Distinguish notifications from actual data state.
- Document acquisition order for multiple locks and avoid deadlocks.
- Review field/method additions to detect unlocked accesses.

## 2. Locks protect state, not just code blocks

A lock is meaningful when every read/write path to shared state obeys the same rule. If `balance` is protected by `accountLock`, all methods reading or modifying balance must hold that lock, unless another synchronization protocol is explicitly documented.

~~~java
private final ReentrantLock accountLock = new ReentrantLock();
private long balance;

public long balance() {
    accountLock.lock();
    try {
        return balance;
    } finally {
        accountLock.unlock();
    }
}

public void deposit(long amount) {
    if (amount <= 0L) {
        throw new IllegalArgumentException("amount must be positive");
    }

    accountLock.lock();
    try {
        balance += amount;
    } finally {
        accountLock.unlock();
    }
}
~~~

Here, the lock protects the `balance` field and business invariants related to money updates. Validating `amount` checks local input data and can happen before acquiring the lock. However, reading and modifying balance must occur inside the critical section.

Lock documentation should clearly state:

- Lock name and ownership scope.
- Which fields/objects are protected.
- Which methods must hold the lock when accessing those fields.
- Invariants that must hold before unlocking.
- Whether any fields are immutable or volatile and do not belong to this lock.
- Whether any methods require the caller to already hold the lock.

Do not write vaguely “this class is thread-safe”. Specify the exact mechanism and scope so reviewers can determine whether a new field is properly protected.

## 3. Invariants describe valid data states

An invariant is a condition that must always be true at every point where another thread can observe protected state. Inside a critical section, a method may temporarily break an invariant while updating multiple fields, provided it restores the invariant before releasing the lock.

Circular buffer example:

| Field | Role | Invariant |
| --- | --- | --- |
| `items` | Array storing elements | Must not change size after creation |
| `putIndex` | Next write position | `0 <= putIndex < items.length` |
| `takeIndex` | Next read position | `0 <= takeIndex < items.length` |
| `count` | Number of current elements | `0 <= count <= items.length` |

Coupled invariants:

- Buffer is empty when `count == 0`.
- Buffer is full when `count == items.length`.
- On each successful put, `count` increments by exactly one and `putIndex` advances circularly.
- On each successful take, `count` decrements by exactly one and `takeIndex` advances circularly.
- A slot is written before `count` is incremented so a consumer cannot read an unpublished element.
- A slot reference is cleared upon removal so unnecessary objects are not retained.

A good invariant is concrete enough that reviewers can locate relevant assignments and verify all of them are under the appropriate lock. If an invariant is only described as “data is always valid”, the documentation is not yet helpful for code review.

## 4. Guard predicate is the condition for a thread to proceed

A guard predicate is computed from protected state. It is not a separate notification flag and not state stored by Condition.

For a bounded buffer:

| Condition | Guard predicate to continue | Threads wait when |
| --- | --- | --- |
| `notEmpty` | `count > 0` | `count == 0` |
| `notFull` | `count < items.length` | `count == items.length` |

A consumer may only take an element when `count > 0`. A producer may only write when space remains. Predicates must be checked while holding the lock protecting `count` and `items`.

This forms a protocol:

1. Acquire the lock.
2. Read protected state and check the predicate.
3. If the predicate is false, call `await()` on the corresponding Condition.
4. When await returns, the thread has reacquired the lock; recheck the predicate.
5. When the predicate is true, modify state and restore invariants.
6. Signal waiters that may continue thanks to the new state.
7. Release the lock in `finally`.

If the predicate is checked outside the lock, a thread may observe stale state or miss the moment another thread changes state and signals. The predicate, await, and data updates must belong to the same locking protocol.

## 5. Which lock and which predicate is a Condition bound to?

A `Condition` is created from a `Lock` object via `lock.newCondition()`. That Condition coordinates threads holding the same lock and waiting on a specific state condition.

~~~java
private final ReentrantLock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
~~~

The two Conditions share a single lock because both predicates depend on the same buffer state. However, they represent two different groups of waiters:

- Consumers wait on `notEmpty` because there are no elements to take.
- Producers wait on `notFull` because there is no space left to add.

Documentation should record for each Condition:

| Item | What to document |
| --- | --- |
| Name | Name expressing the predicate, e.g. `notEmpty` |
| Owning lock | Which lock the Condition was created from |
| Predicate | State expression that must be true to continue |
| Waiters | Which operation/thread group waits on the Condition |
| State transition | Which methods can change the predicate from false to true |
| Notification | When to call `signal()` vs. `signalAll()` |
| Recheck | Which predicate is rechecked after `await()` |

Do not name a condition after an action like `wakeProducer` if that name does not express the state condition. `notFull` clearly states the predicate; it helps reviewers find where producers wait and where consumers must signal after taking an element.

## 6. await must be in while, not if

`Condition.await()` can return due to a signal, an interrupt, or a spurious wakeup. Additionally, after being woken up, a thread may have to wait to reacquire the lock; meanwhile another thread may change state, making the predicate false again.

Therefore, the correct pattern is:

~~~java
lock.lock();
try {
    while (!predicate()) {
        condition.await();
    }

    // Predicate đúng khi đang giữ lock.
    performStateChange();
} finally {
    lock.unlock();
}
~~~

Do not use:

~~~java
lock.lock();
try {
    if (!predicate()) {
        condition.await();
    }

    // Không an toàn: predicate có thể vẫn sai.
    performStateChange();
} finally {
    lock.unlock();
}
~~~

The `while` loop ensures the predicate is rechecked after every wakeup. This handles both spurious wakeups and contention among multiple waiters.

Documenting a Condition must explicitly note that **the predicate must be rechecked**, rather than describing `signal()` as confirmation that the waiter is guaranteed permission to proceed. A signal only notifies that a suitable state may have appeared; the waiter must still acquire the lock and check state.

## 7. How does await release and reacquire the lock?

When a thread calls `condition.await()` while holding the associated lock, the waiting operation atomically releases the lock and puts the thread into a waiting state. When signaled or interrupted, the thread must reacquire the lock before await returns.

Conceptual sequence:

~~~text
Thread A: producer                 Thread B: consumer
-------------------                -------------------
lock.lock()
check notFull
write item
count = count + 1
notEmpty.signal()
unlock()
                                   lock.lock()
                                   check count > 0
                                   read item
                                   count = count - 1
                                   notFull.signal()
                                   unlock()
~~~

In the case where the consumer is already waiting:

~~~text
Consumer                         Producer
--------                         --------
lock.lock()
count == 0
notEmpty.await()
  |
  +-- nhả lock và chờ ------------>
                                 lock.lock()
                                 ghi item
                                 count++
                                 notEmpty.signal()
                                 unlock()
  <------------ được đánh thức
lấy lại lock
kiểm tra count > 0
đọc item
unlock
~~~

Signal does not release the lock automatically. The producer continues holding the lock until unlock; the consumer can only proceed after reacquiring the lock. This is why state transitions and signaling typically reside in the same critical section.

If await is called without holding the associated lock, standard Condition implementations throw `IllegalMonitorStateException`. Do not call signal from a thread not owning the lock if the implementation requires the lock to be held; with Conditions created by ReentrantLock, you must hold the lock when signaling.

## 8. Update state first, signal afterward

A signal is not data and does not replace updating state. The correct order is:

1. Hold the lock.
2. Modify the protected state.
3. Restore invariants.
4. Signal waiters whose predicate may have become true.
5. Release the lock.

Producer example:

~~~java
lock.lock();
try {
    while (count == items.length) {
        notFull.await();
    }

    items[putIndex] = element;
    putIndex = (putIndex + 1) % items.length;
    count++;

    notEmpty.signal();
} finally {
    lock.unlock();
}
~~~

If you signal before updating `count`, a waiter may wake up and upon reacquiring the lock find the predicate is still false and have to wait again. If you only signal without changing state, the waiter has no valid reason to continue.

You should also not rely on a signal as a stored token. If no thread is waiting when signal is called, the notification is not preserved for a thread arriving later to claim automatically. The new data state is what persists; a later-arriving thread checks the predicate and proceeds if the predicate is already true.

## 9. signal or signalAll?

`signal()` wakes one waiter waiting on the Condition. `signalAll()` wakes all waiters on the Condition; each waiter must then compete to reacquire the lock and check the predicate.

| Situation | Usually appropriate choice | Reason |
| --- | --- | --- |
| One new element added, one consumer can take | `notEmpty.signal()` | One waiter can proceed |
| One slot freed, one producer can add | `notFull.signal()` | One producer can proceed |
| One operation frees multiple slots | Possible `signalAll()` or signaling enough waiters per design | Multiple producers can continue |
| State change qualifies multiple waiters | `signalAll()` | Avoid leaving eligible waiters asleep |
| Waiters with different predicates on same Condition | Avoid mixing predicates; if unavoidable, design notifications carefully | signal may wake an inappropriate waiter |

`signalAll()` is simpler and safer in some situations where multiple waiters can proceed, but can cause a thundering herd: many threads wake up, contend for the lock, and most go back to waiting. `signal()` saves wakeups, yet requires confidence that the woken waiter belongs to the group able to proceed.

A good design usually creates separate Conditions for each independent predicate. Then `notEmpty` contains only consumers and `notFull` contains only producers, making signal selection more accurate.

## 10. Complete example: bounded buffer with two Conditions

The example below shows how to make protected state, invariants, and predicates explicit through code structure. Syntax is Java 5 compatible.

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Object[] items;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        items = new Object[capacity];
    }

    public void put(E element) throws InterruptedException {
        if (element == null) {
            throw new NullPointerException("element");
        }

        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                notFull.await();
            }

            items[putIndex] = element;
            putIndex = (putIndex + 1) % items.length;
            count++;

            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                notEmpty.await();
            }

            E element = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return element;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Class contract:

| Component | Contract |
| --- | --- |
| Lock | `lock` protects `items`, `putIndex`, `takeIndex`, `count` |
| Invariant | `0 <= count <= items.length`; both indices always remain within array bounds |
| `notEmpty` | Predicate `count > 0`; consumers wait when `count == 0` |
| `notFull` | Predicate `count < items.length`; producers wait when buffer is full |
| `put()` | Wait for notFull, write slot, increment count, signal notEmpty |
| `take()` | Wait for notEmpty, take and clear slot, decrement count, signal notFull |
| `size()` | Read count under the same lock |

`lockInterruptibly()` allows threads to be interrupted while waiting to acquire the lock. `await()` can also throw `InterruptedException`. In both cases, `finally` ensures the lock is released if the thread acquired it successfully. If await throws an exception, Condition reacquired the lock before throwing per contract, so finally must still unlock.

## 11. Documenting locks right next to fields and classes

A useful comment should sit near the lock and protected state, where someone modifying the code sees it before adding a field or method.

~~~java
/**
 * Thread-safety contract:
 *
 * Lock:
 *   stateLock protects entries, size, and generation.
 *
 * Invariants while stateLock is released:
 *   0 <= size && size <= entries.length
 *   size equals the number of occupied entries
 *   generation increases after each committed mutation
 *
 * Conditions:
 *   notEmpty: size > 0; consumers await while size == 0.
 *   notFull: size < entries.length; producers await while full.
 *
 * Signaling:
 *   putEntry updates entries/size before signaling notEmpty.
 *   removeEntry updates entries/size before signaling notFull.
 *
 * Lock order:
 *   stateLock must be acquired before auditLock.
 */
~~~

Comments must match the code. When adding a new field belonging to the same invariant, update the protected state list and accessing methods. When adding a Condition, document the predicate and waiter group. When changing lock acquisition order, update the lock order and check all relevant call paths.

Do not write a comment “protected by stateLock” for a field that has some access paths not holding the lock. If a field is protected by volatile or AtomicLong instead of the lock, explicitly document that separate mechanism so readers do not assume the lock covers it.

## 12. One lock protecting multiple related fields

Using a single lock for multiple related fields is usually easier for preserving invariants than creating one lock per field. For instance, `items`, `count`, `putIndex`, and `takeIndex` together describe one buffer; if each field had its own lock, put/take operations would have to acquire multiple locks and hold them in a consistent order.

Splitting locks can increase concurrency when state regions are independent, but requires answering:

- Do the fields share an invariant?
- Are there methods needing to read/update multiple fields together?
- Can state be divided into independent partitions?
- Does any operation need a consistent snapshot across multiple partitions?
- Is lock contention overhead actually a measured bottleneck?

Do not split locks just for the sake of having more locks. Every additional lock increases the number of relationships to document and acquisition orders to obey. If two fields must always change together, keeping them under the same lock usually reduces the risk of observing half-updated states.

## 13. Multiple locks: explicitly document acquisition order

Deadlock can occur when two threads acquire the same two locks in opposite orders:

~~~text
Thread A                         Thread B
--------                         --------
holds lockA                      holds lockB
waits for lockB                   waits for lockA
       \                         /
        +------ deadlock --------+
~~~

Example:

- Thread A holds `accountLock`, then waits for `auditLock`.
- Thread B holds `auditLock`, then waits for `accountLock`.
- Each thread holds a lock the other thread needs; neither can proceed.

Documentation must state a global order, such as `accountLock` before `auditLock`, and every code path must obey it. If locks must be acquired by dynamic IDs, define a stable order based on unique IDs and always acquire in ascending order; handle the case where two IDs match so you do not lock the same object twice via two reference variables.

Fixed two-lock pattern:

~~~java
accountLock.lock();
try {
    auditLock.lock();
    try {
        updateAccountAndAudit();
    } finally {
        auditLock.unlock();
    }
} finally {
    accountLock.unlock();
}
~~~

Do not call arbitrary callbacks, listeners, or external code while holding multiple locks if avoidable. External code can call back into the system and acquire locks in a different order, producing hard-to-trace deadlocks.

## 14. lockInterruptibly, tryLock, and fairness are part of the contract

`Lock` provides multiple ways to acquire a lock:

| API | Meaning | When to consider |
| --- | --- | --- |
| `lock()` | Wait until lock is acquired; does not return on interrupt | Code paths needing lock waiting under normal contract |
| `lockInterruptibly()` | Can terminate waiting with InterruptedException | Tasks with cancellation or shutdown |
| `tryLock()` | Try acquiring immediately; returns false if not acquired | Avoiding waiting or implementing fallbacks |
| `tryLock(timeout, unit)` | Bounded wait and can be interrupted | Needing a deadline for lock acquisition |
| `unlock()` | Release one lock hold of the current thread | Always place in finally after successful lock |

With `ReentrantLock`, the constructor can take `true` to enable a fairness policy. A fair lock prioritizes longer-waiting threads per the lock's policy, but can reduce throughput and does not guarantee absolute fairness across all scheduling layers. Lock fairness also does not mean scheduler or whole-application fairness.

If using `tryLock()` to avoid waiting, clearly define what the caller does when it returns false: retry, return an error, use cached data, or skip the operation. Do not spin in a tight loop without backoff because it can worsen CPU contention.

## 15. Lock and memory visibility

Locks do not only prevent two threads from modifying data concurrently in a critical section. Unlocking and re-locking on the same lock object also creates memory synchronization relationships: actions before a thread unlocks are published to another thread after that thread successfully acquires the same lock.

Therefore, if thread A updates `count` and unlocks, and thread B acquires the same lock before reading `count`, B can observe the update published through that synchronization mechanism.

However, this guarantee only applies when threads obey the same protocol. If a reader reads the field outside the lock while a writer updates under the lock, the reader does not automatically receive visibility guarantees from that lock. Document clearly that every read/write path must hold the lock or use another explicitly defined publication mechanism.

Condition does not replace locks for protecting data. Condition coordinates waiting/waking; locks protect state and establish memory synchronization. Predicates must be checked while holding the lock.

## 16. Common mistakes when documenting Lock and Condition

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only naming the lock without listing protected state | New fields may be accessed outside the lock | List protected fields/objects and related methods |
| Not documenting invariants | Reviewers do not know which states are valid | Write verifiable expressions |
| Condition without a predicate | Readers do not know why threads wait | Document predicate and waiter group |
| Using if instead of while around await | Spurious wakeups or contention make operations run with false predicate | Recheck predicate in while |
| Signaling before updating state | Waiter wakes up while condition is still false | Update state then signal under lock |
| Thinking signal is a stored token | Later threads may wait even though signal happened | Predicate state is the source of truth |
| Forgetting unlock on exception paths | Other threads may be blocked indefinitely | Use try/finally |
| Reader does not acquire lock | No visibility/ordering guarantee from writer's lock | All access paths follow the same protocol |
| Splitting locks for fields sharing an invariant | Half-updated states and complex deadlocks | Keep under same lock or define transactions |
| Not documenting lock ordering | Two call paths acquire in opposite order causing deadlock | Establish a global order and follow it |
| Calling callbacks while holding a lock | Reentrant calls or lock inversion | Execute callbacks after releasing lock if possible |
| Using signalAll everywhere | Many threads wake up and contend unnecessarily | Choose signal/signalAll based on how many waiters can proceed |

## 17. Review process when adding a field or Condition

When a pull request adds a shared field, reviewers can follow this process:

1. Identify which existing lock the field belongs to; if it does not belong to a lock, document the other synchronization mechanism.
2. Find all places reading and writing the field, including getters, logging, callbacks, and package-private methods.
3. Verify every access path holds the right lock.
4. Update invariants to describe the relationship between the new field and existing fields.
5. If adding a Condition, document the predicate, waiters, and state transitions that can make the predicate true.
6. Verify await is inside while and uses the same lock protecting the predicate.
7. Verify state is updated before signaling.
8. Verify signal or signalAll wakes the right group of waiters.
9. If adding a second lock, update lock ordering and search for all paths acquiring multiple locks.
10. Verify exception/interrupt paths still release locks.
11. Check whether locks are held during I/O or external code calls.
12. Add tests for empty/full states, contention, interrupts, and shutdown.

Documentation does not replace tests or proofs, but makes synchronization assumptions visible. A reviewer can compare the contract against the code and catch non-compliant access paths before bugs appear in production.

## 18. Case study exercise

A `JobRegistry` class has fields:

- `jobs`: list of waiting jobs.
- `activeCount`: number of jobs currently processed by workers.
- `closed`: state indicating the registry has stopped accepting jobs.
- `notEmpty`: Condition for workers to wait for jobs.
- `hasCapacity`: Condition for producers to wait when the registry reaches its limit.

The development team plans to use a `ReentrantLock` named `stateLock`.

**Questions:**

1. Which fields need to be protected by `stateLock`?
2. Write the invariants among `jobs`, `activeCount`, capacity limit, and `closed`.
3. Which predicate allows a worker to take a job?
4. Which predicate allows a producer to submit?
5. When `submit()` adds a job, in what order must state be updated and the Condition signaled?
6. When a worker takes a job out of `jobs` and increments `activeCount`, which Condition might need to be signaled?
7. Why must workers use `while (jobs.isEmpty() && !closed)` around `notEmpty.await()`?
8. If `close()` wakes all workers, should signal or signalAll be used?
9. If adding `auditLock` to record history, where should the acquisition order rule for the two locks be documented?
10. If `jobs` is a concurrent collection, can `stateLock` be removed without analyzing invariants?

### Guided answers

1. If invariants involve all four fields, explicitly document that `stateLock` protects `jobs`, `activeCount`, `closed`, and related capacity metadata.
2. For example `0 <= activeCount`, `0 <= jobs.size()`, `jobs.size() + activeCount <= capacity`; when `closed == true`, new submissions are rejected. Exact invariants must match the business definition of capacity.
3. `!jobs.isEmpty() || closed`; a worker can take a job when one exists or exit when the registry is closed.
4. `!closed && jobs.size() + activeCount < capacity`.
5. Hold stateLock, check predicate in while, add job, preserve invariants then signal `notEmpty`, and finally unlock.
6. When activeCount increases, remaining free capacity may shrink so usually do not signal producers; when a job completes and activeCount decreases, signal `hasCapacity`.
7. Because spurious wakeups happen, waiters contend, and state can change before the thread reacquires the lock.
8. Usually use signalAll so all waiting workers wake up and recognize `closed`; each worker still checks the predicate in while.
9. Document in the class/lock contract, near lock declarations; every call path must acquire `stateLock` before `auditLock`.
10. No. A concurrent collection only protects individual operations per its contract; invariants across jobs, activeCount, and closed still require a shared synchronization protocol.

## 19. Checklist for writing a lock contract

For each lock in a class, document completely:

1. **Lock identity:** lock field name, lock type, and where created.
2. **Protected state:** which fields, arrays, maps, counters, or objects are guarded.
3. **Access rule:** which methods must hold the lock when reading/writing.
4. **Invariant:** which relationships must hold before releasing the lock.
5. **Guard predicates:** which conditions allow producers, consumers, or callers to proceed.
6. **Condition ownership:** which Condition is created from which lock.
7. **Waiter groups:** which thread groups wait on each Condition.
8. **Signal sites:** which state transitions call signal/signalAll and why.
9. **Await loop:** which predicate is rechecked after wakeup.
10. **Interrupt policy:** whether methods are interruptible and how callers handle interruption.
11. **Lock ordering:** global order when an operation needs multiple locks.
12. **External calls:** which callbacks/I/O must happen outside critical sections.
13. **Visibility:** whether any access paths use volatile/atomic instead of the lock.
14. **Lifecycle:** how shutdown/close wakes waiters and terminates threads.
15. **Tests:** tests for invariants, contention, spurious wakeups, interrupts, and deadlock timeouts.

A good lock contract specifies exactly which data is guarded, what valid states are, and under which predicate waiters are allowed to proceed. Condition is merely a waiting mechanism bound to a lock; signal does not replace state transitions, and await must always recheck the predicate in while. When a class has multiple locks, documenting acquisition order and keeping invariants properly scoped makes code easier to review, less prone to race bugs, and better at avoiding deadlocks in modern Java.
