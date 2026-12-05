# Non-Cumulative Permits and Calling unpark Before park

## 1. LockSupport has a per-thread permit

`LockSupport` provides two foundational operations for pausing and waking threads: `park()` and `unpark(thread)`. The most important point is that each thread has one **binary permit** managed by LockSupport:

- If no permit is available, `park()` can block the thread until a wakeup signal arrives, the thread is interrupted, or the park operation wakes on its own.
- `unpark(thread)` grants a permit to the target thread. If the thread is currently parked, it can proceed; if the thread is not yet parked, the permit is retained for the next park call.
- A permit has only two states: present or absent. Multiple `unpark()` calls before the permit is consumed do not accumulate into multiple permits.

This is the meaning of **calling unpark before park**: a signal can arrive before the thread begins parking without being lost. The thread's next `park()` call will consume the available permit and not have to wait for that signal.

However, LockSupport is not a counting semaphore. Calling `unpark(thread)` multiple times in a row before the thread parks does not create a signal queue. One subsequent park call consumes only one permit.

`LockSupport` is a standard API used as a low-level coordination primitive in JDK synchronizers, including abstractions built on `AbstractQueuedSynchronizer (AQS)`. Normal applications should prefer `Lock`, `Condition`, `Semaphore`, `CountDownLatch`, or `BlockingQueue`; use LockSupport directly when building a specialized synchronizer or coordination protocol.

After this lesson, you will be able to:

1. Explain the single-bit permit associated with a thread.
2. Distinguish unpark before park from cumulative counting permits.
3. Understand why multiple unparks do not produce multiple wakeups.
4. Write a condition-based park loop and handle spurious returns.
5. Understand interruption, timeouts, and memory consistency.
6. Avoid lost wakeups by publishing state before unpark.
7. Distinguish LockSupport from Semaphore, Condition, and AQS.

## 2. Permits do not accumulate

Suppose thread T is not yet parked. Another thread calls:

```java
LockSupport.unpark(t);
LockSupport.unpark(t);
LockSupport.unpark(t);
```

LockSupport does not store three permits. T's permit state simply transitions to available once. When T next calls `park()`, that operation consumes the permit and can return immediately.

Illustration:

```text
Ban đầu:                 permit = 0
unpark(T):               permit = 1
unpark(T) lần nữa:       permit vẫn = 1
unpark(T) lần thứ ba:    permit vẫn = 1
T gọi park():            tiêu thụ permit, permit = 0
T gọi park() lần nữa:    có thể chặn
```

This is why a sequence of unparks cannot be used as an event counter. If a producer needs to report three events and a consumer must process all three, use a queue or atomic counter. LockSupport's permit only keeps a thread from missing a pending wakeup waiting to be consumed.

### 2.1. A permit belongs to the thread, not the blocker object

`park(blocker)` takes an object for diagnosing why a thread is waiting. The blocker object does not own the permit and does not create a separate permit.

If the same thread parks with blocker A and later parks with blocker B, the existing permit is still that thread's permit. There is no separate permit counter per blocker.

### 2.2. unpark without a target thread

Calling `LockSupport.unpark(null)` has no effect. The caller must hold a reference to the exact thread to wake and must safely publish/share that reference.

Do not rely on an unpublished thread reference or a thread that has not started; the API documentation notes there is no guarantee unpark takes effect if the target thread has not started.

## 3. unpark before park does not lose the signal

A common protocol has the form:

```text
Thread A (waiter)                 Thread B (signaller)

kiểm tra điều kiện
chuẩn bị park
                                  cập nhật điều kiện
                                  unpark(A)
park()
trở về nhờ permit đã được cấp
kiểm tra lại điều kiện
```

If B calls unpark after A checks the condition but before A actually parks, the permit is retained. When A calls park, it consumes the permit and does not sleep forever because the signal arrived beforehand.

This eliminates a common form of lost wakeup in primitives that only send signals without storing wakeup state. Yet the application must still manage its **business condition** separately. A permit does not tell you which condition changed, carries no payload, and does not replace volatile/atomic state variables.

### 3.1. Always check the condition before and after park

`park()` can return for many reasons. Therefore, park returning must not be interpreted as the business condition being true. Read state in a loop:

```java
while (!condition) {
    LockSupport.park(blocker);
}
```

The loop ensures the thread proceeds only when the condition is actually true. If park returns spuriously, due to an interrupt, or due to an unrelated unpark, the thread will re-check the condition.

## 4. One-shot signal example

