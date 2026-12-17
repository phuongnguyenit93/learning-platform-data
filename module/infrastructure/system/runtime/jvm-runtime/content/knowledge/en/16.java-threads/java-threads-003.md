# Distinguishing Java Thread States from Operating System Scheduling States

## Lesson Objectives

After this lesson, you will be able to:

- List and explain the six states in Java's `Thread.State`.
- Distinguish `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` according to JVM semantics.
- Explain why Java states are not a direct copy of scheduler states in the operating system.
- Distinguish a thread running on CPU, a thread ready to run, and a thread waiting for resources from the OS perspective.
- Read thread dumps to recognize monitor contention, parking, sleeping, I/O, and idle worker threads.
- Combine Java thread dumps with OS tools and Java Flight Recorder to investigate concurrency issues.
- Understand the difference between platform threads and virtual threads when correlating Java states with native carrier threads.

## 1. Two State Systems for Two Different Purposes

When observing a Java application, we often see states such as `RUNNABLE`, `BLOCKED`, or `WAITING`. When observing processes in the operating system, we see states such as running, ready, sleeping, or uninterruptible sleep. These two sets of names describe different layers of information.

**Java thread state** is the lifecycle and synchronization state exposed by the Java API via `Thread.State`. It indicates what phase the thread is in according to the Java execution model: not yet started, runnable, waiting for a monitor, waiting for a condition, waiting with a timeout, or terminated.

**OS scheduling state** is the state of a native thread or kernel task according to the scheduler and operating system. It indicates whether the thread is actively executing on a CPU, ready to be picked to run, waiting for a kernel event, stopped, or in another OS state.

There is no one-to-one mapping between the two groups. For example, a Java thread in `RUNNABLE` may actually be executing on a CPU, sitting in the scheduler's ready queue, or waiting for I/O inside a native call. Similarly, an OS `sleeping` state is not enough to conclude the Java thread must be `WAITING`; the thread could be waiting inside native code while the Java API still reports `RUNNABLE`.

```mermaid
flowchart TB
    J[Java Thread.State] --> J1[NEW]
    J --> J2[RUNNABLE]
    J --> J3[BLOCKED]
    J --> J4[WAITING]
    J --> J5[TIMED_WAITING]
    J --> J6[TERMINATED]
    O[OS scheduler state] --> O1[Running on CPU]
    O --> O2[Ready / runnable]
    O --> O3[Waiting / sleeping]
    O --> O4[Stopped / terminated]
    J2 -. may correspond to .-> O1
    J2 -. may correspond to .-> O2
    J2 -. native call may wait .-> O3
    J3 -. waiting for monitor .-> O3
    J4 -. parked or waiting .-> O3
    J5 -. timed wait .-> O3
```

The diagram illustrates only common cases, not a fixed conversion table. Java states are defined by the Java API; OS states are determined by the operating system.

## 2. The Six States in `Thread.State`

Java defines six values in the `java.lang.Thread.State` enum:

| Java state | Meaning in Java API | Common example |
|---|---|---|
| `NEW` | Thread has been created but has not started | `new Thread(...)` called, `start()` not yet called |
| `RUNNABLE` | Thread is executing in the JVM or eligible to be run by the OS scheduler | Running Java code, ready to run, or executing a native call |
| `BLOCKED` | Thread is waiting to acquire an intrinsic monitor to enter or re-enter `synchronized` | Waiting for an object lock held by another thread |
| `WAITING` | Thread is waiting indefinitely for another thread to perform a specific action | `Object.wait()`, `Thread.join()`, `LockSupport.park()` without timeout |
| `TIMED_WAITING` | Thread is waiting for a bounded period of time | `Thread.sleep()`, `wait(timeout)`, `join(timeout)`, `parkNanos()` |
| `TERMINATED` | Thread has finished execution | `run()` completed or exited due to an uncaught exception |

Java does not define separate enums for `READY` and `RUNNING`. Both situations from the scheduler's perspective can be observed as `RUNNABLE` from Java.

### 2.1. `NEW`

A newly created thread starts in the `NEW` state:

