# Thread.State and Thread Lifecycle States

## 1. Thread.State describes the observable state of a thread

When diagnosing a concurrent application, the first question is usually whether a thread is running, waiting for a lock, waiting for a signal, or has finished. Java provides the `Thread.State` enum and the `Thread.getState()` method to observe the state of a thread at a point in time.

`Thread.State` has six states:

- `NEW`: the thread has been created but `start()` has not been called yet.
- `RUNNABLE`: the thread is executing in the JVM or is ready to be scheduled by the CPU.
- `BLOCKED`: the thread is waiting to acquire a monitor lock to enter or re-enter a `synchronized` block/method.
- `WAITING`: the thread is waiting indefinitely for another thread to perform a specific action.
- `TIMED_WAITING`: the thread is waiting for an action for a bounded amount of time.
- `TERMINATED`: the `run()` method has finished.

This enum was added in Java 5 and remains the standard API in modern Java. The states are a JVM observation model; they are not a one-to-one copy of operating system thread states. In particular, `RUNNABLE` does not mean the thread is definitely occupying the CPU at the exact moment of observation.

The lesson focuses on how to read the six states accurately, distinguish BLOCKED from WAITING, understand common transitions, and use states as diagnostic data. Do not use instantaneous state to control program correctness.

After this lesson, you will be able to:

- Explain the six values of `Thread.State`.
- Describe operations that commonly transition a thread into each state.
- Distinguish intrinsic monitor waiting from ReentrantLock/Condition waiting.
- Understand the roles of `start()`, `run()`, `sleep()`, `wait()`, and `join()`.
- Read `getState()` results without over-interpreting them.
- Distinguish thread state from interrupt status and daemon status.
- Use thread dumps and ThreadMXBean to find stuck threads.
- Identify deadlock, starvation, and prolonged waiting patterns.

## 2. Six states in Thread.State

| State | Meaning | Common situations |
| --- | --- | --- |
| `NEW` | Thread created but not yet started | After `new Thread(...)`, before `start()` |
| `RUNNABLE` | Executing or eligible to be scheduled for execution | Running Java code or ready and waiting for CPU |
| `BLOCKED` | Waiting for a monitor lock | Another thread holds the monitor needed for `synchronized` |
| `WAITING` | Waiting indefinitely for an action from another thread | `Object.wait()` without timeout, `Thread.join()` without timeout, `LockSupport.park()` |
| `TIMED_WAITING` | Waiting with a time limit | `Thread.sleep()`, `Object.wait(timeout)`, `Thread.join(timeout)`, `LockSupport.parkNanos()` |
| `TERMINATED` | Thread has finished | `run()` returned or exited due to an unhandled exception |

The BLOCKED, WAITING, and TIMED_WAITING states all do not execute normal Java work while waiting, but their causes and ways of exiting the wait differ. When reading a thread dump, you must inspect the stack trace, lock owner, object monitor, and interrupt status together to understand the cause.

There is no separate state named RUNNING in `Thread.State`. The JVM groups the running state and ready-to-run state into `RUNNABLE`. Therefore, seeing RUNNABLE is not enough to conclude that a thread is consuming CPU; it must be combined with CPU usage, stack trace, and operating system data.

## 3. Basic lifecycle: NEW to RUNNABLE then TERMINATED

A Thread object starts in NEW. Calling `start()` requests the JVM to create an independent execution thread and eventually invoke `run()` on the new thread. When `run()` finishes, the state transitions to TERMINATED.

~~~java
public final class BasicThreadLifecycle {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(new Runnable() {
            public void run() {
                System.out.println("worker is running");
            }
        }, "worker");

        System.out.println(worker.getState()); // NEW

        worker.start();

        // Tại đây worker có thể RUNNABLE hoặc đã TERMINATED.
        System.out.println(worker.getState());

        worker.join();

        System.out.println(worker.getState()); // TERMINATED
    }
}
~~~

The state line immediately after `start()` is not fixed. The worker might not have been run by the scheduler yet, might be running, or might have already completed before main reads the state. This is an example of a timing-dependent snapshot.

A Thread can only be started once. Calling `start()` a second time throws `IllegalThreadStateException`. Once TERMINATED, a thread cannot be restarted; to run new work, a new Thread must be created or another task submitted to an executor.