The example below illustrates one waiter and one signaler. The signalled state is published via volatile; the waiter reference is also volatile so the signaler sees the registered thread.

```java
import java.util.concurrent.locks.LockSupport;

final class OneShotSignal {
    private volatile boolean signalled;
    private volatile Thread waiter;

    void await() throws InterruptedException {
        waiter = Thread.currentThread();

        while (!signalled) {
            if (Thread.interrupted()) {
                throw new InterruptedException();
            }

            LockSupport.park(this);
        }

        if (Thread.interrupted()) {
            throw new InterruptedException();
        }
    }

    void signal() {
        signalled = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

How it works:

1. The waiter writes the current thread into waiter.
2. The waiter checks signalled.
3. If not yet signaled, the waiter parks.
4. The signaler writes signalled = true.
5. The signaler reads waiter and calls unpark if a thread is registered.
6. The waiter wakes up or skips parking if the signal arrived first, then re-checks the condition.

This example is only for one waiter and one signal. It is not a replacement implementation for `CountDownLatch` or `Condition`.

### 4.1. Why must state be published before unpark?

The ordering in signal is:

```java
signalled = true;
LockSupport.unpark(waiter);
```

State is written before sending the signal. In addition, the volatile write/read on signalled establishes visibility for the waiter when checking the condition. The memory consistency effect of unpark/park also provides a corresponding happens-before edge when park returns successfully after unpark.

You should not reverse the order to unpark first and update state afterward. The waiter could wake up, read the condition as still false, and go back to park; if there is no new unpark afterward, it may wait even though state has changed.

### 4.2. A leftover permit can cause a subsequent park to return early

There is a valid race in the example: the signaler may write signalled = true and unpark after the waiter registers its thread but before the waiter checks the condition. The waiter sees the condition is true and exits without calling park; the permit remains on that thread.

This permit can cause a subsequent park call on the same thread to return immediately. Because park can inherently return spuriously, every protocol using LockSupport must re-check the condition after every park. Do not treat a single park return as proof of a distinct signal.

In real synchronizers, queue state, node ownership, and signal consumption rules must be designed carefully. Do not combine multiple independent park/unpark protocols on the same thread if they do not coordinate state.

## 5. Spurious return: park can return without a corresponding unpark

`park()` is not an absolute conditional wait call. It can return because:

- The thread already had a permit from a prior unpark.
- Another thread called unpark for this thread.
- The thread was interrupted.
- Park woke up spuriously (spurious return).

Therefore, the proper pattern is:

```java
while (!ready) {
    LockSupport.park(this);
}
```

Wrong pattern:

```java
LockSupport.park(this);
processReadyData(); // Sai nếu chưa kiểm tra điều kiện.
```

If park returns spuriously, the wrong code still proceeds even though data is not ready.

### 5.1. Unpark is not a payload-carrying message

Unpark simply makes the target thread's permit available. It does not carry an event code, work count, or wakeup reason.

If multiple kinds of conditions can wake the same thread, the thread must read separate state to know which work needs to be performed.

### 5.2. Do not infer unpark count from park returns

A park call can return due to a permit, interrupt, or spurious return. An unpark can also be sent before park with the permit consumed in a later park. There is no one-to-one correspondence to count events by the number of times park returns.

## 6. Interruption and interrupt status

`park()` returns when a thread is interrupted, yet **does not throw `InterruptedException` and does not clear interrupt status**.

Example:

```java
LockSupport.park(this);

if (Thread.currentThread().isInterrupted()) {
    // Chọn chính sách cancellation.
}
```

Use `Thread.currentThread().isInterrupted()` to check without clearing the state. `Thread.interrupted()` is a static method that checks and clears the current thread's interrupt status; use it only when actively consuming the interrupt signal, usually to throw `InterruptedException` or transition cancellation state.

If a loop does not handle interrupts:

```java
while (!ready) {
    LockSupport.park(this);
}
```

and the thread is interrupted while ready is still false, park can return immediately on subsequent iterations because interrupt status remains set. The thread can spin and burn CPU. Clearly decide on one of the following policies:

- Throw/propagate `InterruptedException`.
- Terminate the task and preserve interrupt status.
- Transition to an explicitly managed cancellation state.

### 6.1. Interrupt-handling wait example

```java
void awaitReady() throws InterruptedException {
    while (!ready) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }
        LockSupport.park(this);
    }

    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

