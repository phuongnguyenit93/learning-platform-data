# Multiple Condition Instances Sharing One Lock

## 1. Why does one Lock need multiple Conditions?

In a concurrent program, multiple threads may have to wait for different conditions before continuing. With a bounded buffer:

- Producers may only add elements when the buffer is **not full**.
- Consumers may only take elements when the buffer is **not empty**.

Both groups operate on a single shared state, the buffer, so a lock is needed to protect that state. However, the two groups wait for two different conditions. If everyone waits on one condition, waking one waiter can pick the wrong group.

Condition in java.util.concurrent.locks solves this: from one Lock, multiple independent condition queues can be created. Each condition represents a state condition or a group of waiters. When state changes, code wakes the right group capable of making progress.

This has been a standard API since Java 5 and continues to apply in modern Java. Condition is useful when a data structure has multiple distinct waiting states, such as bounded buffers, resource coordinators, or multi-phase processing queues.

After this lesson, you can:

- Create multiple Conditions from the same Lock.
- Distinguish the lock protecting state from conditions representing waiting conditions.
- Design notEmpty and notFull for producer-consumer.
- Understand why a shared condition can wake the wrong waiter.
- Use await, signal, and signalAll according to contract.
- Handle spurious wakeups, interruption, timeouts, and multiple waiters qualifying simultaneously.

## 2. Lock and Condition serve two different roles

A Lock protects the shared state region. A Condition manages threads waiting on a predicate related to that state.

Example:

```java
Lock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

| Component | Role |
| --- | --- |
| lock | Protects the buffer and related state variables |
| notEmpty | Group of consumers waiting until the buffer has elements |
| notFull | Group of producers waiting until the buffer has space |

The two conditions are not two independent locks. They share the same lock, so every check or modification of predicates must occur while holding this lock.

Condition does not check predicates automatically and does not guarantee the condition is still true when a waiter wakes up. It only provides a wait and wakeup mechanism. Application code must check the actual state inside a while loop.

## 3. A single shared Condition can wake the wrong waiter

Suppose a structure has multiple producers waiting because no space remains and multiple consumers waiting because there is no data yet. If producers and consumers wait on the same condition:

1. A consumer takes an element, creating free space in the buffer.
2. The consumer calls signal on the shared condition.
3. Condition may wake another consumer instead of a producer needing space.
4. The woken consumer reacquires the lock, checks and sees the buffer is still empty, and goes back to waiting.
5. The appropriate producer stays asleep even though the buffer now has space.

Without a subsequent state change to emit a signal, the system can stall. This is why conditions should be separated by predicate group.

```text
Một Lock bảo vệ buffer
          |
          +---- Condition notEmpty
          |          |
          |          +---- Consumer 1 chờ
          |          +---- Consumer 2 chờ
          |
          +---- Condition notFull
                     |
                     +---- Producer 1 chờ
                     +---- Producer 2 chờ

