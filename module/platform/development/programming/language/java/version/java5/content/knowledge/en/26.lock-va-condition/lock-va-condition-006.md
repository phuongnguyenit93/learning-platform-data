# Fairness Policies and Scheduling Guarantee Limits

In multithreaded programs, multiple threads may wait on the same lock or condition to continue work. **Fairness** is the policy deciding which waiting thread is prioritized to access the synchronization resource. Java provides a fair/non-fair option for several mechanisms such as `ReentrantLock`, `ReentrantReadWriteLock`, and `Semaphore`.

A fair lock can reduce situations where one thread repeatedly cuts ahead of threads that have waited longer. In return, coordination overhead is typically higher and throughput may decrease. More importantly, lock fairness only governs contention order at the synchronization mechanism; it does not turn the JVM or operating system into a real-time scheduler, does not guarantee a thread will run at an exact time, and does not impose an absolute bound on wait time.

This lesson belongs to the **Lock and Condition** chapter of the `JAVA_VERSION_JAVA5` module. The APIs presented still apply in modern Java. The focus is on how to choose a fairness policy, understand `Condition` queues, handle `tryLock`, and design synchronization without relying on scheduling guarantees that the API does not provide.

## 1. What does fairness in synchronization mean?

Suppose a lock is currently held by thread A. Threads B, C, and D arrive in order and wait to acquire the lock. When A releases the lock, a fair mechanism typically prioritizes the thread that has waited the longest in the contention queue.

```text
Lock đang do A giữ

B đến trước ----\
C đến sau -------+----> hàng đợi chờ lock
D đến cuối -----/

A unlock
   |
   v
Fair policy: ưu tiên thread đã chờ lâu nhất
Non-fair policy: thread mới có thể chen lên trước
```

Fairness is generally understood as **fairness at the point of granting the lock**, not a promise that the entire program runs in FIFO order. After a thread is granted the lock, it can still be paused by the scheduler, blocked by I/O, or yield CPU to another thread.

## 2. Fair and non-fair ReentrantLock

ReentrantLock uses a non-fair policy by default. Fair can be chosen at initialization:

```java
Lock unfairLock = new ReentrantLock();
Lock fairLock = new ReentrantLock(true);
```

With a fair lock, when multiple threads contend, the lock tends to prioritize the longest-waiting thread. With a non-fair lock, a new thread can acquire the lock ahead of a waiting thread if it arrives right as the lock is released.

| Criterion | Non-fair lock | Fair lock |
| --- | --- | --- |
| Lock granting under contention | May allow newly arriving threads to barge ahead | Prioritizes longer-waiting threads |
| Throughput | Usually higher due to avoiding strict queueing overhead | May be lower due to having to respect wait order |
| Wait time variance | Can be large; a thread may be delayed for a long time | Usually more predictable at the lock contention level |
| Starvation at the lock | Possible under sustained contention load | Reduces the risk of one thread repeatedly being bypassed |
| Work completion order | Not guaranteed | Not guaranteed |

Example of choosing a fair lock:

```java
private final ReentrantLock lock = new ReentrantLock(true);

public void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

Always place `unlock()` in `finally`. Fairness does not replace proper lock-release rules.

## 3. Fairness is not a real-time guarantee

A fair lock does not guarantee:

- That the thread will be given CPU immediately after being granted the lock.
- That the thread will acquire the lock within a specific number of milliseconds.
- That threads will complete their work in the order they acquired the lock.
- That a thread will never be delayed by GC, I/O, page faults, or the scheduler.
- That all other resources in the system will also be distributed fairly.

For example, B is granted the lock before C. Immediately after B acquires the lock, the scheduler may pause B. C cannot enter the critical section yet because B still holds the lock. When B resumes running depends on the scheduler and runtime factors.

Therefore, a fair lock can improve the fairness of **lock access**, but it is not a deadline or real-time scheduling mechanism. If business logic has deadlines, you must separately design timeouts, critical section duration limits, expiration handling, and latency monitoring.

## 4. tryLock can bypass fairness

This is an easily overlooked exception. With a `ReentrantLock` configured as fair, the `tryLock()` call does not participate in the fair queueing policy: if the lock is free, it can acquire it even if other threads have been waiting longer.

```java
ReentrantLock lock = new ReentrantLock(true);

if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

If fairness must be respected, use the timed overload:

```java
try {
    if (lock.tryLock(0, TimeUnit.SECONDS)) {
        try {
            updateSharedState();
        } finally {
            lock.unlock();
        }
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
```