This method consumes the interrupt status upon detection and turns it into `InterruptedException`. If an external API cannot propagate the exception, restore the status before returning or terminating the task per the application contract.

## 7. parkNanos and parkUntil

LockSupport provides time-bounded forms of park:

| Method | Meaning |
| --- | --- |
| `park()` | Wait without an explicit timeout |
| `park(blocker)` | Like park, with a blocker for diagnostics |
| `parkNanos(nanos)` | Wait for at most the specified number of nanoseconds |
| `parkNanos(blocker, nanos)` | parkNanos with a blocker |
| `parkUntil(deadline)` | Wait until an absolute timestamp in milliseconds |
| `parkUntil(blocker, deadline)` | parkUntil with a blocker |

Timed methods can still return early due to unpark, interrupt, or spurious return. Callers must check the condition and remaining time.

### 7.1. Computing deadlines with nanoTime

For relative timeouts, use `System.nanoTime()` to measure elapsed time:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

while (!ready) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        break;
    }

    LockSupport.parkNanos(this, remaining);

    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

Do not call parkNanos with a fresh fixed timeout on every loop iteration. If park returns spuriously multiple times, resetting the timeout can make the total wait time longer than the intended deadline.

`parkUntil` uses an absolute wall-clock timestamp. For elapsed-time timeouts in applications, a deadline based on `nanoTime()` is usually more appropriate.

## 8. Blocker aids diagnostics without changing semantics

The `park(Object blocker)` overload allows attaching an object describing why the thread is parked. It can be queried via `LockSupport.getBlocker(thread)`:

```java
Object blocker = new Object();

LockSupport.park(blocker);

// Từ thread giám sát:
Object currentBlocker = LockSupport.getBlocker(workerThread);
```

Blocker helps thread dumps and monitoring tools provide additional context about the wait reason. It does not:

- Grant permits.
- Act as a lock or monitor.
- Get automatically acquired/released.
- Create a critical section.
- Protect mutable data.

Choose a blocker with a clear class name or state, without containing sensitive data. Do not use a blocker as a synchronization condition; the condition must reside in state published via volatile, atomic, or another synchronization protocol.

## 9. park does not release held monitors or locks

This point is critical when comparing LockSupport with `Object.wait()` or `Condition.await()`:

- `Object.wait()` releases the corresponding monitor while waiting and reacquires it before continuing.
- `Condition.await()` releases the lock associated with the Condition and reacquires it before returning.
- `LockSupport.park()` does not automatically release any monitor or explicit lock that the thread holds.

Dangerous example:

```java
synchronized (stateLock) {
    while (!ready) {
        LockSupport.park(this);
    }
}
```

If the thread that needs to set ready = true must also acquire stateLock, it cannot enter the synchronized block because the waiter is still holding the monitor while parked. The system can deadlock.

If you need to wait on a condition associated with a lock, use `Condition.await()` or `Object.wait()` following the proper monitor protocol. Only park directly when the protocol already manages resource release and ownership clearly.

## 10. LockSupport and Semaphore are different

| Property | LockSupport | Semaphore |
| --- | --- | --- |
| Permit state | One binary permit per thread | Semaphore's permit counter |
| Accumulating multiple grants | No; multiple unparks coalesce | Yes; release increments permit count |
| Signal target | One specific thread | Any thread waiting to acquire |
| Waiting | park/parkNanos/parkUntil | acquire/tryAcquire |
| Returning permit | unpark(thread) grants to target thread | release() increments semaphore permit |
| Ownership | Permit belongs to target thread, not lock ownership | Permit is not tied to acquiring thread |
| Goal | Low-level park/unpark primitive | Bound concurrent access/resource count |

If you need to count 5 events, use a counting semaphore or queue. If you need to wake a thread waiting on a state machine and state is managed separately, LockSupport can be a suitable primitive.

## 11. LockSupport, Condition, and AQS

`Condition` represents a condition tied to a `Lock`; it manages the wait/wakeup relationship per the lock's contract. LockSupport only provides the park/unpark primitive and does not manage waiter queues or business predicates itself.

`AbstractQueuedSynchronizer (AQS)` is the foundational framework in the JDK for building synchronizers based on state and thread queues. Conceptually, a synchronizer:

1. Checks whether state allows acquisition.
2. If not, places the waiter into a queue structure.
3. Rechecks the condition to avoid races during wait registration.
4. Parks the thread when it cannot proceed yet.
5. When state changes, unparks an appropriate waiter.
6. The woken thread must try to acquire and re-check the condition.

