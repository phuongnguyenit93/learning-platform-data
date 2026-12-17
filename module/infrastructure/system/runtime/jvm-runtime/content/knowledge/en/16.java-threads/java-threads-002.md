# NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING, and TERMINATED States

Java provides six standard states in the `Thread.State` enum to describe the observable lifecycle of a thread: `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED`. These states help when reading thread dumps, understanding why a thread is not making progress, and distinguishing among waiting for CPU, waiting for a monitor, waiting for a signal, or having terminated.

An important point is that `Thread.State` is Java's state model, not a direct mirror of every thread state in the operating system. For example, `RUNNABLE` can include a thread that is actively executing or waiting for the operating system to grant CPU; `BLOCKED` only describes waiting to acquire an intrinsic monitor of `synchronized`. A thread waiting on a `ReentrantLock` is typically parked and may appear in `WAITING` or `TIMED_WAITING`, not necessarily `BLOCKED`.

This lesson belongs to the Java Threads section of the `RUNTIME_JVM_RUNTIME` module. When analyzing thread states, combine `Thread.State` with stack traces, awaited monitors, lock relationships, wait durations, and CPU activity; a single state alone is not enough to conclude that an application is hung or deadlocked.

## Objectives

After this lesson, you will be able to:

- Explain the meaning of all six `Thread.State` values.
- Describe events that typically transition a thread from one state to another.
- Distinguish `BLOCKED` from `WAITING` and `TIMED_WAITING`.
- Explain the effects of `synchronized`, `Object.wait`, `Thread.sleep`, `join`, `park`, and `interrupt`.
- Read thread states in thread dumps and combine them with stack traces to find the cause of waiting.
- Use `ThreadMXBean`, `jcmd`, `jstack`, and JFR to assist diagnostics.
- Avoid drawing incorrect conclusions from a single `getState()` call or from state names in a thread dump.

## 1. The Six States in `Thread.State`

The `java.lang.Thread.State` enum defines exactly six states:

| State | Meaning |
|---|---|
| `NEW` | The thread has been created, but `start()` has not been called yet |
| `RUNNABLE` | The thread is executing in the JVM or ready/waiting for operating system resources such as CPU |
| `BLOCKED` | The thread is waiting to acquire an intrinsic monitor to enter a `synchronized` block or method |
| `WAITING` | The thread is waiting indefinitely for another thread to perform a specific action |
| `TIMED_WAITING` | The thread is waiting for an action for a bounded period of time |
| `TERMINATED` | The `run()` method has finished, normally or due to an uncaught exception |

These states are the values returned by `Thread.getState()`. Java does not define separate `RUNNING` and `READY` states in the enum; both situations are commonly represented as `RUNNABLE`.

### 1.1. High-Level Lifecycle Diagram

~~~text
             new Thread(...)
                    |
                    v
                  NEW
                    |
                  start()
                    |
                    v
                RUNNABLE
             /      |       \
            /       |        \
     monitor       wait/      sleep, wait(timeout),
     contention    join/park  join(timeout), parkNanos
          |          |             |
          v          v             v
       BLOCKED    WAITING     TIMED_WAITING
          |          |             |
    monitor free  signal/       timeout, signal,
          |       interrupt/    interrupt/unpark
          |       termination       |
          +----------+--------------+
                     |
                     v
                 RUNNABLE
                     |
              run() finishes
                     |
                     v
                TERMINATED
~~~

This diagram shows common transitions, not an exhaustive state machine for every API. A thread can cycle through `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING` multiple times before terminating. States can also change very quickly between two observations.

## 2. `NEW` — Created but Not Yet Started

A thread is in the `NEW` state after the `Thread` object is constructed and before the `start()` method is called.

~~~java
Thread worker = new Thread(() -> {
    System.out.println("working");
});

System.out.println(worker.getState()); // NEW
System.out.println(worker.isAlive());  // false
~~~

At this point:

- The `Thread` object exists on the heap.
- The thread has not started executing its task on a separate execution flow.
- `getState()` returns `NEW`.
- `isAlive()` returns `false`.

### 2.1. `start()` vs. `run()`