Producer thêm phần tử  ---> signal(notEmpty)
Consumer lấy phần tử    ---> signal(notFull)
```

When adding an element, the producer wakes a waiter in the notEmpty group. When taking an element, the consumer wakes a waiter in the notFull group. Grouping directs signals toward threads capable of proceeding.

## 4. Rules for using multiple Conditions

A standard workflow:

1. Acquire the lock.
2. Check the predicate protected by the lock.
3. If the predicate is not yet true, call await on the corresponding condition.
4. When woken up, await reacquires the lock before returning.
5. Recheck the predicate in while.
6. Modify the state.
7. Call signal or signalAll on the condition of the group that can make progress.
8. Release the lock in finally.

Producer example:

```java
lock.lock();
try {
    while (bufferIsFull()) {
        notFull.await();
    }

    addItem(item);
    notEmpty.signal();
} finally {
    lock.unlock();
}
```

Consumer example:

```java
lock.lock();
try {
    while (bufferIsEmpty()) {
        notEmpty.await();
    }

    Item item = removeItem();
    notFull.signal();
    return item;
} finally {
    lock.unlock();
}
```

The crucial point is that updating the predicate and sending the signal reside in the same region protected by the lock. As a result, another thread cannot squeeze between checking the predicate and transitioning to wait in a way that loses the signal.

## 5. await releases the lock and reacquires the lock

When a thread calls condition.await():

- The thread must own the lock bound to the condition.
- await registers the thread in the condition wait set and releases the lock during the wait operation.
- Another thread can acquire the lock to modify state and call signal.
- When signaled, timed out, or interrupted, the waiter must compete to reacquire the lock.
- await only proceeds after the waiter has reacquired the lock; at that point the caller rechecks the predicate.

signal does not transfer lock ownership immediately. The thread calling signal continues holding the lock until leaving the critical section or releasing the lock itself. The woken waiter must wait for the lock to become available.

With ReentrantLock, await releases the lock while waiting and restores the lock-holding state when continuing. Therefore, the caller must still have a matching unlock in finally.

## 6. Why must the predicate be checked in while?

Do not use:

```java
lock.lock();
try {
    if (buffer.isEmpty()) {
        notEmpty.await();
    }
    return buffer.remove();
} finally {
    lock.unlock();
}
```

Correct pattern:

```java
lock.lock();
try {
    while (buffer.isEmpty()) {
        notEmpty.await();
    }
    return buffer.remove();
} finally {
    lock.unlock();
}
```

There are three reasons:

1. **Spurious wakeup:** await is permitted to return without a corresponding signal.
2. **Contention after signal:** the waiter was woken up, yet another consumer may take the element before the waiter reacquires the lock.
3. **Predicate may change:** a signal indicates state may have changed; it does not assert that the condition is still true when the waiter resumes.

This rule applies to every condition: place await inside a while loop checking the predicate protected by the corresponding lock.

## 7. Complete example: bounded buffer with notEmpty and notFull

The example below uses a ReentrantLock to protect an ArrayDeque, along with two separate conditions for producers and consumers. The buffer has a fixed capacity, rejects null, and supports timed waiting operations.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class ConditionBuffer<E> {
    private final Queue<E> items = new ArrayDeque<>();
    private final int capacity;
    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public ConditionBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        Objects.requireNonNull(item, "item");
        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();
            }

            items.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }

            E item = items.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public boolean offer(E item, long timeout, TimeUnit unit)
            throws InterruptedException {
        Objects.requireNonNull(item, "item");
        long remaining = unit.toNanos(timeout);

        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                if (remaining <= 0L) {
                    return false;
                }
                remaining = notFull.awaitNanos(remaining);
            }

            items.add(item);
            notEmpty.signal();
            return true;
        } finally {
            lock.unlock();
        }
    }

    public E poll(long timeout, TimeUnit unit)
            throws InterruptedException {
        long remaining = unit.toNanos(timeout);

        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                if (remaining <= 0L) {
                    return null;
                }
                remaining = notEmpty.awaitNanos(remaining);
            }

            E item = items.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return items.size();
        } finally {
            lock.unlock();
        }
    }
}
```

### 7.1. Reading the put flow

put acquires the lock interruptibly. If the buffer is full, the producer waits on notFull. When a consumer takes an element and signals notFull, the producer is removed from the condition wait set, waits to reacquire the lock, and rechecks capacity.

When space is available, the producer adds the element and signals notEmpty, waking a consumer waiting for data. The lock is only released upon exiting try, even if the operation throws an exception.

### 7.2. Reading the take flow

take waits on notEmpty when the buffer is empty. After acquiring the lock and seeing the buffer has elements, the consumer takes one element and signals notFull to notify a producer that new space is available.

Producers and consumers do not wait on the same condition, so a signal does not wake the wrong type of waiter.

### 7.3. Reading the timed offer and poll flows

Both timed methods use awaitNanos to track remaining time. On each wakeup, they recheck the predicate. If time expires while the condition is still unsatisfied, offer returns false and poll returns null.

Timeout here bounds the condition wait time. When a waiter is signaled yet must wait a long time for the lock, actual elapsed time before the method returns can be affected by lock contention and thread scheduling.

## 8. When signal and when signalAll?

signal wakes one waiter on the condition. signalAll wakes all waiters waiting on that condition. The choice depends on how many waiters can make progress after the state change.

| State change | Suggestion | Reason |
| --- | --- | --- |
| Adding one element to buffer | notEmpty.signal() | Usually only one consumer can take the new element |
| Taking one element from buffer | notFull.signal() | Usually only one producer can use the new free space |
| Adding a batch of multiple elements | Can signal multiple times or signalAll | Multiple consumers can continue |
| Closing resource and all waiters must exit | signalAll on relevant conditions | All waiter groups need to wake up to check closed state |
| Config change qualifying multiple waiters simultaneously | Consider signalAll | Should not leave eligible waiters asleep forever |