`tryLock(0, unit)` acts much like an immediate try, yet still goes through the code path that considers the fairness policy and can detect interrupts. If you want to wait for a finite amount of time, pass a positive timeout.

| API | Waits? | Respects fair policy? |
| --- | --- | --- |
| `lock()` | Can wait until the lock is acquired | Yes |
| `lockInterruptibly()` | Can wait; can be interrupted | Yes |
| `tryLock()` | Does not wait | No; can barge ahead |
| `tryLock(timeout, unit)` | Waits at most timeout | Yes |
| `tryLock(0, unit)` | Does not wait by duration, but uses the timed overload | Yes |

When designing an abstraction that requires fairness, do not accidentally use `tryLock()` in one code branch and expect all access paths to follow fair ordering.

## 5. Fairness in ReentrantReadWriteLock

ReentrantReadWriteLock can be created in fair or non-fair mode:

```java
ReentrantReadWriteLock fairRw =
    new ReentrantReadWriteLock(true);

Lock readLock = fairRw.readLock();
Lock writeLock = fairRw.writeLock();
```

In fair mode, the lock attempts to follow the arrival order of waiting threads:

- A long-waiting writer can prevent newly arriving readers from continuing to barge in.
- When the lock is released, the longest-waiting writer or the group of readers that has waited longer than writers may be granted access per the lock's policy.
- Readers and writers must still obey compatibility rules: multiple readers can hold the read lock concurrently, whereas a writer needs exclusive access.

In non-fair mode, the granting order of read/write locks is not strictly determined. Throughput is typically higher, though readers or writers may be delayed for a long time under sustained contention.

Choose a fair read-write lock when preventing writer starvation or needing relative fairness between readers and writers is more important than maximum throughput. Choose non-fair when read/write workloads need high throughput and the system tolerates wait-time variance.

## 6. Lock fairness does not mean data FIFO

Three concepts must be kept separate:

| Concept | What is ordered |
| --- | --- |
| Fair lock | Which thread is prioritized to acquire the lock |
| FIFO queue | Which element is taken from the queue first |
| JVM/OS scheduler | Which thread is given CPU and runs at what time |

A fair lock does not automatically make a business queue FIFO. Conversely, a FIFO queue does not guarantee consumers receive CPU time fairly. If the system needs both properties, you must choose the corresponding queue structure and synchronization mechanism.

## 7. Condition: threads wait for a condition and must reacquire the lock

Condition allows one lock to have multiple wait queues according to different logical conditions. It is typically created from `Lock.newCondition()`:

```java
ReentrantLock lock = new ReentrantLock(true);
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Important operations:

- `await()` releases the current lock and waits for a signal or interrupt.
- `signal()` wakes up one thread waiting on the condition.
- `signalAll()` wakes up all threads waiting on the condition.

When a thread is signaled, it **does not immediately continue**. It must compete to reacquire the lock before `await()` returns. Therefore, lock fairness affects the reacquire order, but does not turn `signal()` into an immediate transfer of lock ownership.

## 8. Relationship between signal and fairness

General processing flow:

```text
Thread B                         Thread A
   |                                |
   | lock.lock()                    | lock.lock()
   | condition.await()              |
   | giải phóng lock                 | cập nhật trạng thái
   | chuyển sang condition queue    | condition.signal()
   |                                | unlock()
   |                                |
   | được chuyển sang hàng đợi lock |
   | chờ reacquire lock             |
   | lock được cấp lại              |
   | await() trở về                 |