```java
Thread worker = new Thread(() -> doWork(), "worker");
System.out.println(worker.getState()); // NEW
```

Creating a `Thread` object does not create a running execution thread yet. Calling `start()` causes the JVM and OS to set up execution for the thread; the thread transitions to a runnable state. Do not call `run()` directly if your goal is to launch a new thread: calling `run()` as an ordinary method executes on the current thread.

### 2.2. `RUNNABLE`

`RUNNABLE` covers both when a thread is currently running and when a thread is ready but waiting for the scheduler to grant CPU. The Java API does not distinguish these two situations.

Example:

```java
while (!Thread.currentThread().isInterrupted()) {
    processNextItem();
}
```

While the thread executes this loop, it is typically in `RUNNABLE`. If the thread is preempted by the OS and moved back to the ready queue, `Thread.getState()` can still return `RUNNABLE`.

A thread invoking a native method or performing I/O through certain native paths can also be observed by Java as `RUNNABLE` even though the native thread is waiting inside the kernel. Thus, `RUNNABLE` does not imply high CPU usage.

### 2.3. `BLOCKED`

`BLOCKED` means a thread is waiting to acquire an intrinsic monitor to enter or re-enter a `synchronized` region.

```java
final class SharedCounter {
    private final Object lock = new Object();
    private int value;

    void increment() {
        synchronized (lock) {
            value++;
        }
    }
}
```

If thread A holds the `lock` monitor, and thread B calls `increment()` needing the same monitor, B can transition to `BLOCKED` until the monitor is released and B acquires entry rights.

`BLOCKED` in `Thread.State` has a very specific meaning: waiting for an intrinsic monitor. It is not a generic name for all blocked situations. A thread waiting on a socket, file I/O, semaphore, or `ReentrantLock` may be represented by another Java state, usually `RUNNABLE` or `WAITING`, depending on the API and implementation.

### 2.4. `WAITING`

`WAITING` indicates a thread is waiting for an action from another thread without specifying a timeout in the wait call.

Operations that commonly lead to this state:

- `Object.wait()` without timeout.
- `Thread.join()` without timeout.
- `LockSupport.park()` without a deadline.
- Some concurrency constructs that park internally, such as `CountDownLatch.await()` or `Future.get()` without timeout.

Example:

```java
final Object signal = new Object();

void awaitSignal() throws InterruptedException {
    synchronized (signal) {
        signal.wait();
    }
}
```

When calling `wait()`, the thread must own the object's monitor. `wait()` releases that monitor and puts the thread into a waiting state. Upon receiving `notify()`, `notifyAll()`, or an interrupt, the thread does not immediately resume running; it must reacquire the monitor before exiting `wait()`.

### 2.5. `TIMED_WAITING`

`TIMED_WAITING` is like `WAITING`, except the wait operation has a time limit:

```java
Thread.sleep(500);
```

Other examples include `Object.wait(timeout)`, `Thread.join(timeout)`, and `LockSupport.parkNanos()`.

The timeout only bounds the wait according to API semantics. It does not guarantee the thread will be run by the scheduler at the exact instant the timeout expires. After the timeout elapses, the thread may still have to wait for CPU or a monitor before continuing.

### 2.6. `TERMINATED`

A thread is in `TERMINATED` when its execution flow has ended. It cannot be started again:

```java
Thread worker = new Thread(() -> System.out.println("done"));
worker.start();
worker.join();

System.out.println(worker.getState()); // TERMINATED
```

If `start()` is called a second time on the same `Thread` object, Java throws `IllegalThreadStateException`. To perform new work, create a new `Thread` object or submit a new task to an executor.

## 3. Java States Do Not Fully Describe the Scheduler

### 3.1. The OS Usually Distinguishes Running and Ready

The OS scheduler must decide which native thread receives CPU time. Two fundamental states are commonly encountered:

- **Running:** the thread is executing on a logical CPU.
- **Ready/runnable:** the thread is eligible to run but waiting for CPU or has been preempted by the scheduler.

Java merges both into `RUNNABLE`. Therefore, a `Thread.State.RUNNABLE` snapshot does not answer whether the thread is consuming CPU at the exact instant the snapshot was taken.

