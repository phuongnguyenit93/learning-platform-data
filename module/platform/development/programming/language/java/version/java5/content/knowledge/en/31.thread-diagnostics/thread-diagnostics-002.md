# Distinguishing BLOCKED, WAITING, and TIMED_WAITING

## 1. Why distinguish the three states?

When a Java application has threads not making progress, merely seeing that a thread is "waiting" is not enough to determine the cause. The thread might be waiting to acquire the monitor of a `synchronized` block, waiting for a signal from another thread, or waiting for a finite duration. These three situations have different handling approaches.

Java represents thread states using `Thread.State`. The three states to distinguish:

- **BLOCKED:** the thread is waiting to acquire an intrinsic monitor to enter a `synchronized` block or method.
- **WAITING:** the thread is waiting for another thread to perform a specific action, with no time limit on the wait operation.
- **TIMED_WAITING:** the thread is waiting for an action or point in time for a bounded duration.

These are runtime states still applicable in modern Java. They are useful when reading thread dumps, analyzing contention, checking for deadlocks, and finding the cause of high latency.

## 2. Six states in Thread.State

`Thread.State` defines six states:

| State | Meaning |
|---|---|
| `NEW` | The thread has been created but `start()` has not been called |
| `RUNNABLE` | The thread is executing in the JVM or ready to be granted CPU by the operating system |
| `BLOCKED` | Waiting to acquire an intrinsic monitor |
| `WAITING` | Waiting indefinitely for an action from another thread |
| `TIMED_WAITING` | Waiting with a time limit |
| `TERMINATED` | `run()` has finished |

Java does not have a separate enum state named `RUNNING`. Both a thread currently running on the CPU and a thread ready to run may be observed as `RUNNABLE`.

These states describe the observed state of a thread, not a complete scheduling model of the operating system. For example, `RUNNABLE` does not guarantee that the thread is actually being executed by the CPU at the exact time `getState()` is called.

## 3. BLOCKED: waiting to acquire an intrinsic monitor

A thread is in the `BLOCKED` state when waiting to acquire a monitor to enter a `synchronized` block or method that another thread is holding.

Example:

```java
final Object monitor = new Object();

synchronized (monitor) {
    updateSharedState();
}
```

If thread A is holding the monitor and thread B reaches the `synchronized (monitor)` block, B must wait for A to release the monitor. While waiting to acquire the monitor, B has state `BLOCKED`.

A BLOCKED thread can often be identified in a thread dump with information similar to:

```text
"request-worker-2" BLOCKED
    - waiting to lock <0x...>
    - locked by "request-worker-1"
```

The actual format may vary by JVM and JDK version. Check the lock owner and stack trace as well to determine where the thread holding the monitor is.

**BLOCKED does not mean deadlock.** A thread may simply be waiting for a short critical section and continue normally once the owner releases the monitor.

## 4. WAITING: waiting without a timeout

A thread is in the `WAITING` state when waiting for another thread to perform a specific action and the wait operation does not set a time limit.

Common APIs that can put a thread into WAITING:

| API | What is the thread waiting for? |
|---|---|
| `Object.wait()` | Waiting for another thread to call notify/notifyAll on the same monitor or be interrupted |
| `Thread.join()` | Waiting for the target thread to finish |
| `LockSupport.park()` | Waiting to be unparked, interrupted, or a permitted park-return condition |
| `Condition.await()` | Waiting for a signal, interrupt, or permitted wakeup |

Example:

```java
CountDownLatch ready = new CountDownLatch(1);

Thread worker = new Thread(() -> {
    try {
        ready.await();
        process();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

worker.start();
```

The worker waits until another thread calls `ready.countDown()`, or the worker is interrupted. While the latch has not been opened, the worker is typically observed in WAITING.

WAITING can be a completely normal state for a worker waiting for work, a consumer waiting for data, or a coordinator thread waiting for a subtask to finish.

## 5. TIMED_WAITING: waiting with a time limit

A thread is in the `TIMED_WAITING` state when the wait operation has a finite duration or deadline.

Commonly encountered APIs:

| API | Example | Wait termination condition |
|---|---|---|
| `Thread.sleep` | `Thread.sleep(1000)` | Time expires or interrupted |
| `Object.wait(timeout)` | `monitor.wait(1000)` | Timeout expires, notify/notifyAll, or interrupted |
| `Thread.join(timeout)` | `worker.join(1000)` | Target thread finishes or timeout expires |
| `LockSupport.parkNanos` | `parkNanos(1_000_000)` | Time expires, unpark, interrupt, or permitted wakeup |
| `LockSupport.parkUntil` | `parkUntil(deadline)` | Deadline reached or permitted wakeup |
| `Condition.await(timeout)` | `condition.await(1, SECONDS)` | Signal, timeout, interrupt, or permitted wakeup |

Example:

```java
Thread worker = new Thread(() -> {
    try {
        Thread.sleep(5000);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

worker.start();
```

While sleeping, the worker is typically in TIMED_WAITING. After five seconds expire, it can transition to RUNNABLE; that does not mean it immediately gets run by the CPU.

A timeout only limits the wait operation. It does not automatically cancel business work or guarantee that another thread has completed.

## 6. How do BLOCKED, WAITING, and TIMED_WAITING differ?

| Question | BLOCKED | WAITING | TIMED_WAITING |
|---|---|---|---|
| What is the thread waiting for? | Permission to enter an intrinsic monitor | An action from another thread | An action or point in time within a limit |
| Is there a timeout on the wait operation? | No | No | Yes |
| Examples | Entering a held `synchronized` | `wait()`, `join()`, `park()` | `sleep()`, `wait(timeout)`, `join(timeout)` |
| Does another thread need to act? | Usually needs the owner to release the monitor | Usually needs signal/unpark/termination/interrupt | Can wake up on its own upon timeout |
| Investigation direction | Monitor owner and critical section | Who must signal/unpark or finish? | Timeout, deadline, and wait operation |

Do not draw conclusions based solely on the state name. Read the stack trace to know which API the thread is stopped at, which lock, and which thread can make it progress.

## 7. Object.wait() releases the monitor, Thread.sleep() does not

This is an important distinction when diagnosing BLOCKED and WAITING.

`Object.wait()`:

- Can only be called when the thread owns the object's monitor.
- Releases that monitor when entering the waiting state.
- Waits for notify/notifyAll, interrupt, or timeout if provided.
- Before `wait()` returns or throws `InterruptedException`, the thread must reacquire the monitor.

`Thread.sleep()`:

- Does not require owning a monitor.
- Does not release any monitor the thread is holding.
- Waits for the duration to expire or to be interrupted.

Example:

```java
synchronized (monitor) {
    Thread.sleep(5000); // Vẫn giữ monitor trong lúc ngủ.
}
```

If thread A sleeps inside a synchronized block, thread B trying to enter the same monitor will be BLOCKED while A sleeps. This is a common cause of an operation that "just sleeps a little" stalling other requests.

Conversely:

```java
synchronized (monitor) {
    monitor.wait(); // Nhả monitor khi chờ.
}
```

Thread A transitions to waiting and releases the monitor, allowing another thread to enter the synchronized region to update state and notify.

## 8. wait() transitions from WAITING to BLOCKED when reacquiring the monitor

After a thread calling `wait()` is notified or times out, it does not immediately resume running inside the synchronized block. It must compete to reacquire the monitor.

A possible sequence of states:

```text
Thread A                         Thread B
--------                         --------
synchronized(monitor)
monitor.wait()
  | nhả monitor
  | -> WAITING
                                 synchronized(monitor)
                                 cập nhật state
                                 monitor.notify()
                                 tiếp tục giữ monitor
  | được notify
  | chờ lấy lại monitor
  | -> BLOCKED
                                 monitor exit
  | lấy lại monitor
  | wait() trở về
  | -> RUNNABLE
```

Therefore, a thread that has already been notified can still appear in BLOCKED if the notifying thread or another thread is holding the monitor. Thread dumps can show this transitional state.

Always check the predicate in a `while` loop after `wait()` returns; notify only wakes the waiter, it does not guarantee the business condition remains true.

## 9. WAITING caused by LockSupport.park() and Condition.await()

Many modern synchronization constructs in `java.util.concurrent` use `LockSupport.park()` to pause a thread when it must wait.

Examples:

- `ReentrantLock.lock()` when the lock is held by another thread usually puts the waiter into a park mechanism.
- `Condition.await()` waits for a signal on the Condition.
- `CountDownLatch.await()` waits for count to reach 0.
- `Semaphore.acquire()` waits for a permit.
- Some Future or synchronizer wait operations may also park.

These threads usually appear in WAITING if waiting without a timeout or TIMED_WAITING if using a timed variant. They do not necessarily appear in BLOCKED, because BLOCKED in `Thread.State` describes waiting for an intrinsic monitor.

In particular, **waiting on ReentrantLock does not mean BLOCKED**. In common implementations based on AQS and LockSupport, threads waiting for the lock are usually parked. Inspect the stack trace and lock information instead of inferring from "waiting for a lock" in a generic sense.

## 10. Example observing a BLOCKED thread

The example below holds an intrinsic monitor for a short time. The contender thread tries to enter the same monitor and thus can be observed in BLOCKED.

```java
import java.util.concurrent.CountDownLatch;

public final class BlockedStateDemo {
    public static void main(String[] args) throws Exception {
        final Object monitor = new Object();
        final CountDownLatch ownerHasLock = new CountDownLatch(1);

        Thread owner = new Thread(() -> {
            synchronized (monitor) {
                ownerHasLock.countDown();
                try {
                    Thread.sleep(3000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "monitor-owner");

        Thread contender = new Thread(() -> {
            synchronized (monitor) {
                System.out.println("contender entered");
            }
        }, "monitor-contender");

        owner.start();
        ownerHasLock.await();
        contender.start();

        long deadline = System.nanoTime()
                + java.util.concurrent.TimeUnit.SECONDS.toNanos(2);

        while (contender.getState() != Thread.State.BLOCKED
                && System.nanoTime() - deadline < 0) {
            Thread.sleep(1);
        }

        System.out.println("contender = " + contender.getState());

        owner.join();
        contender.join();
    }
}
```

Provided that the contender has been run by the scheduler up to the synchronized entry instruction before the owner releases the monitor, the observed state will be BLOCKED. The wait loop with a deadline avoids making the example depend on a single fixed sleep; even so, observing thread state is still a snapshot and can change immediately after printing.

## 11. Example observing WAITING and TIMED_WAITING

A latch can be used to create a waiter and sleep to create a timed waiter:

```java
import java.util.concurrent.CountDownLatch;

public final class WaitingStateDemo {
    public static void main(String[] args) throws Exception {
        final CountDownLatch neverOpened = new CountDownLatch(1);

        Thread waiting = new Thread(() -> {
            try {
                neverOpened.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "indefinite-waiter");

        Thread timed = new Thread(() -> {
            try {
                Thread.sleep(5000);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "timed-waiter");

        waiting.start();
        timed.start();

        Thread.sleep(100);
        System.out.println("waiting = " + waiting.getState());
        System.out.println("timed = " + timed.getState());

        waiting.interrupt();
        timed.interrupt();

        waiting.join();
        timed.join();
    }
}
```

While the threads are actually waiting, the result is usually WAITING for the latch and TIMED_WAITING for sleep. The 100 ms sleep only makes the example easier to observe; it is not a synchronization mechanism guaranteeing the threads have entered the exact state.

In automated tests, wait for state with a deadline or use a latch confirming progress, rather than assuming a fixed sleep duration always produces a specific state.

## 12. Thread.getState(): for observation only

You can read the current state using:

```java
Thread.State state = worker.getState();

switch (state) {
    case BLOCKED:
        System.out.println("Waiting for a monitor");
        break;
    case WAITING:
        System.out.println("Waiting indefinitely");
        break;
    case TIMED_WAITING:
        System.out.println("Waiting with a timeout");
        break;
    default:
        System.out.println("State = " + state);
}
```

`getState()` is designed for monitoring and debugging, not for controlling synchronization. The returned value is just a snapshot at the moment of the call; the thread can change state immediately afterward.

Do not write logic like:

```java
if (worker.getState() == Thread.State.WAITING) {
    // Giả định worker chắc chắn đang chờ và gọi notify.
}
```

The state can change before the next action occurs. Use a real synchronization protocol such as Lock, Condition, Semaphore, CountDownLatch, or Future to coordinate threads.

## 13. Distinguishing state from cause

A state does not fully explain why a thread is not progressing:

| State | Possible causes | What to check next? |
|---|---|---|
| BLOCKED | Monitor held for a long time, large critical section, lock order causing deadlock | Lock owner, owner's stack trace, monitor hold duration |
| WAITING | Waiting on latch, condition, queue, another thread, or park | Waiting API, predicate, which thread must signal/unpark/countDown |
| TIMED_WAITING | Sleep, timed wait, timeout, backoff, timed lock acquisition | Configured timeout, deadline, whether thread wakes up repeatedly |
| RUNNABLE | Computing, busy in a loop, or ready and waiting for CPU | CPU usage, stack trace, profiling |
| TERMINATED | Work finished or thread errored | Exception/logs and Future result if any |

If hundreds of threads are all WAITING on a latch, that may be normal design if the latch will be opened. If the latch is never counted down due to a lifecycle bug, they may wait indefinitely. Trace the progress condition, not just state counts.

## 14. Using thread dumps to identify lock owner and stack

A thread dump shows the state, stack trace, and in many cases the monitor/synchronizer that a thread is waiting on or holding.

In a JDK environment, you can use:

```text
jcmd <pid> Thread.print
```

Or the diagnostic tool:

```text
jstack <pid>
```

When reading a dump:

1. Find threads in BLOCKED.
2. Check the lock line it is waiting on.
3. Find the thread owning that lock.
4. Read the owner's stack trace to locate the code region holding the lock.
5. Check whether the owner is sleeping, doing I/O, invoking a callback, or waiting on another lock.
6. Compare multiple thread dumps spaced at an interval to see if states progress.

A single dump is only a snapshot. Multiple dumps over time help distinguish a normal brief wait from a prolonged bottleneck.

## 15. Using ThreadMXBean to retrieve info and detect deadlocks

JMX provides `ThreadMXBean` to observe threads in the JVM. It can retrieve thread info and detect deadlocks involving monitors or ownable synchronizers:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class ThreadDiagnostics {
    public static void reportDeadlocks() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null) {
            System.out.println("No deadlocked threads detected");
            return;
        }

        ThreadInfo[] infos =
                bean.getThreadInfo(ids, true, true);

        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
                System.out.println(
                        "owner = " + info.getLockOwnerName());
            }
        }
    }
}
```

`findDeadlockedThreads()` finds deadlocks when threads wait on monitors or ownable synchronizers. `findMonitorDeadlockedThreads()` focuses only on monitors. These operations are for diagnostics; they do not automatically fix deadlocks.

The info may include the lock being waited on, owner, stack trace, held monitors, and held synchronizers. Retrieving thread info has overhead; do not call it frequently on a hot path.

## 16. ReentrantLock contention is not necessarily BLOCKED

One source of confusion is assuming every thread "waiting for a lock" is BLOCKED. In Java, `Thread.State.BLOCKED` has a specific meaning: waiting for an intrinsic monitor.

`ReentrantLock` uses an explicit synchronization mechanism. When failing to acquire the lock, the common implementation based on AbstractQueuedSynchronizer can put the thread into a park state via LockSupport. Thread dumps therefore usually show WAITING or TIMED_WAITING with a stack containing `LockSupport.park`/AQS.

Example:

```java
Lock lock = new ReentrantLock();