Calling `start()` asks the JVM to launch a new thread. Once the new thread is scheduled, the JVM calls its `run()`.

~~~java
Thread worker = new Thread(() ->
        System.out.println(Thread.currentThread().getName()));

worker.start();
~~~

Calling `run()` directly is just a normal method call on the current thread:

~~~java
worker.run(); // Does not create a new thread
~~~

If `run()` is called directly, the code inside runs on the calling thread. The state of the `worker` object may remain `NEW` because `start()` was never called.

A `Thread` object can only be started once via `start()`. Calling `start()` a second time throws `IllegalThreadStateException`, even if the thread is already `TERMINATED`.

## 3. `RUNNABLE` — Executing or Ready to Execute

After `start()`, the thread leaves `NEW` and can enter `RUNNABLE`. This state includes:

- A thread actively executing bytecode or native code in the JVM.
- A thread that is ready but waiting for the operating system to grant CPU time.
- Certain situations waiting on operating system resources that may still be represented by the JVM as `RUNNABLE`.

Example:

~~~java
Thread worker = new Thread(() -> {
    long total = 0;
    for (long i = 0; i < 1_000_000_000L; i++) {
        total += i;
    }
    System.out.println(total);
});

worker.start();
System.out.println(worker.getState());
~~~

If `worker` has not finished yet, reading the state may return `RUNNABLE`. However, at the moment of reading, the thread could either be actively running or simply waiting for the CPU to allocate a time slice.

### 3.1. `RUNNABLE` Does Not Mean CPU Is Always Executing It

`Thread.State` does not distinguish between a thread occupying a CPU and a thread sitting in the OS runnable queue. Therefore:

- A `RUNNABLE` thread can consume high CPU.
- A `RUNNABLE` thread can also consume negligible CPU at the moment of observation.
- A native or I/O call may have different state representations depending on the JVM and platform.

To determine whether a thread is consuming CPU, combine thread dumps with per-thread CPU usage, JFR, or OS tools. You cannot conclude CPU usage solely from the label `RUNNABLE`.

### 3.2. A Thread Can Leave `RUNNABLE` for Many Reasons

A `RUNNABLE` thread can:

- Transition to `BLOCKED` when trying to enter `synchronized` while the monitor is held by another thread.
- Transition to `WAITING` when calling `wait()`, `join()` without timeout, or `park()`.
- Transition to `TIMED_WAITING` on `sleep()`, `wait(timeout)`, `join(timeout)`, or timed `park`.
- Transition to `TERMINATED` when `run()` finishes or exits due to an uncaught exception.

## 4. `BLOCKED` — Waiting for an Intrinsic Monitor

`BLOCKED` means a thread is waiting to acquire an intrinsic monitor to enter a `synchronized` block or `synchronized` method. Another thread currently holds that monitor.

Example:

~~~java
public class MonitorContention {
    private static final Object LOCK = new Object();

    public static void update() {
        synchronized (LOCK) {
            // Only one thread at a time holds the LOCK monitor
            doWork();
        }
    }

    private static void doWork() {
        // Illustrative work
    }
}
~~~

If `Thread-A` is inside `synchronized(LOCK)` and `Thread-B` calls `update()` needing the same monitor, `Thread-B` must wait. While waiting to acquire the monitor, `Thread-B` is in the `BLOCKED` state.

### 4.1. When Does `BLOCKED` Return to `RUNNABLE`?

When the thread holding the monitor exits the `synchronized` region and releases the monitor, one of the waiting threads can acquire it. The thread that acquires the monitor resumes execution, and its state typically becomes `RUNNABLE`.

There is no general FIFO guarantee that the longest-waiting thread always receives the monitor first. Do not rely on `synchronized` entry order to design fairness.

### 4.2. `BLOCKED` Applies Only to Intrinsic Monitors

This distinction is critical when reading thread dumps:

- Waiting to enter a `synchronized` block/method: `BLOCKED`.
- Waiting on `ReentrantLock.lock()`: typically `WAITING` because AQS/`LockSupport` can park the thread.
- Waiting on `Semaphore.acquire()`: typically `WAITING`.
- Waiting on `BlockingQueue.take()`: typically `WAITING`.
- Waiting on `Future.get()`: typically `WAITING` or `TIMED_WAITING` depending on the overload and implementation.