To know whether a thread uses CPU, examine CPU time, execution samples, or OS scheduler metrics. `ThreadMXBean` can provide CPU time on some JVMs when the feature is supported and enabled; JFR or profilers can help correlate CPU activity with stack traces.

### 3.2. OS Waiting Does Not Equal Java `WAITING`

The operating system can put a native thread into a waiting state because of timers, I/O, page faults, futexes, condition variables, or kernel resources. The Java state reflects how the thread is managed by the JVM/API, not necessarily the exact reason the kernel is waiting.

For example, suppose a Java thread calls a native method to read a file. If the native call blocks in a system call, the OS may report the thread as sleeping or waiting. However, a Java thread dump may still show the thread as `RUNNABLE` at `Native Method`.

### 3.3. OS State Is Platform-Dependent Detail

State names and codes differ across Linux, Windows, macOS, and other operating systems. You should not build a fixed lookup table converting a Java state to a single letter or kernel code.

On Linux, `ps` commonly shows states such as:

| Common `STAT` code | General meaning |
|---|---|
| `R` | Running or runnable |
| `S` | Interruptible sleep |
| `D` | Uninterruptible sleep, typically waiting on kernel I/O/resource |
| `T` | Stopped or traced |
| `Z` | Zombie process/task in process context |

These are kernel/process states, not `Thread.State` values. `ps` may append secondary characters such as `<`, `N`, `L`, `s`, or `+`; their meanings depend on the tool and system.

On Windows, the scheduler has native states such as Ready, Running, Waiting, Standby, Transition, and other lifecycle states. Tools such as Process Explorer, Windows Performance Recorder/Analyzer, or debuggers can display states and wait reasons. These states do not share names with and do not have a one-to-one mapping to `Thread.State`.

## 4. Distinguishing `BLOCKED`, `WAITING`, and `TIMED_WAITING` by Synchronization Mechanism

These are the three states most frequently confused when reading thread dumps.

| Situation | Common Java state | Is the monitor released? |
|---|---|---|
| Waiting to enter `synchronized` because another thread holds the monitor | `BLOCKED` | Does not yet own the monitor, so there is none to release |
| Calling `Object.wait()` without timeout | `WAITING` | Yes, `wait()` releases the object's monitor |
| Calling `Object.wait(timeout)` | `TIMED_WAITING` | Yes, the monitor is released during the wait |
| Calling `Thread.sleep()` | `TIMED_WAITING` | Does not release held monitors |
| Calling `Thread.join()` without timeout | `WAITING` | Does not automatically release other application monitors held by the thread |
| Calling `LockSupport.park()` | Usually `WAITING` | Does not automatically release monitors |
| Calling `LockSupport.parkNanos()` | Usually `TIMED_WAITING` | Does not automatically release monitors |

### 4.1. `wait()` and `notify()`

`wait()` must be called while the thread holds the corresponding monitor. When called, the thread releases the monitor and waits. Another thread can acquire the monitor, modify shared state, and call `notify()` or `notifyAll()`.

`notify()` does not immediately transfer monitor ownership to the awakened thread. The waiting thread can continue only after it reacquires the monitor. In the meantime, it may transition from `WAITING` to `BLOCKED` if another thread still holds the monitor.

The proper usage pattern always checks the condition in a loop:

```java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    Item item = queue.remove();
}
```

The loop is required because spurious wakeups can occur and because the condition may have changed before the thread reacquires the monitor.

### 4.2. `sleep()` Does Not Release Monitors

```java
synchronized (lock) {
    Thread.sleep(1_000);
    updateState();
}
```

During sleep, the thread continues holding the `lock` monitor. Other threads needing the same monitor can remain `BLOCKED` throughout that entire time. If the goal is to wait for a condition coordinated between threads, use `wait`/condition or an appropriate concurrency primitive rather than sleeping inside a locked region.

### 4.3. `LockSupport.park()` and Synchronizers

`LockSupport.park()` pauses a thread until a permit, interrupt, or other wakeup condition occurs. Constructs such as `AbstractQueuedSynchronizer`, `ReentrantLock`, semaphores, and latches typically use park/unpark under the hood.