## 4. Calling run() directly does not create a new thread

`run()` is the method containing the thread's work. Calling `worker.run()` directly is just a normal method call on the current thread. It does not transition the Thread object to RUNNABLE via the start mechanism and does not create a new execution thread.

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
}, "worker");

worker.run();   // Chạy trên thread đang gọi, thường là main.
worker.start(); // Mới yêu cầu JVM chạy trên thread worker.
~~~

This is a common mistake when testing multithreaded code: calling run() directly makes the program appear to run correctly in sequential order, but fails to test race conditions or thread coordination.

When concurrent execution is needed, call start() on Thread or use ExecutorService to manage tasks.

## 5. RUNNABLE does not mean currently using CPU

In Java's model, RUNNABLE includes threads currently executing in the JVM and threads ready to run but not yet granted CPU. A RUNNABLE thread may not be running yet because:

- The CPU is busy with another thread.
- The scheduler has not picked that thread yet.
- The JVM is performing some native operation.
- The thread is in a long computation block or loop.

Do not conclude a thread is hung just because it stays in RUNNABLE for a long time. Check the stack trace:

- A stack repeating in the same computation loop may indicate a CPU-bound workload or a non-exiting loop.
- A stack changing over time may indicate the thread is still making progress.
- High CPU usage along with a repeating stack may indicate a busy loop.
- Low CPU usage does not by itself prove the thread is WAITING; observe both state and stack.

A thread dump is only a snapshot. Taking multiple dumps spaced at a reasonable interval helps determine whether the stack is progressing or stationary.

## 6. BLOCKED: waiting for the intrinsic monitor of synchronized

BLOCKED means a thread is waiting to acquire a monitor lock to enter or re-enter a `synchronized` block/method. The monitor is currently owned by another thread.

~~~java
private final Object monitor = new Object();

public void update() {
    synchronized (monitor) {
        changeState();
    }
}
~~~

If Thread A is holding the monitor inside synchronized, Thread B when trying to enter synchronized on the same object may be in BLOCKED until A exits the critical section.

Conceptual diagram:

~~~text
Thread A                         Thread B
--------                         --------
enter synchronized(monitor)
holds monitor
                                 tries synchronized(monitor)
                                 BLOCKED
leave synchronized(monitor)
                                 acquires monitor
                                 RUNNABLE
~~~

BLOCKED does not tell how long the thread has been waiting or whether the thread holding the monitor is making progress. Read the stack trace and lock owner information in the thread dump.

A thread BLOCKED on a monitor cannot acquire the monitor by calling interrupt. The interrupt status may be set, but entering an intrinsic monitor is not an interruptible wait operation; the thread still has to wait for the monitor to be released.

## 7. WAITING: waiting for an action without a timeout

WAITING means a thread is waiting for another thread to perform a specific action and there is no timeout on the wait operation.

Common situations:

- Calling `Object.wait()` without passing a timeout.
- Calling `Thread.join()` without passing a timeout to wait for another thread to finish.
- Calling `LockSupport.park()`.

Example waiting for a thread to finish:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performWork();
    }
});

worker.start();
worker.join(); // Thread gọi join chờ worker kết thúc.
~~~

The thread calling join may be in WAITING while the worker has not finished. When the worker finishes, join returns and the calling thread can continue.

Example waiting on a monitor:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }

    consumeResult();
}
~~~

`wait()` can only be called when the thread owns the monitor of the corresponding object. Otherwise, the JVM throws `IllegalMonitorStateException`. When wait begins waiting, the thread releases that monitor; before wait returns or throws InterruptedException, the thread must reacquire the monitor.

`LockSupport.park()` may return due to `unpark()`, an interrupt, or a spurious return. Code using park must re-check the predicate in a loop; park returning by itself does not prove the business condition is true.

## 8. TIMED_WAITING: waiting with a time limit

TIMED_WAITING means a thread is waiting for an action within a bounded duration. Common APIs:

| API | Behavior |
| --- | --- |
| `Thread.sleep(time)` | Pauses the current thread for the specified duration |
| `Object.wait(timeout)` | Waits for notification, interruption, or timeout |
| `Thread.join(timeout)` | Waits for another thread to finish up to the specified duration |
| `LockSupport.parkNanos(timeout)` | Parks for up to the specified number of nanoseconds |
| `LockSupport.parkUntil(deadline)` | Parks until the deadline or until a wakeup signal |