lock.lock();
try {
    update();
} finally {
    lock.unlock();
}
```

If another thread waits on `lock.lock()`, inspect the stack trace and synchronizer owner. Do not conclude there is no lock contention just because you do not see BLOCKED.

With `tryLock(timeout, unit)`, the thread may wait up to the specified duration and thus is usually observed in TIMED_WAITING while parked. The actual state still depends on the implementation and the time the snapshot is taken.

## 17. Condition.await() differs from Object.wait() in lock type

Both `Object.wait()` and `Condition.await()` perform waiting and release the corresponding synchronization mechanism, but they are tied to two different lock types:

- `Object.wait()` requires the thread to hold the object's intrinsic monitor; while waiting, it releases the monitor.
- `Condition.await()` requires the thread to hold the Lock associated with the Condition; while waiting, it releases that Lock according to the Condition contract.
- When woken up, the thread must reacquire the monitor or Lock before the wait operation returns.
- `Condition.await()` does not share the monitor wait set with `Object.wait()`.

Threads waiting indefinitely are typically observed in WAITING; timed overloads are typically in TIMED_WAITING. Use a `while` predicate loop for both because spurious wakeups can occur and state can change before the thread reacquires the lock.

## 18. TIMED_WAITING does not mean the thread will definitely complete its work on its own

A thread sleeping for 5 seconds will finish its wait after that duration, but it only becomes runnable; the scheduler might not grant CPU immediately. A thread calling `wait(5000)` may be notified early, then must reacquire the monitor. A thread calling `tryLock(5, SECONDS)` may acquire the lock before the timeout or time out without acquiring it.

Distinguish between:

- The timeout of the wait operation.
- The moment the thread is woken up.
- The moment the thread reacquires the lock, if any.
- The moment the thread is actually run by the CPU.
- The business outcome after resuming.

Do not use TIMED_WAITING as proof that a request will definitely complete within the configured timeout. A timeout at one layer does not automatically bound I/O or work at another layer.

## 19. Common diagnostic signs

| Sign in dump | Interpretation to check |
|---|---|
| Many BLOCKED threads waiting on the same monitor | A critical section or monitor owner is creating contention |
| A chain of BLOCKED threads forming an owner cycle | Possible monitor deadlock; inspect the wait graph |
| Many WAITING threads on the same CountDownLatch | Check who will countDown and whether any error branch misses the signal |
| Many WAITING threads on a Condition | Check predicate, signal path, and shutdown |
| Many WAITING threads at LockSupport.park/AQS | Possible lock/permit/future contention; identify the synchronizer owner |
| Many TIMED_WAITING threads at sleep | Possible polling/backoff or a thread sleeping inside a critical section |
| Many TIMED_WAITING threads at timed park | Check timeout, retry loop, and lock wait duration |
| Long RUNNABLE, high CPU | Possible busy loop or CPU-bound processing |
| Long RUNNABLE, low CPU | May be waiting on an external resource or kernel; inspect stack and profiling |

A state repeated across multiple thread dumps is more noteworthy than a single instantaneous observation. Correlate state, stack trace, lock owner, CPU, latency, and logs over the same time window.

## 20. JFR and observing contention over time

Java Flight Recorder (JFR) provides time-series event data to analyze monitor contention, monitor wait, and thread park. Useful events include:

- `jdk.JavaMonitorEnter`: time spent waiting to enter an intrinsic monitor.
- `jdk.JavaMonitorWait`: wait operations on a monitor.
- `jdk.ThreadPark`: threads parked by synchronizers or park mechanisms.

JFR helps identify which locks cause large wait times, which threads are involved, and recurring events in a workload. It complements thread dumps: dumps provide a point-in-time snapshot, while recordings show evolution over an interval.

Use a profile suited to the environment and recording overhead. Do not arbitrarily enable heavy recording configurations in production; choose events and thresholds based on diagnostic goals.

## 21. Investigation workflow for BLOCKED, WAITING, and TIMED_WAITING

When a group of threads is detected to be slow:

1. Take a thread dump and record the capture timestamp.
2. Group threads by BLOCKED, WAITING, TIMED_WAITING, and RUNNABLE.
3. For BLOCKED, find the monitor owner and the owner's stack trace.
4. For WAITING, identify the wait API and the thread/action that can wake the waiter.
5. For TIMED_WAITING, identify timeout/deadline, retry/backoff, and whether the thread is holding a monitor.
6. Take additional dumps after an interval to see if states change.
7. If needed, enable JFR to measure monitor enter, monitor wait, and thread park durations.
8. Check for deadlocks using ThreadMXBean or by analyzing the lock graph in the dump.
9. Fix the root cause: shorten critical sections, add signal/countDown, fix lifecycle, or limit contention.
10. Re-verify latency, CPU, and waiting thread counts after the change.

Do not solve every WAITING issue by increasing the thread pool. If waiters are waiting on a latch that is never opened, adding workers only creates more waiting threads.

## 22. Common mistakes when reading thread states

| Misconception | Reality | Correct interpretation |
|---|---|---|
| BLOCKED means deadlock | May just be normal monitor waiting | Check owner and wait cycle |
| All lock contention is BLOCKED | ReentrantLock/AQS usually parks threads | Inspect stack and synchronizer |
| WAITING means the thread is hung | May be waiting for a valid signal | Identify the wakeup condition |
| TIMED_WAITING means about to complete | Timeout only ends the wait operation | Track the next step and deadline |
| sleep releases the monitor | sleep does not release the monitor | Avoid sleep inside synchronized |
| wait holds the monitor | wait releases the monitor then reacquires before returning | Check predicate under the monitor |
| notify makes the waiter run immediately | The signaler may still hold the monitor | The waiter must reacquire the monitor |
| getState is synchronization | It is only an observation snapshot | Use latch/lock/future for coordination |
| RUNNABLE means using CPU | May just be ready to be granted CPU | Cross-check CPU usage and profiling |
| One thread dump is enough to conclude | A dump is just a single snapshot | Compare multiple dumps or JFR |

## 23. Hands-on exercises

**Context:** A service has request-processing threads, a group of workers waiting for a configuration signal, and several threads using locks to update a cache. Read thread dumps to find why requests are slow.

### Exercise A — Create BLOCKED

1. Create two threads sharing a single monitor.
2. Have Thread A hold the monitor for a duration.
3. Have Thread B try to enter the synchronized block.
4. Observe `Thread.getState()` and the thread dump.
5. Identify the monitor owner and how long Thread B must wait.

### Exercise B — Create WAITING

1. Create a CountDownLatch with count 1.
2. Have a worker call `await()`.
3. Observe WAITING.
4. Call `countDown()` and watch the worker continue.
5. Try interrupting the worker before the latch opens.

### Exercise C — Create TIMED_WAITING

1. Create a thread calling `Thread.sleep(3000)`.
2. Observe TIMED_WAITING.
3. Create another thread calling `Object.wait(3000)` while holding a monitor.
4. Compare how the monitor is released.
5. Use join's timeout to observe the coordinator thread waiting with a bound.

### Exercise D — Compare synchronized and ReentrantLock

1. Create a monitor contention case and a ReentrantLock contention case.
2. Take a thread dump while the second thread is waiting.
3. Compare BLOCKED with WAITING/park in common implementations.
4. Inspect the lock owner and stack trace.
5. Explain why the state enum does not describe all lock types with the same state.

### Exercise E — Use ThreadMXBean

1. Create two threads with opposite lock ordering in a test environment with a protective timeout.
2. Call `findDeadlockedThreads()`.
3. Retrieve `ThreadInfo` and print lock owner/stack trace.
4. Fix the lock acquisition order or use a consistent protocol.
5. Verify the deadlock no longer occurs.

**Completion criteria:** accurately distinguish the three states, explain wait/sleep and monitor reacquisition, read lock owner/stack traces, avoid treating state snapshots as synchronization mechanisms, and know how to use ThreadMXBean/JFR for investigation.

## 24. Key takeaways

- BLOCKED is waiting to acquire an intrinsic monitor to enter synchronized; it is not a generic name for all types of lock contention.
- WAITING is waiting indefinitely for an action, typically due to wait, join, park, Condition, or a synchronizer.
- TIMED_WAITING is waiting with a timeout/deadline, typically due to sleep, timed wait/join/park/Condition.
- RUNNABLE includes running or ready-to-run threads; Java has no separate RUNNING enum state.
- Object.wait releases the monitor while waiting and must reacquire it before returning; Thread.sleep does not release the monitor.
- After notify, a waiter may transition to BLOCKED while waiting to reacquire the monitor.
- ReentrantLock/AQS contention typically uses park and may appear as WAITING/TIMED_WAITING instead of BLOCKED.
- Thread.getState only provides a snapshot for monitoring/debugging; do not use it to coordinate threads.
- Thread dumps help find stack traces, monitors, and lock owners; multiple dumps over time help reveal progress.
- ThreadMXBean can find deadlocks involving monitors and ownable synchronizers; JFR helps measure monitor enter/wait and thread park.
- A waiting state does not by itself prove a bug; you must find the predicate, owner, signal path, timeout, and progress condition.
- Do not mechanically enlarge a thread pool when the cause is lock contention or a signal that is never sent.

### Standard references

- [Java SE API — Thread.State](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java SE API — Object.wait/notify](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java Flight Recorder — JDK Mission Control](https://docs.oracle.com/en/java/java-components/jdk-mission-control/)