```

`signal()` only notifies that a waiter may continue competing. The woken thread must reacquire the lock before continuing the code region after `await()`.

With a fair ReentrantLock, lock reacquire order prioritizes longer-waiting threads per the fair policy. However, do not assume every Condition or every lock implementation guarantees the exact same FIFO order for waiters. Rely on the contract of the implementation in use, and always write code that is correct even when signal order is not as expected.

## 9. Use while around await, do not use if

A thread waiting on a condition must recheck the predicate after waking up:

```java
lock.lock();
try {
    while (!conditionIsSatisfied()) {
        condition.await();
    }
    performOperation();
} finally {
    lock.unlock();
}
```

Do not write:

```java
if (!conditionIsSatisfied()) {
    condition.await();
}
performOperation();
```

Reasons:

- `await()` can return due to spurious wakeups.
- `signal()` does not guarantee the predicate is still true when the waiter reacquires the lock.
- Another thread can take the resource before the newly woken thread does.
- `signalAll()` can wake multiple threads, yet only some threads can satisfy the predicate.

The `while` loop ensures each thread rechecks the condition while holding the lock.

## 10. Bounded buffer example with two Conditions

The following example uses a fair ReentrantLock, one condition for producers waiting for space in the queue, and one condition for consumers waiting for elements in the queue:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock(true);
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity phải > 0");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (queue.size() == capacity) {
                notFull.await();
            }
            queue.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (queue.isEmpty()) {
                notEmpty.await();
            }
            E item = queue.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

In the example:

- Producers wait on `notFull` when the buffer is full.
- Consumers wait on `notEmpty` when the buffer is empty.
- After adding an element, the producer signals a consumer.
- After taking an element, the consumer signals a producer.
- `while` rechecks the condition after every wakeup.
- `lockInterruptibly()` allows a thread waiting for the lock to respond to interrupts.

A fair lock regulates contention to acquire the lock. It does not guarantee producers and consumers alternate strictly, nor does it guarantee an item is processed in a fixed amount of time.

## 11. signal or signalAll?

| Method | Behavior | When suitable |
| --- | --- | --- |
| `signal()` | Wakes one waiter | A state change usually allows only one waiter to proceed |
| `signalAll()` | Wakes all waiters | A state change may qualify multiple waiters or the predicate needs to be broadcast |

`signalAll()` does not mean all threads run through the critical section together. They still have to reacquire the lock, check the predicate one by one, and may go back to waiting.

Calling `signalAll()` too often can create a thundering herd effect: many threads wake up, contend for the lock, check the condition, and then most go back to sleep. Conversely, using `signal()` when a change can unblock multiple units of work can sometimes lower throughput if no subsequent signal occurs.

Choose based on the predicate and how many waiters can make progress, not out of habit.

## 12. Fairness in Semaphore

Semaphore also supports a constructor with a fairness parameter:

```java
Semaphore fairSlots = new Semaphore(10, true);
Semaphore nonFairSlots = new Semaphore(10);
```

A fair semaphore prioritizes threads that have waited longer at permit-granting time under contention. It is useful when limiting concurrent requests and wanting to avoid some threads repeatedly taking permits ahead of waiting threads.

Like ReentrantLock, `tryAcquire()` does not wait and does not respect the fairness setting; it can acquire a permit immediately when one is available. Timed acquire overloads go through the fair queueing policy.

Semaphore controls permit counts, not critical section ownership like a lock. Choose a semaphore when needing to limit the number of concurrent operations; choose a lock when needing to protect shared state with mutual-exclusion regions.

## 13. Performance trade-offs and the convoy effect

Fairness has costs:

- Threads must be managed in a stricter wait order.
- A slow thread or one paused by the scheduler at the head of the queue can force subsequent threads to wait, creating a convoy effect.
- Overall throughput may decrease compared to a non-fair lock.
- Wait-time variance across threads may decrease in contended workloads.

Non-fair locks often capitalize on situations where a currently running thread continues acquiring the lock right as it is released, reducing context switches and queueing overhead. However, under continuous load, some threads may be bypassed repeatedly.

Do not choose a fair lock simply because its name sounds safer. Identify whether the actual issue is starvation, tail latency, or throughput, then measure using a representative workload.

## 14. Observing fairness and contention

ReentrantLock provides several observation methods:

| API | Meaning |
| --- | --- |
| `isFair()` | Checks whether the lock is configured as fair |
| `isLocked()` | Checks whether the lock is currently held at the time of call |
| `isHeldByCurrentThread()` | Checks whether the current thread holds the lock |
| `getQueueLength()` | Estimates the number of threads waiting to acquire the lock |
| `hasQueuedThreads()` | Checks whether there are threads waiting in the lock queue |
| `hasWaiters(condition)` | Estimates whether threads are waiting on the condition; must hold the corresponding lock |
| `getWaitQueueLength(condition)` | Estimates the number of waiters on the condition; must hold the corresponding lock |

Queue length values are estimates and can change immediately after reading. Do not use them to write synchronization logic such as “if there are no waiters then skip signaling” or to decide business correctness.

Things to observe:

- Lock wait time at high percentiles (p95/p99).
- Lock hold duration and critical section length.
- Number of waiting threads and contention frequency.
- Throughput before/after changing the fair policy.
- Wait time by request group to detect starvation.

If lock hold duration is too long, changing the fair policy usually will not fix the root cause. Shorten critical sections or reduce shared state first.

## 15. When should a fair lock be chosen?

A fair policy is worth considering when:

- Many threads compete long-term and there are signs some threads are starving.
- Each thread needs a relatively fair opportunity to access.
- Wait-time stability is more important than maximum throughput.
- Critical sections are short and fairness overhead has been measured.
- There is an operational requirement to reduce variance across callers.

Non-fair is usually appropriate when:

- Throughput is the primary priority.
- Lock contention is low or lock hold durations are short.
- There is no evidence of starvation.
- The scheduler and workload already have other load-limiting mechanisms.

Fairness does not replace rate limiting, admission control, timeouts, cancellation, or lock granularity design. These mechanisms solve different problems.

## 16. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking a fair lock guarantees threads run on time | Fairness only regulates lock granting, not the CPU scheduler | Measure latency and design separate deadlines/timeouts |
| Using `tryLock()` and expecting fair ordering | Untimed `tryLock()` can barge ahead | Use `tryLock(timeout, unit)` if fairness must be respected |
| Thinking `signal()` immediately hands the lock to the waiter | The waiter must reacquire the lock before `await()` returns | Keep the predicate in `while` and understand the reacquire step |
| Using `if` around `await()` | Spurious wakeups can occur or the predicate may have changed | Always recheck with `while` |
| Calling `signalAll()` for every small change | Can cause a thundering herd | Choose signal or signalAll based on how many waiters can proceed |
| Using a fair lock to cure overly long critical sections | Threads still wait a long time while the lock is held | Shorten locked regions and avoid I/O inside locks |
| Treating queue length as an exact metric | The APIs only return an estimate at call time | Use metrics for observation, not as a synchronization condition |
| Thinking a fair lock guarantees completion order | A thread granted the lock first can still be paused by the scheduler | Separate lock-granting order from work completion order |
| Enabling fairness on every lock | Can lower throughput without solving the real issue | Only enable at contention points requiring fairness |

## 17. Practice exercises

### Exercise 1: Does a fair lock guarantee completion order?

Thread B waits for the lock before thread C. B is granted the lock first, but the scheduler pauses B immediately after acquiring the lock.

**Question:** Can we conclude B finishes the critical section before C?

**Answer:** We cannot conclude completion timing from fairness alone. B is prioritized for lock granting, but the scheduler can pause B; fairness does not guarantee CPU scheduling or completion order.

### Exercise 2: Why does tryLock jump the queue?

A `ReentrantLock(true)` is held by thread A; B is waiting. A unlocks and C calls `tryLock()` right as the lock becomes free.

**Answer:** Untimed `tryLock()` does not respect the fairness setting and can allow C to acquire the lock before B. Use the timed overload if the fair policy must apply.

### Exercise 3: Why must while be used?

A consumer waits on `notEmpty`. After being signaled and reacquiring the lock, another consumer has already taken the last element.

**Answer:** The first consumer must recheck the queue. If `if` were used, it could proceed as if the queue still had elements and cause an error. Use `while (queue.isEmpty()) await()`.

### Exercise 4: Choosing signal or signalAll

A producer adds exactly one element to a buffer where multiple consumers are waiting.

**Hint:** `signal()` is usually suitable because only one consumer can take the newly added element. If a state change qualifies multiple waiters or affects multiple predicate types, consider `signalAll()` or signaling per unit of resource.

### Exercise 5: Choosing fair or non-fair

A service has high throughput, low lock contention, and no recorded thread starvation. Is there a need to enable fair for every lock?

**Answer:** There is no default reason to enable it. Keeping non-fair is usually more reasonable; only switch when requirements or data prove fairness improves necessary behavior.

## 18. Rules for applying in modern Java

1. Use a fair `ReentrantLock` or `ReentrantReadWriteLock` when prioritizing longer-waiting threads is needed and the throughput cost is acceptable.
2. Remember lock fairness does not guarantee CPU scheduling, deadlines, or completion order.
3. Do not use untimed `tryLock()` if that code path must respect a fair policy; use the appropriate timed overload.
4. With `Condition`, `signal()` only wakes a waiter; the waiter must reacquire the lock before continuing.
5. Always place the predicate of `await()` in a `while` loop to handle spurious wakeups and post-signal contention.
6. Choose `signal()` or `signalAll()` based on the number of waiters that can make progress and avoid thundering herd.
7. Use `Semaphore` fairness when fairness in granting permits is needed; do not confuse permits with lock ownership.
8. Measure contention, wait times, and lock hold times before enabling fairness broadly.
9. Keep critical sections short and avoid I/O or uncontrolled callbacks while holding a lock.
10. Use timeouts, interrupts, and cancellation for time bounds; fairness does not replace these mechanisms.

Fairness is an access-coordination policy, not a promise about the execution schedule of the entire system. Understanding that boundary lets you choose fair or non-fair locks based on starvation, latency, and throughput requirements, while using `Condition` properly so threads wait and continue safely according to predicates.