Example:

~~~java
Thread.sleep(500);
~~~

While sleeping, the thread is typically in TIMED_WAITING. When the time expires, the thread returns to a runnable state; that does not guarantee it gets CPU immediately.

The timeout is a bound on the wait operation, not a deadline for the entire task. For example, `join(500)` may return because the worker finished early or because 500 ms elapsed. The caller must check `worker.isAlive()` or an appropriate state to know whether the worker has finished.

## 9. Distinguishing BLOCKED, WAITING, and TIMED_WAITING

These three states are often confused:

| State | What is the thread waiting for? | Common way to resume |
| --- | --- | --- |
| BLOCKED | Acquiring a monitor lock to enter synchronized | The thread holding the monitor releases the lock |
| WAITING | Another thread to perform a required action | notify/notifyAll, joined thread finishes, unpark, or interrupt |
| TIMED_WAITING | Similar action to WAITING but with a time limit | Notification, unpark, interrupt, or timeout |

Key distinctions:

- BLOCKED is waiting for ownership of an intrinsic monitor.
- WAITING/TIMED_WAITING is waiting for an event or permit per the API called.
- A thread waiting on a ReentrantLock may appear as WAITING/TIMED_WAITING because the synchronization mechanism is based on park, not BLOCKED on an intrinsic monitor.
- A thread calling Condition.await() is typically in WAITING; timed overloads are typically in TIMED_WAITING.
- Do not infer the cause solely from the state name; inspect the stack trace to see which API put the thread into that state.

## 10. synchronized wait and Thread.sleep differ

Both APIs can cause a thread not to run for a period of time, but their behavior with monitors differs:

| Property | `Object.wait()` | `Thread.sleep()` |
| --- | --- | --- |
| Requires holding monitor | Yes, must own the object's monitor | No |
| Releases held monitor | Yes, releases the monitor of the object wait is called on | Does not release any monitor |
| Typical observed state | WAITING or TIMED_WAITING | TIMED_WAITING |
| How wait ends | notify/notifyAll, interrupt, or timeout | Time expires or interrupt |
| Used for | Waiting for a predicate/state transition | Pausing execution by time |

Dangerous example:

~~~java
synchronized (monitor) {
    Thread.sleep(1000);
    updateSharedState();
}
~~~

The thread holds the monitor throughout the sleep duration. Other threads trying to enter synchronized on the same monitor may still become BLOCKED.

If you need to wait for a state condition, use wait inside a while loop or use Condition.await. Do not use sleep to "wait for the other thread to finish updating" because a wait duration does not guarantee the condition has become true.

## 11. join and the state of the thread calling join

`join()` is called on the Thread object to wait for it to finish. The WAITING/TIMED_WAITING state belongs to the thread calling join, not the target thread.

Example:

~~~java
worker.start();
worker.join();
~~~

While main is waiting for worker, main may be in WAITING; worker may be RUNNABLE, BLOCKED, or in another state depending on its work.

With `join(timeout)`, main may be in TIMED_WAITING. When the timeout expires, join returns even though worker may still be running. Therefore, after a timed join, check whether worker is still alive:

~~~java
worker.join(1000);

if (worker.isAlive()) {
    System.out.println("worker is still running");
}
~~~

`join()` does not cancel the worker by itself. If cancellation is needed, use interrupt and a cooperative cancellation protocol.

## 12. ReentrantLock and Condition can produce WAITING

Not all lock contention shows up as BLOCKED. BLOCKED in Thread.State is reserved for waiting on an intrinsic monitor. Explicit locks such as `ReentrantLock` typically use a park mechanism in a synchronization queue; waiting threads can be observed in WAITING or TIMED_WAITING.

~~~java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }

    useReadyState();
} finally {
    lock.unlock();
}
~~~

When calling Condition.await(), the thread releases the associated lock and waits. When signaled or interrupted, it must reacquire the lock before await returns or throws an exception according to its contract.