Therefore, a thread waiting on `ReentrantLock` may appear as `WAITING` or `TIMED_WAITING`, not `BLOCKED`. `BLOCKED` is reserved for waiting on the intrinsic monitor of `synchronized`.

`park()` can return early; code using it must check the condition in a loop and handle interrupts/permits with proper semantics. Do not use `Thread.getState()` as a substitute for a synchronization protocol.

## 5. Java States Change Over Time

`Thread.getState()` returns a snapshot at the moment of the call. Immediately after reading it, the thread may have transitioned to another state. A thread can rapidly transition through `RUNNABLE`, `BLOCKED`, and `RUNNABLE` within a very short span.

Example:

```java
Object lock = new Object();
Thread worker = new Thread(() -> {
    synchronized (lock) {
        // Perform work inside the synchronized region.
    }
});

worker.start();
System.out.println(worker.getState());
```

The output is nondeterministic. After `start()` returns, `worker` is no longer `NEW`, but at the moment `getState()` runs, it could be `RUNNABLE`, `BLOCKED`, or even `TERMINATED` if the work finished very quickly. Do not write tests expecting a specific state to appear at an unsynchronized instant.

### 5.1. Do Not Poll State for Coordination

The following code is an unreliable design:

```java
while (worker.getState() != Thread.State.TERMINATED) {
    // Busy wait
}
```

It can burn CPU, has races between checks and state transitions, and does not provide proper coordination semantics. Use `join()` to wait for a thread to terminate:

```java
worker.join();
```

To coordinate conditions, use `CountDownLatch`, `Semaphore`, `BlockingQueue`, `CompletableFuture`, `Condition`, or an appropriate primitive.

### 5.2. State Is Not a CPU Measurement

You cannot conclude a thread is causing high CPU solely from `RUNNABLE`, nor can you conclude the application is healthy solely because many threads are `WAITING`. A pool with many `WAITING` workers at `getTask()` may simply be normally idle; a single `RUNNABLE` thread in an infinite loop can saturate CPU continuously.

Combine Java state with CPU time, stack traces, OS scheduling data, and observation duration.

## 6. Platform Threads and Virtual Threads

### 6.1. Platform Threads

A platform thread is typically mapped relatively directly to a native OS thread. The JVM maintains the Java thread state, and the OS scheduler manages the corresponding native thread state.

When a platform thread is `RUNNABLE`, its native thread may be running or ready. When the Java thread waits on a monitor or parks, the OS thread typically waits on the corresponding synchronization or runtime mechanism. However, do not assume every state uses the exact same OS wait primitive across all platforms.

### 6.2. Virtual Threads

Virtual threads are lightweight Java threads scheduled by the JVM onto a pool of platform threads called carrier threads. Many virtual threads can take turns running on the same carrier.

Java `Thread.State` remains the abstraction for observing virtual threads. However, a virtual thread's state is not the carrier's scheduler state:

- A virtual thread can be `WAITING` because it is parked and unmounted from its carrier.
- The carrier thread can subsequently run a different virtual thread.
- The carrier can be `RUNNABLE` while the previous virtual thread is still waiting.
- Native methods or pinning operations can keep a virtual thread attached to its carrier during native code execution.

Therefore, you cannot take the carrier's state to deduce what a virtual thread is doing. Observe the right kind of thread and use virtual-thread-aware tools from the current JDK.

### 6.3. Thread Dumps with Virtual Threads

Modern JDKs can display virtual threads in thread dumps using dedicated formats, and `jcmd` has commands supporting virtual thread dumps depending on the version. For example, some JDK releases support:

```bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

Or use `jcmd <pid> Thread.dump_to_file` according to the syntax advertised by `jcmd <pid> help` for that runtime. Visibility, thread counts, and formats vary by JDK. Always check `jcmd <pid> help` and documentation for the exact version before using in production.

## 7. Reading Thread Dumps: Java State and Stack Trace

A thread dump is a useful snapshot to see where Java threads are, what they are waiting for, and which locks they hold. It is not a complete map of kernel scheduler states.

### 7.1. Taking a Thread Dump

On HotSpot, you can use:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Depending on the JDK, tool, and attach permissions, output may differ. `-l` requests additional information about ownable synchronizers/locks when supported.

### 7.2. `BLOCKED` Example

```text
"request-worker-12" BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.acme.Cache.refresh(Cache.java:42)
    - waiting to lock <0x00000007aabbccdd>