AQS coordinates synchronization state and queues; LockSupport does not replace those parts. Normal applications should use public JDK synchronizers rather than building custom AQS or calling internal APIs.

### 11.1. Do not rely on internal implementation details

Classes such as `ReentrantLock`, `Semaphore`, and `CountDownLatch` may use AQS in JDK implementations. This is an implementation detail, not a reason for applications to access internal fields, reflect into AQS, or use non-public APIs.

If you need a custom synchronizer, use `AbstractQueuedSynchronizer` through supported APIs and verify the acquire/release contract. Otherwise, choose an existing high-level abstraction.

## 12. Memory consistency of unpark/park

LockSupport has a memory consistency effect: actions prior to calling `unpark(thread)` happen-before actions after a corresponding `park()` call returns successfully on the target thread.

This supports publishing data between signaler and waiter. However, code should still use volatile/atomic state to describe the condition being waited on, because park can return spuriously or due to interrupts.

Example:

```java
final class Signal {
    private volatile boolean ready;
    private volatile Thread waiter;

    void await() {
        waiter = Thread.currentThread();

        while (!ready) {
            LockSupport.park(this);
        }
    }

    void signal() {
        ready = true;
        Thread t = waiter;
        if (t != null) {
            LockSupport.unpark(t);
        }
    }
}
```

Volatile state lets the waiter checking the condition see updates. Unpark/park provides the wakeup mechanism and corresponding memory ordering. The two parts play complementary roles: state says **what happened**, and the permit gives **the waiting thread a chance to check again**.

### 12.1. A single unpark does not replace later payload publication

If the signaler calls unpark first and only then modifies the payload object, the waiter may wake up and read stale state. Complete all writes that need to be published before unpark and use volatile/atomic state or an explicit synchronization mechanism.

Any updates occurring after unpark require another synchronization relationship if the waiter must observe them.

## 13. Multiple waiters require a queue protocol

A LockSupport permit belongs to an individual thread. If there are multiple waiters, the signaler must know which thread to unpark. Calling unpark on one thread does not wake all other threads.

Do not use a single `volatile Thread waiter` field for multiple waiters because a later-registering thread can overwrite an earlier thread's reference. With multiple waiters, you need a registration queue that manages state and removes completed/cancelled waiters.

If the problem is simply waking multiple threads when a latch opens, use `CountDownLatch`. If waiting for items is needed, use `BlockingQueue`. If waiting on a predicate under a lock is needed, use `Condition`. Those abstractions already manage multiple waiters and more complex lifecycles.

### 13.1. Unparking a thread does not guarantee it runs immediately

Unpark makes the permit available and can cause a parked thread to return. The scheduler still decides when the thread is given CPU. Do not infer actual latency or fairness from calling unpark.

## 14. Thread lifecycle and startup order

There is no useful guarantee if a signaler calls unpark on a thread that has not started. The design needs to publish the target thread after it has started or use another synchronization mechanism to confirm the waiter is ready.

Example of a started thread registering its own reference:

```java
AtomicReference<Thread> waiter = new AtomicReference<>();

Thread worker = new Thread(() -> {
    waiter.set(Thread.currentThread());
    LockSupport.park();
});

worker.start();

// Coordinator chờ waiter được công bố bằng cơ chế phù hợp.
Thread target;
while ((target = waiter.get()) == null) {
    Thread.onSpinWait();
}

LockSupport.unpark(target);
```

The example above illustrates publishing a thread reference with AtomicReference. The spin loop is only to keep the demo concise; in real applications, use an appropriate latch or handshake instead of busy spinning.

If the signaler runs before the worker writes waiter, you should not call unpark on a missing reference. The handshake mechanism needs to clearly distinguish a worker that has not started, has started but not yet registered, is parked, and has finished.

## 15. Common mistakes