When reading a thread dump, if you see WAITING at `LockSupport.park` or a stack involving AbstractQueuedSynchronizer, inspect the lock owner and the threads holding the lock. Do not conclude WAITING is a harmless thread; it may be waiting on an explicit lock held for too long.

## 13. Thread.getState is a snapshot, not a synchronization mechanism

`getState()` returns the current state as observed by the JVM. The state can change immediately after the method returns.

~~~java
Thread.State state = worker.getState();

if (state == Thread.State.BLOCKED) {
    System.out.println("worker is waiting for a monitor");
}
~~~

This code is suitable for logging, metrics, or diagnostics. Do not use it to build a protocol such as:

~~~java
while (worker.getState() != Thread.State.WAITING) {
    // Không nên busy-wait theo state.
}
~~~

Reasons:

- The state may change before the loop processes the result.
- getState does not provide happens-before or visibility for business data.
- The thread may pass through the expected state very quickly and the caller misses it.
- Busy-waiting consumes CPU and makes timing unpredictable.
- A state does not indicate whether a business predicate is true.

For thread coordination, use CountDownLatch, Semaphore, Lock/Condition, Future, BlockingQueue, or an appropriate primitive. Use getState for observation, not instead of a synchronization primitive.

## 14. Thread.State is independent of interrupt status and daemon status

Thread state, interrupt status, and daemon flag are three separate aspects:

| Concept | API | Meaning |
| --- | --- | --- |
| State | `getState()` | Which phase/wait state the thread is in |
| Interrupt status | `isInterrupted()` | Whether the thread has received an interrupt request |
| Daemon status | `isDaemon()` | Whether the thread is a daemon thread |
| Liveness | `isAlive()` | Whether the thread has started and has not terminated |

A thread can be RUNNABLE while its interrupt status is set. A WAITING thread can be woken up due to an interrupt. A daemon thread can still be in any of the six states.

`isAlive()` returns false both when a thread is still NEW and when it is TERMINATED. Thus, relying solely on isAlive does not distinguish an unstarted thread from a completed thread; use getState when observing state is needed.

## 15. How does interrupt affect waiting states?

Interrupt is a signal requesting a thread to stop or change course according to a cooperative protocol. Its effect depends on the API the thread is calling:

- `Thread.sleep()`, `Object.wait()`, and `Thread.join()` throw InterruptedException when interrupted while waiting; the interrupt status is cleared when the exception is thrown.
- `LockSupport.park()` may return when the thread is interrupted; it does not throw InterruptedException and does not clear the interrupt status.
- A thread BLOCKED trying to enter synchronized does not get released from the monitor just by interrupting it; it still must wait to acquire the monitor.
- `ReentrantLock.lockInterruptibly()` can throw InterruptedException while the thread is waiting to acquire the lock.
- `ReentrantLock.lock()` does not have an interruptible contract; interruption does not cause the call to terminate on its own.

If catching InterruptedException without propagating it, it is usually necessary to restore the status:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

During diagnostics, `isInterrupted()` does not clear the interrupt status. The static method `Thread.interrupted()` reads and clears the status of the current thread; do not call it merely to observe because it mutates the state being diagnosed.

## 16. Common state transitions

The diagram below shows common transition paths, not a state machine that every thread must pass through in strict order.

~~~text
NEW
 |
 | start()
 v
RUNNABLE
 |  \
 |   \ monitor đang bị thread khác giữ
 |    v
 |  BLOCKED -------- monitor được nhả --------+
 |                                             |
 | wait()/join()/park()                        |
 +---------------------> WAITING --------------+
 |                          |
 |                          | notify/unpark/target ends
 |                          | hoặc interrupt
 |                          v
 |                       RUNNABLE
 |
 | sleep()/wait(timeout)/join(timeout)/parkNanos()
 +---------------------> TIMED_WAITING
                            |
                            | timeout/signal/interrupt
                            v
                         RUNNABLE

RUNNABLE -- run() kết thúc hoặc uncaught exception --> TERMINATED
~~~

Notes:

- RUNNABLE can transition directly to TERMINATED if the work finishes very quickly.
- WAITING after notify still has to reacquire the monitor before continuing if it came from Object.wait().
- BLOCKED can return to RUNNABLE when the monitor is acquired.
- TIMED_WAITING may end due to timeout before or after the scheduler grants CPU.
- A thread cannot return from TERMINATED to RUNNABLE; performing new work requires a new Thread or task.