signalAll can wake multiple threads at the same time. They still must acquire the lock one thread at a time, then recheck the predicate. If only one thread can make progress, the remaining threads go back to waiting. This overhead is commonly called thundering herd.

### 8.1. A signal is not resource ownership

Do not interpret signal as “the waiter is guaranteed to receive an element” or “the lock is immediately transferred to the waiter”. Signal only makes a waiter eligible to compete for the lock. When the waiter runs, it must recheck state.

### 8.2. When multiple elements or multiple slots are freed

If a consumer removes a batch of 10 elements from the buffer, up to 10 new slots may become available. Calling only a single notFull.signal() can cause one producer to wake up, add one element, and go back to waiting, while other producers stay asleep even though space remains in the buffer.

There are two common approaches:

- Call signal multiple times matching the number of waiters that can proceed, when the number of freed slots is known and the protocol is clear.
- Call signalAll so all waiters recheck the predicate; this approach is simpler but can cause contention.

Do not choose signalAll mechanically for every change; consider waiter count, wakeup cost, and actual progress potential.

## 9. One Condition or multiple Conditions?

| Design | Advantage | Limitation |
| --- | --- | --- |
| One condition for all waiters | Simple structure when there is only one predicate/wait group | signal may wake an inappropriate waiter |
| Multiple conditions on the same lock | Separates waiters by predicate; targeted signals | Must manage the right condition corresponding to each predicate |
| Multiple separate locks | Can reduce contention between independent states | More complex; may require multiple locks and lock ordering rules |

Use multiple conditions when:

- Groups of threads wait on different predicates over the same state.
- Waking the wrong waiter can reduce progress or cause stalls.
- A state change is only meaningful to a specific waiter group.

There is no need to create a separate condition for every variable. A Condition should represent a meaningful wait condition in the concurrency protocol, such as “has data”, “has capacity”, “closed”, or “threshold reached”.

## 10. Closed state and waking multiple waiter groups

A real buffer may need to support closing. When the buffer closes:

- Producers waiting on notFull must be woken up to learn they can no longer add.
- Consumers waiting on notEmpty must be woken up to learn no new data will arrive.
- Consumers may continue taking remaining data before receiving the end state, depending on the buffer's contract.

Because waiters reside on two different conditions, closing must signal both groups:

```java
lock.lock();
try {
    closed = true;
    notFull.signalAll();
    notEmpty.signalAll();
} finally {
    lock.unlock();
}
```

After waking up, producers/consumers must check closed alongside their own predicate in a while loop or an equivalent state-checking loop. For example:

```java
while (items.size() == capacity && !closed) {
    notFull.await();
}
if (closed) {
    throw new IllegalStateException("buffer is closed");
}
```

The snippet above only illustrates the producer condition. The consumer contract must clearly decide: if closed yet items still remain, keep returning items; if closed and the buffer is empty, return a sentinel/end result or throw an exception. The closed state must be read and written under the same lock.

## 11. Interruption and timeout in Condition

await and awaitNanos can throw InterruptedException. When the exception is thrown, the thread has already reacquired the lock before leaving the await call. Therefore, the outer try/finally structure must still release the lock:

```java
lock.lock();
try {
    while (!conditionIsSatisfied()) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

If the calling method can declare throws InterruptedException, propagating the exception is usually the clearest choice. If it cannot propagate, restore the interrupt flag after catching the exception:

```java
try {
    condition.await();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not swallow interruption and continue as if the thread had never received a stop request. With timeouts, use the remaining time returned from awaitNanos instead of restarting the full timeout after each wakeup.

## 12. Memory visibility and happens-before

Condition works with Lock to guarantee visibility:

- A thread updates the predicate while holding the lock.
- That thread calls signal or signalAll while still holding the lock.
- The waiter wakes up and reacquires the same lock before continuing.
- Modifications made before releasing the lock are visible to the waiter after acquiring the lock.

Signal does not replace a lock and does not automatically publish data if code updating state lies outside the locking protocol. All predicate reads/writes must use the same lock for proper happens-before relationships.

For example, if a producer adds an item to the queue without holding the lock while a consumer checks queue.isEmpty() under the lock, splitting synchronization like that breaks the protocol. Condition is only correct when the predicate and waiting operations are coordinated via the same lock.

## 13. Common mistakes when using multiple Conditions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Producers and consumers waiting on the same condition then calling signal | May wake the wrong waiter group | Separate notFull and notEmpty |
| Using if around await | Spurious wakeups or contention can leave predicate false | Use while |
| Calling signal before updating predicate | Waiter wakes up while state is not ready | Update state first, signal inside same locked region |
| Calling signal without holding lock | Violates Condition contract | Acquire the right lock before signaling |
| Thinking signal transfers lock immediately | Waiter still must compete to reacquire lock | Base post-await logic on the condition |
| Signaling only one waiter after freeing multiple slots | Some eligible producers stay asleep | Signal enough times or signalAll |
| Forgetting to wake one condition on close | One waiter group may wait forever | Wake all affected waiter groups |
| Using condition with a different lock | Does not protect same predicate, may throw exception | Use the exact lock that created the condition |
| Holding lock while calling slow I/O | Increases contention and can cause deadlock | Only hold lock around brief state operations |
| Creating conditions without defining predicates | Hard to know when to signal | Name after conditions such as notEmpty, notFull |

## 14. Self-check exercises

### Exercise 1: Why are two Conditions needed?

A bounded buffer has producers waiting when full and consumers waiting when empty. Why should notFull and notEmpty be two separate conditions?

**Answer:** The two groups wait on different predicates. Separating conditions lets producers wake consumers when data is available and consumers wake producers when space is available, avoiding signal picking the wrong type of waiter.

### Exercise 2: Does signal release the lock?

A producer calls notEmpty.signal() while holding the lock. Can the woken consumer immediately run inside the producer's critical section?

**Answer:** No. The producer keeps holding the lock until it releases it. The woken consumer must compete to reacquire the lock before await returns.

### Exercise 3: Why is while needed?

A consumer is signaled on notEmpty, but when it reacquires the lock the queue is already empty. What could have happened?

**Answer:** Another consumer may have taken the element first, or a spurious wakeup occurred. The while loop rechecks the predicate and continues waiting if the queue is still empty.

### Exercise 4: Adding a batch

An operation adds 5 elements, allowing 5 consumers to proceed. Is calling signal once sufficient?

**Answer:** Probably not; only one waiter is woken up. You can signal multiple times matching the number of waiters that can proceed, or use signalAll and let each consumer recheck the predicate.

### Exercise 5: Closing the buffer

A buffer has producers waiting on notFull and consumers waiting on notEmpty. When closing the buffer, which condition needs to be woken?

**Answer:** Both. Producers need to know they can no longer add; consumers need to know the buffer is closed and can exit once remaining data has been taken.

### Exercise 6: Condition and lock

Can notEmpty.await() be called while holding a different ReentrantLock than the lock that created the condition?

**Answer:** No. You must hold the exact lock bound to the condition. With ReentrantLock, calling with the wrong lock throws IllegalMonitorStateException.

### Exercise 7: Does multiple Conditions mean multiple locks?

One ReentrantLock creates three conditions. Do these three conditions protect three independent state regions?

**Answer:** No. They are different wait sets attached to the same lock. The lock still protects the shared state; conditions only group waiting threads by predicate.

### Exercise 8: signal or signalAll?

When one element is added to a buffer with 20 waiting consumers, what is a reasonable default choice?

**Answer:** signal is usually sufficient since only one consumer can take the new element. If an operation adds multiple elements or a state change qualifies multiple consumers, consider signaling multiple times or signalAll.

## 15. Reference materials

- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, signalAll, timeout, and interruption contract.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): memory synchronization relationships and locking contract.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): creating conditions and reentrant lock implementation.
- [Java SE 25 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): example of a built-in bounded queue coordinating producer-consumer.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): producer-consumer contract and memory consistency.

**Remember:** A single Lock can create multiple Conditions to partition waiting threads by predicate. With a bounded buffer, producers wait on notFull and consumers wait on notEmpty; each side signals the other group's condition after updating state. Always hold the right lock, check the predicate in while, and choose signal/signalAll based on how many waiters can genuinely make progress.