| Mistake/misconception | Consequence | Correct understanding |
| --- | --- | --- |
| Multiple unparks accumulate into multiple permits | Using LockSupport as an event counter loses event counts | Permit is only one bit per thread |
| unpark before park is lost | Can create false lost-wakeup assumptions | Permit is retained for the next park if target thread has started |
| park returning means the condition is true | Spurious returns or interrupts make code run early | Always check the predicate in a loop |
| park throws InterruptedException | Incorrect interrupt handling code | park returns and preserves interrupt status |
| Park automatically releases synchronized monitors | Another thread cannot acquire the monitor to change the condition | park does not release monitors or Locks |
| Blocker is a lock | Misusing blocker for synchronization | Blocker is only for diagnostics |
| unpark carries a payload | No event data for consumer to read | Publish state separately via volatile/atomic |
| One unpark wakes all waiters | Other threads may remain parked | Manage a queue or use a multi-waiter abstraction |
| Calling unpark before thread start is always safe | Lacks required guarantees | Handshake after start and publish thread reference |
| Not handling interrupts in a park loop | Thread can spin CPU because park returns immediately | Define a cancellation policy |
| Using fixed parkNanos timeout in a loop | Spurious returns can extend total wait time | Compute remaining from a nanoTime deadline |
| Using LockSupport everywhere instead of Condition/BlockingQueue | Must build queues, predicates, cancellation, and lifecycle yourself | Prefer high-level synchronizers |

## 16. Self-assessment exercises

### Exercise 1. unpark before park

Thread A has not parked yet. Thread B calls `unpark(A)`. Then A calls `park()`. Must A necessarily block?

**Answer:** No. If A has started and the permit has not been consumed, the next park uses the permit and can return immediately.

### Exercise 2. Multiple unparks

B calls unpark(A) three times before A calls park. Are A's next three park calls guaranteed to return immediately?

**Answer:** No. Unparks do not accumulate; the permit has only one bit. A single park consumes that permit.

### Exercise 3. Spurious return

A calls park and returns even without an explicit unpark. Can the business condition be assumed true?

**Answer:** No. Park can return spuriously or due to an interrupt. A must re-check the predicate in a loop.

### Exercise 4. Interrupt status

A thread is interrupted while parked. Does park clear the interrupt status?

**Answer:** No. park returns and preserves the interrupt state. Use isInterrupted to check without clearing or Thread.interrupted when actively consuming the flag.

### Exercise 5. Permit tied to blocker?

A thread parks with blocker A, and then a signaler unparks that thread. Is the permit stored separately for blocker A?

**Answer:** No. The permit belongs to the thread; the blocker is only diagnostic information.

### Exercise 6. Parking while holding a monitor

A thread holds monitor stateLock and then parks. Another thread needs the same monitor to set ready=true and unpark. What can happen?

**Answer:** The parked thread still holds the monitor, so the other thread cannot enter to change the condition; the system can deadlock. park does not automatically release monitors.

### Exercise 7. Multiple waiters

Five threads are waiting on the same condition. The signaler calls unpark for one thread. Do all five wake up?

**Answer:** No. unpark targets one thread. Use a queue and appropriate unparks or an abstraction like CountDownLatch if multiple waiters must be woken.

### Exercise 8. Timeout

A thread calls parkNanos(100 ms) but park returns after 10 ms due to a spurious return. Should it consider the timeout expired?

**Answer:** No. Compute remaining from a nanoTime deadline and continue the loop if the condition is not yet true and time remains.

## 17. Checklist when using LockSupport

1. Which thread is granted the permit and has that thread started?
2. Is business state stored separately using volatile/atomic or another synchronization mechanism?
3. Does the signaler update state before unpark?
4. Does the waiter check the predicate before and after each park?
5. Does the code handle spurious returns?
6. Does interruption have a clear termination/propagation policy?
7. Does timed park use a deadline and remaining time?
8. Is the thread unnecessarily holding a monitor or explicit lock while parked?
9. Could a leftover permit from a race affect the next park call?
10. Are there multiple waiters? If so, where are the queue and waiter lifecycle managed?
11. Is LockSupport being misused as an event counter or rate limiter?
12. Could a simpler Lock, Condition, Semaphore, CountDownLatch, or BlockingQueue be used?
13. Does the blocker aid diagnostics without containing sensitive data?
14. Are unpark-before-park, repeated unpark, interrupts, timeouts, and spurious returns tested?

## 18. References

- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): per-thread permit, park/unpark, blocker, and memory consistency.
- [Java SE 25 API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework for building synchronizers and wait queues.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): waiting on predicates bound to a Lock.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): cumulative counting permits.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): waiting for an event to finish and waking multiple waiters.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): safely publishing thread/state references.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status and thread state.

**Key takeaway:** LockSupport stores at most one permit per thread. Therefore, unpark can arrive before park without losing the signal, yet multiple unparks do not accumulate into a counter. park can return spuriously or due to interrupts; always check the predicate in a loop. Publish state before unpark, do not park while holding a lock that another thread needs to change the condition, and prefer high-level synchronizers if the application does not need to manage waiter protocols itself.