## 17. Reading thread dumps to find wait causes

A thread dump is a snapshot of stack traces and states of multiple threads at a point in time. It helps answer:

- Which threads are BLOCKED and which monitor is contended?
- Which threads are WAITING on a Future, Condition, queue, or park?
- Which threads have a repeating stack trace and might be busy looping?
- Is there a deadlock cycle among monitors?
- Which worker is holding a lock that many other threads need?

When reading a dump:

1. Find BLOCKED threads and stack lines indicating synchronized/monitor contention.
2. Read the monitor owner information if the dump provides it.
3. Find the owner thread and see what it is doing; the owner may be doing I/O or invoking a callback while holding the lock.
4. Group WAITING threads by stack frames such as LockSupport.park, Object.wait, Future.get, or BlockingQueue.take.
5. Compare multiple dumps over time to see if stacks are making progress.
6. Check CPU usage separately to distinguish CPU-bound threads from waiting threads.
7. Check the deadlock report at the end of the dump if the JVM detected a cycle.

In modern JDKs, `jcmd <pid> Thread.print` or `jstack <pid>` can be used to take a thread dump. Use the right process ID and save the timestamp of each dump for comparison. Do not conclude deadlock just because many threads are WAITING; threads may be waiting for valid work.

## 18. Using ThreadMXBean to detect monitor deadlocks