"request-worker-03" RUNNABLE
   java.lang.Thread.State: RUNNABLE
    at com.acme.Cache.rebuild(Cache.java:88)
    - locked <0x00000007aabbccdd>
```

Reading the example:

- `request-worker-12` is waiting for the intrinsic monitor whose identity is shown in the dump.
- `request-worker-03` holds the same monitor while executing `rebuild()`.
- This is evidence of contention on that monitor, not yet enough to conclude deadlock.

If the lock-holding thread performs I/O or runs too long inside the `synchronized` block, many requests can be blocked. Check the lock holder's stack and subsequent dumps.

### 7.3. `WAITING (parking)` Example

```text
"pool-1-thread-1" WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
    at java.util.concurrent.LinkedBlockingQueue.take(LinkedBlockingQueue.java:...)
    at java.util.concurrent.ThreadPoolExecutor.getTask(ThreadPoolExecutor.java:...)
```

This may be an idle worker thread waiting for a new task in the queue. `WAITING` is not automatically a bug. Check queue depth, task count, thread pool configuration, and workload to determine whether this is normal or whether a group of workers is unexpectedly waiting.

### 7.4. `TIMED_WAITING (sleeping)` Example

```text
"retry-scheduler" TIMED_WAITING (sleeping)
    at java.lang.Thread.sleep(Native Method)
    at com.acme.RetryLoop.pause(RetryLoop.java:25)
```

The thread is sleeping until timeout. If this is intentional retry/backoff, the state may be normal. If many threads sleep for a long time while requests hang, inspect retry policies and timeouts.

### 7.5. `RUNNABLE` Does Not Always Mean Using CPU

Example:

```text
"socket-reader" RUNNABLE
    at java.net.SocketInputStream.socketRead0(Native Method)