These APIs may use `park` or condition mechanisms internally rather than the intrinsic monitor of the `synchronized` keyword. Therefore, not all lock contention shows up as `BLOCKED`.

## 5. `WAITING` — Waiting Indefinitely for Another Action

`WAITING` is the state in which a thread waits for another thread to perform a specific action without specifying a timeout to expire automatically.

Operations that commonly lead to `WAITING`:

| Operation | What is the thread waiting for? |
|---|---|
| `Object.wait()` | Another thread calling `notify()`/`notifyAll()` on the same monitor, or the thread being interrupted |
| `Thread.join()` | The joined thread to terminate |
| `LockSupport.park()` | An unpark, interrupt, or other wakeup condition under the park mechanism |

Example:

~~~java
Object lock = new Object();

Thread waiter = new Thread(() -> {
    synchronized (lock) {
        try {
            lock.wait();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
});

waiter.start();
~~~

After `waiter` enters `wait()`, it stays in `WAITING` until awakened. The thread calling `wait()` must own the monitor of `lock`; otherwise, the JVM throws `IllegalMonitorStateException`.

### 5.1. `Object.wait()` Releases and Reacquires the Monitor

When calling `lock.wait()`:

1. The thread must currently own the monitor of `lock`.
2. The JVM places the thread in the object's wait set and releases that monitor.
3. The thread waits for `notify`, `notifyAll`, `interrupt`, or a spurious wakeup.
4. Once awakened, the thread must compete to reacquire that same monitor.
5. Only after reacquiring the monitor does `wait()` return or throw `InterruptedException`.

Because of step 4, a notified thread does not necessarily resume running immediately. If the monitor is still held by the notifier or another thread, the waiter may have to wait to acquire the monitor and appear as `BLOCKED` before continuing.

`wait()` only releases the monitor of the object on which it is invoked. It does not automatically release other monitors the thread may hold.

### 5.2. `notify()` Does Not Release the Monitor Immediately

`notify()` wakes one thread waiting on the same object's wait set; `notifyAll()` wakes all threads in the wait set so they compete to reacquire the monitor.

Calling `notify()` does not release the monitor. The thread calling `notify` retains the monitor until it exits the `synchronized` block or method. An awakened thread can proceed only after reacquiring the monitor.

Example:

~~~java
class Signal {
    private boolean ready;

    public synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
        System.out.println("ready");
    }

    public synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

The condition is checked in a `while` loop, not an `if`, because `wait()` can wake up spuriously and because multiple waiters can be awakened at once while only some condition checks remain true when each thread reacquires the monitor.

### 5.3. `Thread.join()` Without Timeout

`Thread-A` calling `worker.join()` waits for `worker` to terminate. Without a timeout, the thread calling `join()` is typically in `WAITING`.

~~~java
Thread worker = new Thread(() -> performTask());
worker.start();
worker.join();
System.out.println("worker completed");
~~~

When `worker` transitions to `TERMINATED`, the joining thread is awakened and can continue.

## 6. `TIMED_WAITING` — Waiting with a Time Limit

`TIMED_WAITING` is similar to `WAITING`, except with a time limit. The thread wakes up upon receiving an appropriate signal or when the timeout expires.

Common operations:

| Operation | Meaning |
|---|---|
| `Thread.sleep(milliseconds)` | Pauses the thread for the specified duration |
| `Object.wait(timeout)` | Waits on the wait set for at most the specified duration |
| `Thread.join(timeout)` | Waits for another thread to terminate for at most the specified duration |
| `LockSupport.parkNanos(nanos)` | Parks for at most the specified number of nanoseconds |
| `LockSupport.parkUntil(deadline)` | Parks until the deadline or until awakened |

Example:

~~~java
Thread sleeper = new Thread(() -> {
    try {
        Thread.sleep(2_000);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

sleeper.start();
System.out.println(sleeper.getState());
~~~

While sleeping, the thread is typically in `TIMED_WAITING`. When the time elapses or it is interrupted, the thread returns to a runnable state unless it terminates via exception handling.

### 6.1. `sleep()` Does Not Release Monitors

This difference often causes bugs:

~~~java
synchronized (lock) {
    Thread.sleep(2_000);
}
~~~

The thread calling `sleep` keeps holding the `lock` monitor for the entire sleep duration. Other threads trying to enter `synchronized(lock)` can still become `BLOCKED`.

Conversely:

~~~java
synchronized (lock) {
    lock.wait(2_000);
}
~~~

`wait(timeout)` releases the monitor lock while waiting and must reacquire the monitor before continuing.

### 6.2. `wait(timeout)` Can Return Before the Timeout

A thread waiting with `wait(timeout)` can be awakened by `notify`/`notifyAll`, interruption, timeout, or spurious wakeup. Therefore, timeout expiration is not the only way `wait(timeout)` finishes. Note: `wait(0)` means wait indefinitely and belongs to `WAITING`; only a positive wait duration produces `TIMED_WAITING`. The `wait(long timeout, int nanos)` overload also checks both parameters when determining whether the timeout is zero.

Similarly, `join(0)` means wait indefinitely and belongs to `WAITING`; `join(timeout)` with a positive timeout belongs to `TIMED_WAITING`. Calling `join(timeout)` can return if the target thread terminates before the deadline. After `join(timeout)` returns, check `isAlive()` if you need to know whether the target thread has actually terminated.

## 7. `TERMINATED` — The Thread Has Finished

A thread transitions to `TERMINATED` when its `run()` method completes. This happens when:

- Code inside `run()` reaches the end.
- Code inside `run()` executes `return`.
- An uncaught exception exits `run()`.

Example:

~~~java
Thread worker = new Thread(() -> {
    System.out.println("start");
});

worker.start();
worker.join();

System.out.println(worker.getState()); // TERMINATED
System.out.println(worker.isAlive());  // false
~~~

If an uncaught exception exits `run()`, the thread still becomes `TERMINATED` after the JVM invokes the uncaught exception handler. The `TERMINATED` state does not by itself indicate whether the work succeeded or failed; you must inspect results, logs, or exceptions.

A `TERMINATED` thread cannot be started again. If you need to run the work again, create a new `Thread` object or use an `ExecutorService` to manage tasks.

## 8. State Transition Table by Operation

| Situation | Typical state | Condition to continue |
|---|---|---|
| `Thread` created but not yet started | `NEW` | Call `start()` |
| Thread running or ready to run | `RUNNABLE` | Continue, wait, or terminate |
| Waiting to enter held `synchronized` monitor | `BLOCKED` | Acquire monitor |
| `Object.wait()` without timeout | `WAITING` | `notify`/`notifyAll`, interrupt, or wakeup |
| `Thread.join()` without timeout | `WAITING` | Target thread terminates |
| `LockSupport.park()` | `WAITING` | unpark, interrupt, or wakeup |
| `Thread.sleep()` | `TIMED_WAITING` | Timeout expires or interrupt |
| `Object.wait(positive timeout)` | `TIMED_WAITING` | Signal, timeout, interrupt, or wakeup |
| `Thread.join(positive timeout)` | `TIMED_WAITING` | Target thread terminates or timeout |
| `parkNanos`/`parkUntil` | `TIMED_WAITING` | unpark, interrupt, or expiration |
| `run()` completes | `TERMINATED` | No further state transitions |

These are common mappings on typical JVMs. For library APIs, native calls, virtual threads, and implementation details, check the stack trace and corresponding JDK documentation.

## 9. How Does Interrupt Affect Thread State?

`interrupt` is a mechanism to ask a thread to stop waiting or check a cancellation signal. It is not the same as forcibly killing a thread.

Behavior depends on what the thread is doing:

- If the thread is in `sleep()`, `wait()`, or `join()`, the call typically throws `InterruptedException` and clears the interrupt status.
- If the thread is in `park()`, `park` typically returns early on interrupt without clearing the interrupt status.
- If the thread is `BLOCKED` waiting for an intrinsic monitor, interruption does not acquire the monitor for the thread and does not make it exit `synchronized` entry immediately.
- If the thread is `RUNNABLE`, the interrupt status is set; application code must check or propagate that signal.

Example of handling `InterruptedException`:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

If a method cannot throw `InterruptedException` to its caller, it should usually restore the interrupt status via `Thread.currentThread().interrupt()` before exiting or handle it per the application's cancellation policy.

### 9.1. `Object.wait()` When Interrupted

If a thread is interrupted while in `wait()`:

1. The thread is awakened from the wait set.
2. The thread must reacquire the object's monitor.
3. After reacquiring the monitor, `wait()` throws `InterruptedException`.
4. The interrupt status has already been cleared when the exception is thrown.

Therefore, the thread executing the `catch` block after `wait()` is still inside the `synchronized` region that called `wait()`.

### 9.2. Interrupt Is Not `stop()`

Do not use `Thread.stop()` to terminate work. That API is deprecated because it can leave objects in an inconsistent state. Design task cancellation using interrupts, cancellation flags, timeouts, and task management facilities such as `ExecutorService`.

## 10. States in Practice with `synchronized` and `Lock`

Compare these two snippets:

~~~java
synchronized (monitor) {
    performWork();
}
~~~

and:

~~~java
lock.lock();
try {
    performWork();
} finally {
    lock.unlock();
}
~~~

If a thread cannot acquire the intrinsic monitor of `synchronized`, its state is `BLOCKED`. With `ReentrantLock`, waiting threads are typically parked via library synchronization mechanisms and may appear as `WAITING` or `TIMED_WAITING`.

This explains why a thread dump can show many `WAITING` threads while the application is contending on a `ReentrantLock`. The name `WAITING` does not mean the thread is calling `Object.wait()`.

To find out why a thread is waiting, read the stack trace:

- `Object.wait`: typically shows `java.lang.Object.wait` in the stack.
- `Thread.join`: shows `Thread.join` or related frames.
- `LockSupport.park`: shows `LockSupport.park` and library frames like `AbstractQueuedSynchronizer`.
- `ReentrantLock`: typically shows `AbstractQueuedSynchronizer` or `ConditionObject`.
- `synchronized` contention: shows `BLOCKED` along with monitor wait details in the dump.

## 11. Observing `Thread.State` in Java Code

`Thread.getState()` returns a snapshot of the state at the moment of the call:

~~~java
Thread worker = new Thread(() -> {
    try {
        Thread.sleep(500);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

System.out.println(worker.getState()); // NEW
worker.start();
System.out.println(worker.getState()); // May be RUNNABLE or TIMED_WAITING
~~~

The second read is not guaranteed to be a specific state. The thread might not have been scheduled yet, might have entered sleep, or might already have terminated before `getState()` is called.

### 11.1. `getState()` Is Not a Synchronization Mechanism

Do not write business logic based on checking a state once:

~~~java
if (worker.getState() == Thread.State.TERMINATED) {
    // Assumes worker has definitely finalized its result
}
~~~

If you need to wait for a thread to finish, use `join()`. If you need to wait for a task result, use `Future.get()` or `CompletionStage`. If you need to coordinate multiple threads, use `CountDownLatch`, `Semaphore`, `Phaser`, `BlockingQueue`, or appropriate synchronization constructs.

The state can change immediately after `getState()` returns. It is an observational/diagnostic snapshot, not a contract about future state.

### 11.2. Example: Waiting for a Condition with `wait`/`notify`

~~~java
class OneShotSignal {
    private boolean open;

    public synchronized void await() throws InterruptedException {
        while (!open) {
            wait();
        }
    }

    public synchronized void release() {
        open = true;
        notifyAll();
    }
}
~~~

A thread calling `await()` can enter `WAITING`. After `release()`, it is awakened, competes for the monitor again, and proceeds once it acquires the monitor. Using `while` ensures the condition is rechecked before continuing.

## 12. Reading Thread Dumps

A thread dump is a snapshot of a process's threads at a point in time. It typically shows thread names, Java states, stack traces, monitors awaited or held, and some synchronization details.

On HotSpot, dumps can be captured with:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

Replace `<pid>` with the actual Java process ID. Exact syntax and support depend on the JDK; check the help of the exact runtime if a command is unavailable.

### 12.1. How to Read a Thread Dump

For each important thread:

1. Read the thread name to identify its role, e.g., `http-worker`, `scheduler`, or `pool-worker`.
2. Check the Java state such as `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING`.
3. Read the stack trace from top to bottom to find the current operation.
4. Look for which monitor it is waiting on, which monitor it holds, or which mechanism it is parked on.
5. Cross-reference with other threads to find the lock owner or dependency chain.
6. Take additional dumps after an interval to see if the thread is making progress.

One dump is just a snapshot. A thread in `WAITING` for a few milliseconds may be normal; multiple identical dumps over a prolonged period indicate a need for deeper investigation.

### 12.2. `BLOCKED` and Lock Owners

A `BLOCKED` thread usually reports the monitor it is waiting on. If multiple threads wait on the same monitor, find the thread holding that monitor. If the thread holding the monitor is itself waiting on another monitor, a dependency chain or deadlock may exist.

Not all lock types are displayed the same way as intrinsic monitors. For `ReentrantLock`, AQS, or other primitives, read the stack trace to understand the waiting mechanism.

### 12.3. `WAITING` Does Not Always Mean Deadlock

Valid `WAITING` cases:

- A worker waiting for tasks in a `BlockingQueue`.
- A thread waiting for a `Future` to complete.
- A thread pool worker waiting for new work.
- A thread waiting on a latch or condition.
- A thread waiting for another thread to finish via `join()`.

Deadlock requires an unresolvable dependency cycle, such as A holding `lock-1` waiting for `lock-2` while B holds `lock-2` waiting for `lock-1`. A single `WAITING` thread is not enough to conclude deadlock.

## 13. Using `ThreadMXBean` to Inspect States and Deadlocks

JMX provides `ThreadMXBean` in the `java.lang.management` package:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class ThreadInspector {
    public static void main(String[] args) {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        for (long id : bean.getAllThreadIds()) {
            ThreadInfo info = bean.getThreadInfo(id, 20);
            if (info != null) {
                System.out.println(
                        info.getThreadName() + " : " +
                        info.getThreadState()
                );
            }
        }

        long[] deadlocked = bean.findDeadlockedThreads();
        if (deadlocked != null) {
            System.out.println("Deadlock detected:");
            for (long id : deadlocked) {
                ThreadInfo info = bean.getThreadInfo(id);
                System.out.println(info);
            }
        }
    }
}
~~~

`ThreadMXBean` allows you to:

- List thread IDs managed by the JVM.
- Retrieve `ThreadInfo` and `Thread.State`.
- View stack traces and monitor/ownable synchronizer info when requested and supported by the runtime.
- Read CPU time or contention statistics if enabled and supported by the JVM.
- Detect deadlocks via `findDeadlockedThreads()`.

`findDeadlockedThreads()` can detect deadlock cycles involving object monitors and ownable synchronizers supported by the JVM. `findMonitorDeadlockedThreads()` focuses only on monitors. These tools do not detect all application-level logical waits, such as two `Future`s waiting on each other in a cycle without creating a JVM-visible lock cycle.

## 14. Java Flight Recorder and Thread Events

JFR records thread activity over time, complementing thread dumps:

- `jdk.ThreadStart` and `jdk.ThreadEnd` for thread lifecycle.
- `jdk.JavaMonitorEnter` for time spent waiting to enter an intrinsic monitor.
- `jdk.JavaMonitorWait` for `Object.wait()` activity.
- `jdk.ThreadPark` for situations where threads are parked.
- `jdk.ThreadSleep` for sleep durations.

Exact event names, data fields, and recording thresholds depend on the JDK, recording configuration, and detail level. A recording can be started on HotSpot with:

~~~bash
jcmd <pid> JFR.start name=threads settings=profile duration=60s filename=threads.jfr
~~~

Open the recording in JDK Mission Control to inspect thread activity, monitor contention duration, parks, and related events. JFR is useful for knowing when and how often threads wait; thread dumps are useful for viewing stacks and lock relationships at a specific moment.

## 15. Virtual Threads and `Thread.State`

Since Java 21, virtual threads are a standard feature. A virtual thread is still a `Thread` object and still uses the `Thread.State` values in the API. However, scheduling differs from platform threads:

- Virtual threads are mapped by the JVM scheduler onto a set of platform threads called carrier threads.
- When a virtual thread parks on a supported operation, it can unmount from its carrier so the carrier can run another virtual thread.
- Thread dumps and virtual thread observation tools may display them differently depending on the JDK.
- Do not infer that a virtual thread occupies an OS thread just because it exists or is `RUNNABLE`.

`Thread.State` remains useful for understanding logical state, but when diagnosing virtual threads, use tools supporting the running JDK version and distinguish virtual threads from carrier platform threads.

## 16. Workflow for Investigating Stuck or Non-Progressing Threads

When an application has hanging requests, exhausted thread pools, or rising latency, proceed as follows:

1. Take one or more thread dumps using `jcmd` or `jstack`.
2. Group threads by name, state, and stack trace.
3. Find `BLOCKED` threads and identify the monitor owner.
4. Find `WAITING`/`TIMED_WAITING` threads and read frames showing whether they wait on `wait`, `join`, `park`, `Future`, a queue, or a condition.
5. Check whether `RUNNABLE` threads have stacks in hot loops, I/O, or native code; correlate with CPU time.
6. Use `ThreadMXBean` or the dump's deadlock report to find lock cycles.
7. Compare multiple dumps to see whether thread stacks move or states change.
8. Use JFR to quantify monitor contention, parking, sleeping, and thread activity over the problematic period.
9. Correlate with application logs, request IDs, pool metrics, and timeouts to locate the business-layer cause.

Do not simply count `WAITING` threads and conclude that a thread pool is hung. A pool worker waiting on a `BlockingQueue` when there are no tasks is normal. What to look for is threads failing to make progress while pending work continues to accumulate.

## 17. Common Misconceptions

1. **"RUNNABLE means running on the CPU."** Incorrect. `RUNNABLE` includes threads that are ready but waiting for CPU or OS resources.
2. **"BLOCKED covers every kind of lock wait."** Incorrect. `BLOCKED` describes waiting for an intrinsic monitor; `ReentrantLock` and many other primitives typically park threads.
3. **"WAITING is always caused by Object.wait()."** Incorrect. `join()` without a timeout and `LockSupport.park()` can also produce `WAITING`.
4. **"TIMED_WAITING is only caused by sleep()."** Incorrect. `wait(timeout)`, `join(timeout)`, `parkNanos`, and `parkUntil` can also produce this state.
5. **"sleep() releases synchronized monitors."** Incorrect. `sleep` does not release monitors; `Object.wait()` releases the monitor of the target object.
6. **"notify() makes the waiter run immediately."** Incorrect. The waiter must reacquire the monitor; the notifier holds the monitor until exiting `synchronized`.
7. **"interrupt terminates a thread immediately."** Incorrect. `interrupt` sets a signal; running code must respond according to a cancellation policy.
8. **"TERMINATED indicates task success."** Incorrect. A thread can terminate due to an uncaught exception.
9. **"getState() can be used for synchronization."** Incorrect. It only returns a snapshot that may be stale immediately after reading.
10. **"A WAITING thread is a deadlock."** Incorrect. Waiting on tasks, queues, latches, or other threads is normal behavior if a wakeup path exists.

## Conclusion

The six states `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED` describe the main phases in the Java thread lifecycle. `NEW` is before `start`; `RUNNABLE` includes running or ready; `BLOCKED` is waiting for an intrinsic monitor; `WAITING` and `TIMED_WAITING` are indefinite or bounded waits; `TERMINATED` is after `run()` completes.

When diagnosing, do not look only at the state name. Read the stack trace, the monitor or synchronizer being awaited, the operation causing parking, interrupt status, and progress across multiple dumps. `ThreadMXBean` helps observe and detect certain types of deadlocks; JFR provides time-series data on monitor waits, parks, and sleeps. Combining these tools helps distinguish normal waiting states from contention, starvation, or deadlocks in JVM applications.