The Java Management API provides `ThreadMXBean` to retrieve thread information in the JVM. The `findMonitorDeadlockedThreads()` API detects deadlock cycles involving intrinsic object monitors.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockDiagnostics {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findMonitorDeadlockedThreads();

        if (ids == null) {
            System.out.println("no monitor deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids);

        for (int i = 0; i < infos.length; i++) {
            ThreadInfo info = infos[i];
            if (info != null) {
                System.out.println(info.getThreadName());
                System.out.println(info.getThreadState());
                System.out.println(info.getLockName());
                System.out.println(info.getLockOwnerName());
            }
        }
    }
}
~~~

This method focuses on monitor deadlocks. Some deadlocks using ownable synchronizers such as ReentrantLock require the broader detection API added in later JDKs; on modern JDKs, `ThreadMXBean.findDeadlockedThreads()` can detect both monitors and ownable synchronizers. When using newer APIs, check the application's JDK baseline.

Not every WAITING or BLOCKED is a deadlock. Deadlock requires a lock dependency cycle where the threads in the cycle cannot make progress on their own. A thread waiting on a database or queue may simply be waiting for valid work.

## 19. Distinguishing deadlock, starvation, and hung threads

These three phenomena can produce thread dumps that look similar, but their causes differ:

| Phenomenon | Description | Signs to look for |
| --- | --- | --- |
| Deadlock | Threads hold resources and wait for each other in a cycle | Lock owner/waiter cycle; no thread in the cycle can advance |
| Starvation | A thread is repeatedly denied CPU, lock, or needed resources | Thread waits a long time while other workloads progress; fairness and contention need review |
| Stuck/hung task | A thread makes no progress due to I/O, dependency, or loop | Stack repeats at the same point, requests have no timeout, unresponsive dependency |

Thread.State is one piece of evidence. To diagnose, combine stack traces, CPU, lock ownership, queue depth, request latency, logs, and system metrics outside the JVM.

If many threads are BLOCKED on the same monitor, look for the owner and an overly long critical section. If many threads are WAITING on Future, look for the awaited task and whether the executor has enough workers. If a RUNNABLE thread consumes high CPU at the same stack, look for a loop or CPU-bound workload.

## 20. Common misinterpretation mistakes

| Misconception | Reality | Proper check |
| --- | --- | --- |
| RUNNABLE means currently running on CPU | May just be ready to be scheduled | Combine CPU usage and multiple thread dumps |
| BLOCKED covers every kind of lock wait | BLOCKED only describes waiting for an intrinsic monitor | Inspect stacks of ReentrantLock/AQS and LockSupport |
| WAITING always means deadlock | Could be a valid join, queue, condition, or park | Identify the object/API the thread is waiting on |
| TIMED_WAITING guarantees running upon timeout | Scheduler still must grant CPU; timeout only ends the wait condition | Check state and progress after timeout |
| interrupt releases a synchronized monitor | No; the thread still waits for the monitor | Use an interruptible lock if cancellation while waiting for lock is needed |
| getState can be used for synchronization | It is only a diagnostic snapshot | Use Lock, Condition, Future, latch, or queue |
| isAlive false means the thread has finished | NEW threads are also not alive | Combine with getState to distinguish NEW and TERMINATED |
| sleep releases monitors | sleep does not release monitors | Use wait/Condition if waiting for a predicate is needed |
| wait does not require holding a monitor | wait requires owning the monitor and releases that monitor while waiting | Call inside synchronized and use while |
| Thread.State reflects exact OS thread state | It is a JVM-model state | Use OS tools additionally when needed |

## 21. Practice exercises

An application has three threads:

- `worker-A` enters a synchronized method and holds the monitor while processing.
- `worker-B` calls the same synchronized method on the same object.
- `coordinator` calls `worker-A.join()` to wait for A to finish.

**Questions:**

1. Which state can worker-B be in while waiting for the monitor?
2. Which state can coordinator be in while A has not finished?
3. Which state does worker-A usually have while processing normal Java code?
4. If A calls Thread.sleep inside synchronized, can B acquire the monitor?
5. If A calls monitor.wait inside synchronized, is the monitor released?
6. If coordinator calls join(500), what happens when 500 ms elapse while A is still running?
7. If worker-B is interrupted while BLOCKED waiting for the monitor, does it immediately exit waiting?
8. If worker-A finishes, how is the coordinator calling join handled?
9. Can getState be used to guarantee B only enters the method after A completes?
10. What additional information besides Thread.State should be collected when diagnosing stuck threads?

### Guided answers

1. BLOCKED because B is waiting for the intrinsic monitor held by A.
2. WAITING if using join without a timeout.
3. RUNNABLE, even though it might not actually occupy the CPU at the moment of observation.
4. No. sleep does not release the monitor; B stays BLOCKED.
5. Yes. wait releases the monitor it was called on and reacquires it before returning.
6. join returns due to timeout; A may still be running. Coordinator should check A.isAlive().
7. No. Interrupt does not cause a synchronized monitor to be released; B still has to wait.
8. join returns; coordinator can continue.
9. No. getState is a snapshot and does not establish a synchronization relationship.
10. Stack traces, monitor owner, CPU usage, multiple thread dumps over time, lock/queue metrics, and interrupt status.

## 22. Thread diagnostic checklist

When a thread behaves abnormally, check in order:

1. **Identity:** thread name, ID, and owning executor/task.
2. **State:** NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING, or TERMINATED?
3. **Stack:** which method/API is the thread in?
4. **Lock owner:** if BLOCKED or parked on a lock, which thread is holding the resource?
5. **Wait condition:** is the thread waiting on a monitor, Condition, Future, queue, or permit?
6. **Interrupt:** is the interrupt status set; does the task respond?
7. **Liveness:** has the thread started, is it alive, can it terminate?
8. **CPU:** is RUNNABLE consuming high CPU or just waiting for the scheduler?
9. **Progress:** do multiple dumps show the stack changing?
10. **Deadlock:** is there a monitor/ownable synchronizer cycle?
11. **Timeout:** do I/O, Future, lock acquisition, and shutdown have deadlines?
12. **Executor:** does the pool have enough workers; is a task waiting on a child task in the same pool?
13. **Metrics:** queue depth, active workers, task duration, rejections, and latency.
14. **Remediation:** shorten critical sections, add timeouts, fix lock ordering, or improve cancellation protocol.

`Thread.State` is the observation language for thread lifecycles: NEW before start, RUNNABLE when eligible to execute, BLOCKED when waiting for an intrinsic monitor, WAITING/TIMED_WAITING when waiting for an event, and TERMINATED when run ends. Read states together with stack traces, lock owners, and interrupt status; a single snapshot alone does not prove a thread is progressing or deadlocked. Use getState for diagnostics, while coordination and lifecycle control must rely on synchronization primitives and cancellation with clear contracts. These APIs remain the foundation of thread diagnostics in modern Java.