```

The thread dump can report `RUNNABLE` because the thread is in a native method. The actual OS thread may be waiting for socket data. To know if there is CPU burn, check CPU time, OS thread state/wait channel, and JFR/profiler.

### 7.6. A Thread Dump Is a Snapshot; Compare Over Time

A `BLOCKED` thread in one dump may simply be waiting briefly for a lock. A `WAITING` thread may be a validly idle worker. To identify persistent issues:

- Capture multiple dumps spaced over a time interval.
- Compare thread names, native IDs, states, and stack traces.
- Check whether the awaited lock has the same object/owner.
- Determine whether the thread makes progress or changes its stack.
- Correlate with throughput, latency, and CPU.

If the JVM reports `Found one Java-level deadlock`, inspect the lock cycle and involved threads. However, not every deadlock in native libraries or the operating system is detected by the JVM as a Java-level deadlock.

## 8. Correlating Java Threads with Native OS Threads

### 8.1. Native Thread ID in HotSpot Dumps

HotSpot thread dumps typically display `nid` (native thread ID) next to the Java thread name. The value is usually printed in hexadecimal. You can use this ID to locate the corresponding thread in OS tools if the tool and platform provide a suitable mapping.

On Linux, `ps -L` shows the TID in decimal. You can convert between decimal and hexadecimal to match against `nid` in the thread dump. Confirm the exact PID and timestamp because a thread may have exited or its ID may have been reused later.

### 8.2. Observing Threads on Linux

Useful commands:

```bash
ps -L -p <pid> -o pid,tid,stat,psr,pcpu,wchan:32,comm
```

This command shows process ID, thread ID, kernel state, recently run CPU, CPU usage, wait channel, and thread name.

```bash
top -H -p <pid>
```

`top -H` displays individual threads, useful for finding native threads with high CPU usage.

Reading `STAT` and `WCHAN` alongside `nid` helps determine whether the native thread is runnable, sleeping, or waiting on a specific kernel function. `WCHAN` may not have information depending on kernel/permission configuration.

### 8.3. Observing Threads on Windows

On Windows, you can use:

- **Process Explorer** to view thread lists, thread IDs, CPU, and stacks when appropriate symbols are available.
- **Windows Performance Recorder/Analyzer (WPR/WPA)** to capture and analyze ETW scheduling events, Ready/Running/Waiting times, and CPU scheduling.
- **WinDbg** to inspect threads, native stacks, and wait reasons when an appropriate dump is available.
- **PerfView** to analyze CPU sampling and certain ETW data.

`Get-Process` can provide thread counts and certain process properties, but it does not replace scheduler trace tools if you need to know accurately whether a thread is Ready, Running, or Waiting.

### 8.4. Do Not Infer State Solely from Thread Name

Names like `pool-1-thread-4`, `http-nio-*`, or `ForkJoinPool-*` indicate the framework, not whether the thread is running or waiting. Always inspect actual state, stack trace, lock information, and OS metrics.

## 9. Using Java Flight Recorder to Understand Wait Time and CPU

JFR captures runtime events over time, adding context that a snapshot thread dump lacks.

Events that are commonly helpful depending on the JDK and recording settings:

| JFR event | Investigates |
|---|---|
| `jdk.ExecutionSample` | Thread stacks at sampling instants, useful for CPU profiling |
| `jdk.ThreadCPULoad` | Thread CPU load over time when supported/enabled |
| `jdk.JavaMonitorEnter` | Contention when a thread tries to acquire an intrinsic monitor |
| `jdk.JavaMonitorWait` | Wait activity on monitors via `Object.wait()` |
| `jdk.ThreadPark` | Thread park/unpark and `LockSupport`-based synchronizers |
| `jdk.ThreadSleep` | Sleep duration from `Thread.sleep()` |
| `jdk.NativeMethodSample` | Certain native stack samples when supported by recording |

Event names and fields may vary by JDK version; check the actual recording and event metadata.

Start a short recording on a running process:

```bash
jcmd <pid> JFR.start name=thread-state settings=profile duration=60s filename=thread-state.jfr
```

Then view a summary:

```bash
jfr summary thread-state.jfr
```

Open the file in Java Mission Control to filter by thread, event, and stack trace. JFR helps answer how much time threads spent in monitor contention, parking, sleeping, or CPU samples during the recording window.

JFR does not turn Java states into OS scheduler states. If you need kernel Ready/Running/Waiting states, use ETW/WPA on Windows or Linux scheduler tools; align timestamps with JFR using native thread IDs and timestamps.

## 10. Investigation Workflow When an Application Is Slow or Hung

Suppose a service exhibits rising latency, some requests do not complete, and overall CPU is not high. You can follow these steps:

1. **Record symptoms:** start time, affected requests, throughput, p95/p99 latency, CPU, and thread count.
2. **Capture a thread dump:** use `jcmd <pid> Thread.print -l`; look for groups of `BLOCKED`, `WAITING`, `TIMED_WAITING`, and notable `RUNNABLE` stacks.
3. **Determine wait semantics:** Which monitor owner does `BLOCKED` wait on? Is `WAITING` parking, waiting, or joining? Is `TIMED_WAITING` sleeping or waiting on a timeout? Is `RUNNABLE` in native I/O?
4. **Capture subsequent dumps:** check whether states and stacks change; verify persistent waits vs. an accidental snapshot.
5. **Correlate with OS threads:** use `nid` to find the native TID; inspect CPU, kernel state, wait channel, or ETW scheduling timeline.
6. **Record JFR:** inspect execution samples, monitor enters, monitor waits, thread parks, sleeps, and thread CPU load.
7. **Formulate root cause:** distinguish CPU saturation, monitor contention, idle workers, I/O wait, deadlock, or missing task signal.
8. **Fix according to root cause:** shorten critical sections, avoid I/O in `synchronized`, fix pool/queue sizing, add timeouts, or tune backpressure.
9. **Re-measure:** confirm latency, throughput, CPU, and wait durations improved under an equivalent workload.

Do not increase thread counts simply because you see many `BLOCKED` or `WAITING` threads. If the cause is a long-held monitor or a hung I/O dependency, adding threads can worsen queueing and contention.

## 11. Illustrative Scenarios

| Observation | Possible interpretation | Needs verification |
|---|---|---|
| Many threads `BLOCKED` on the same monitor | Contention in `synchronized` block/method | Lock-holding thread, lock hold duration, critical section |
| Many workers `WAITING (parking)` in `ThreadPoolExecutor.getTask()` | Pool is idle, waiting for tasks | Queue depth, incoming workload, pool configuration |
| Many threads `TIMED_WAITING (sleeping)` | Retry/backoff, scheduler, or polling | Timeouts, retry policy, task schedule |
| One `RUNNABLE` thread with rising CPU time | Hot loop or CPU-bound processing | JFR execution samples, OS thread CPU |
| One `RUNNABLE` thread in native socket read | May be waiting on I/O in native code | OS wait channel, socket state, I/O timeout |
| Thread `WAITING` at `Future.get()` | Waiting for another task to finish | Task producer, executor starvation, dependency chain |
| Thread dump reports deadlock | Lock cycle detected by JVM | Lock owner, lock order, threads in the cycle |
| Virtual thread `WAITING`, carrier still `RUNNABLE` | Virtual thread parked/unmounted and carrier runs other work | Virtual thread dump, carrier activity, JFR |

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `RUNNABLE` means the thread is running on CPU | It includes both running and ready; some native waits also show `RUNNABLE` |
| Java has separate `READY` and `RUNNING` states | `Thread.State` combines them into `RUNNABLE` |
| `BLOCKED` means any kind of resource wait | `BLOCKED` specifically means waiting for an intrinsic monitor |
| Waiting on `ReentrantLock` is always `BLOCKED` | Typically parks and is represented as `WAITING` or `TIMED_WAITING` |
| `wait()` and `sleep()` both release monitors | `wait()` releases the object's monitor; `sleep()` does not release monitors |
| `notify()` immediately gives the monitor to the waiter | The waiter must compete and reacquire the monitor before continuing |
| `WAITING` always means deadlock | Can be idle workers or normal condition waiting |
| OS sleeping equals Java `WAITING` | OS state and Java state describe two different layers |
| Thread dump gives exact scheduler state | Thread dump mainly shows Java state/stack; OS trace is needed for scheduling |
| State read via `getState()` stays stable until next read | It is only a snapshot and can change immediately |
| Carrier state is the virtual thread state | One carrier can run many virtual threads over time |

## 13. Self-Check After the Lesson

1. Why does Java merge OS `Ready` and `Running` into `Thread.State.RUNNABLE`?
2. How does a thread waiting to acquire a `synchronized` monitor differ from a thread calling `Object.wait()`?
3. Why does `Thread.sleep()` not release monitors held by the thread?
4. Is a thread `RUNNABLE` inside `SocketInputStream.socketRead0()` definitely consuming CPU? What additional data is needed?
5. Under what situation is a worker `WAITING (parking)` in `ThreadPoolExecutor.getTask()` a normal state?
6. Why might a thread awakened by `notify()` still have to transition to `BLOCKED` before continuing?
7. Is `Thread.getState()` suitable as a coordination mechanism between two threads? Why or why not?
8. On Linux, what information needs to be matched between `nid` in a thread dump and TID from `ps -L`?
9. Which JFR events are useful for finding monitor contention, parking, and CPU activity?
10. Why cannot a virtual thread's state be inferred directly from its carrier thread's state?

## Takeaways

`Thread.State` describes thread state in the Java model: `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED`. Operating system scheduler state describes whether a native thread is running, ready to run, or waiting in the kernel; the two models do not map one-to-one. `RUNNABLE` does not prove a thread is using CPU, and `BLOCKED` only refers to waiting on an intrinsic monitor. Read states together with stack traces, lock owners, and observation time; use thread dumps to understand Java call stacks, JFR to view activity over time, and OS tools such as `ps -L`, `top -H`, ETW/WPA, or Process Explorer to determine actual scheduler state. For virtual threads, always distinguish the state of the virtual thread from the carrier platform thread executing it.
