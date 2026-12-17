# Role of the Main Thread, Application Background Threads, and Daemon Threads

## Lesson Objectives

A Java application begins executing on the thread that invokes the `main` method. While running, the application often creates additional threads to handle requests, send data, write logs, run periodic tasks, or perform parallel work. Some threads must keep the process alive until finished; others provide auxiliary services and can terminate once the application has no primary work left.

Java expresses this difference in impact on the JVM lifecycle through the **daemon** property of `Thread`. This property is often confused with the concept of a "background thread" in application design. Understanding both concepts helps you avoid cases where an application exits before finishing data writes, or conversely fails to exit because a worker thread was forgotten.

After this lesson, you will be able to:

- Explain the role of the main thread and application-created threads.
- Distinguish background work from the daemon/non-daemon property.
- Predict when the JVM continues running and when it begins shutdown.
- Create, name, wait for, and stop threads in a controlled manner.
- Manage worker threads, thread pools, and virtual threads in alignment with the application lifecycle.
- Use thread dumps and Java APIs to investigate live threads or threads preventing the process from exiting.

## 1. The Main Thread Is the Starting Point of the Application

When the launcher runs a class with an entry point, the JVM invokes the `main` method on the application's initial thread. This thread is normally named `main`, is a **platform thread**, and is non-daemon by default.

Example:

```java
public class MainThreadDemo {
    public static void main(String[] args) {
        Thread current = Thread.currentThread();

        System.out.println("Thread name: " + current.getName());
        System.out.println("Is daemon: " + current.isDaemon());
        System.out.println("State: " + current.getState());
    }
}
```

The output typically shows the thread name as `main` and `isDaemon()` as `false`. The state printed while the method is executing is typically `RUNNABLE`.

The main thread may execute an entire simple program, or serve as a coordinator:

1. Read arguments and startup configuration.
2. Initialize shared components such as connections, servers, or executors.
3. Create worker threads or submit tasks to a thread pool.
4. Wait for results, continue coordinating, or return from `main`.
5. Perform shutdown work and release resources when the application stops.

When `main` returns, only the main thread terminates. The JVM does not stop immediately by default at that point. Other non-daemon threads can continue running and keep the process alive.

## 2. Application Background Threads and Daemon Threads Are Different Concepts

In application design, a **background thread** typically refers to a thread performing auxiliary work relative to the coordinating thread or primary processing thread. Examples include queue workers, cache sync threads, log writers, or health-check tasks. This describes a work role, not a separate kind of `Thread` in Java.

A **daemon thread** is a thread whose daemon property is used by the JVM to decide when the process can exit. An application background thread can be either daemon or non-daemon depending on lifecycle requirements.

| Thread type | Role | Impact on JVM lifecycle |
|---|---|---|
| Main thread | Entry point, application coordinator | Non-daemon by default; when it exits, the JVM still checks other non-daemon threads |
| Non-daemon background worker | Completes application tasks such as queue processing or data persistence | Keeps the JVM alive while running |
| Daemon background worker | Auxiliary work that can be abandoned once the application finishes | Does not keep the JVM alive by itself |
| JVM internal threads | GC, JIT, service threads, and runtime tasks | Managed by the JVM; do not infer application lifecycle from thread names alone |

Daemon does not mean a thread has low priority, runs slowly, only runs when the CPU is idle, or is an OS service process. It is a Java thread property that affects JVM shutdown.

### 2.1. Example: A Non-Daemon Worker Keeps the JVM Alive

```java
public class NonDaemonWorkerDemo {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            System.out.println("Worker started");
            try {
                Thread.sleep(1500);
                System.out.println("Worker finished its task");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Worker was interrupted");
            }
        }, "report-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main is returning");
    }
}
```

The `main` thread may print `main is returning` and terminate before the worker. Because `report-worker` is non-daemon, the JVM continues running until the worker finishes. The exact ordering between log lines depends on OS scheduling, but the non-daemon worker keeps the JVM alive while active.

### 2.2. Example: A Daemon Does Not Keep the JVM Alive

```java
import java.util.concurrent.CountDownLatch;

public class DaemonWorkerDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch firstPulse = new CountDownLatch(1);

        Thread heartbeat = new Thread(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    System.out.println("background heartbeat");
                    firstPulse.countDown();
                    Thread.sleep(1000);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "heartbeat");

        heartbeat.setDaemon(true);
        heartbeat.start();

        firstPulse.await();
        System.out.println("main is returning");
    }
}
```

`main` waits for the heartbeat to emit its first signal, then returns. Once no non-daemon threads remain running, the JVM can begin shutdown even though `heartbeat` is still sleeping or about to iterate again. There is no guarantee the daemon will finish its loop, execute `finally`, flush data, or close resources before the process exits.

## 3. How Does the JVM Decide to Terminate the Process?

Under normal shutdown conditions, the JVM begins termination when no live non-daemon threads remain. Remaining daemon threads do not prevent the JVM from exiting.

```mermaid
flowchart TD
    A["Application starts: main runs"] --> B["main creates worker and daemon threads"]
    B --> C["main finishes"]
    C --> D{"Any live non-daemon thread?"}
    D -->|"Yes"| E["JVM keeps running"]
    E --> D
    D -->|"No"| F["Begin JVM shutdown"]
    F --> G["Run shutdown hooks"]
    G --> H["Complete shutdown and terminate process"]
```

Key points to remember:

- A newly created thread whose `start()` has not been called does not keep the JVM alive.
- An active non-daemon thread can keep the JVM alive even after `main` has finished.
- When only daemon threads remain, the JVM can begin shutdown.
- `System.exit(status)` instructs the JVM to perform an orderly shutdown regardless of whether non-daemon workers remain.
- `Runtime.getRuntime().halt(status)` stops the JVM immediately and bypasses shutdown hooks.
- OS-enforced process termination, power loss, or container kill can also bypass application cleanup steps.

### 3.1. Shutdown Hooks

An application can register a shutdown hook to perform work during an orderly shutdown:

```java
public class ShutdownHookDemo {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("Closing application resources");
                }, "application-shutdown-hook")
        );

        System.out.println("Application is running");
    }
}
```

When the JVM begins an orderly shutdown, registered hooks are started. They can run concurrently, and the order among hooks is not guaranteed. The JVM waits for the hooks to complete before finishing the shutdown process.

Shutdown hooks are suitable for coordinating resource closure or signaling application components to stop. A hook should complete quickly, be time-bounded, and avoid waiting indefinitely. Hooks must not be treated as a guarantee that data will always be saved: hooks do not run on `halt`, when the process is forcibly killed by the OS, or in certain fatal error scenarios.

For specific resources, close them where their lifecycle is owned using `try-with-resources`, `close()`, or the corresponding shutdown API. A shutdown hook is only a fallback layer for application-wide termination.

## 4. Creating and Managing Application Threads

### 4.1. Creating Threads with Thread and Runnable

A common approach is passing a `Runnable` to the `Thread` constructor:

```java
Runnable task = () -> {
    System.out.println("Running on " + Thread.currentThread().getName());
};

Thread worker = new Thread(task, "email-worker");
worker.start();
```

`start()` instructs the JVM to launch a new thread and then invoke `run()` on that thread. Calling `worker.run()` directly only executes the method body on the calling thread without creating a new thread. A `Thread` object can only be started once; calling `start()` a second time throws `IllegalThreadStateException`.

Naming threads helps when reading logs and thread dumps. Names should describe the task or worker group, such as `payment-worker-1`, `metrics-publisher`, or `file-indexer`.

### 4.2. Waiting for a Thread to Finish with join

If the main thread needs to wait for a worker to finish, use `join()`:

```java
Thread worker = new Thread(() -> doWork(), "import-worker");
worker.start();

try {
    worker.join();
    System.out.println("Import completed");
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    System.out.println("Main thread was interrupted while waiting");
}
```

`join()` does not cause the worker to finish by itself; it only makes the calling thread wait for the worker. You can use `join(timeout)` to bound the wait time. After a timeout, check `worker.isAlive()` to know whether the worker is still running.

### 4.3. Stopping a Thread with Interrupt

Do not use `Thread.stop()` to stop normal work. This API is unsafe because it can stop a thread while shared data is in an inconsistent state. The standard approach is to request stopping via interrupt or a synchronized control flag.

```java
Thread worker = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
    releaseWorkerResources();
}, "queue-worker");

worker.start();

// When the application needs to stop the worker:
worker.interrupt();
```

If the worker is in a blocking method that can throw `InterruptedException`, handle this signal. When catching the exception and unable to propagate it to the caller, typically restore the interrupt status via `Thread.currentThread().interrupt()` and then exit or forward the stop signal upward.

Interrupt is a cooperative request. It does not force arbitrary code to stop immediately. The worker needs to check the interrupt status and use APIs that respond to interrupts. If a native library or code that ignores interrupts blocks for a long time, stopping may require a separate mechanism.

## 5. Daemon Property and Inheritance Rules

### 5.1. Setting Daemon Before start

You can inspect and set the daemon property using `isDaemon()` and `setDaemon(boolean)`:

```java
Thread worker = new Thread(() -> refreshCache(), "cache-refresh");
worker.setDaemon(true);
worker.start();
```

The daemon status must be set before the thread starts running. Calling `setDaemon()` after the thread is already alive throws `IllegalThreadStateException`. A new thread inherits the daemon status of the thread that created it by default. Because `main` is typically non-daemon, threads created directly from `main` are also non-daemon by default.

This matters when a daemon thread spawns additional workers: child threads may default to daemon even if the spawning code does not call `setDaemon(true)`. If a child thread's lifecycle is critical, set the property explicitly before `start()`.

### 5.2. Choosing Daemon vs. Non-Daemon by Task

| Task | Typically appropriate choice | Reason |
|---|---|---|
| Transaction processing that must complete or roll back | Non-daemon, with a shutdown procedure | The application needs time to complete or safely abort |
| Writing critical data to durable storage | Non-daemon or lifecycle-managed executor | Must not exit mid-write |
| Queue worker that is the primary function of a service | Non-daemon | The worker is a core part of service operation |
| Cache refresh task that can re-run on startup | Can be daemon if waiting for results is unnecessary | Losing one refresh does not corrupt durable data |
| Best-effort telemetry work | Can be daemon | Trailing data can be dropped on process exit |
| Critical periodic tasks like lease renewal or checkpointing | Non-daemon or lifecycle-managed scheduler | Dropping the task can compromise system correctness |

There is no rule that every background thread must be daemon. Ask: if the JVM exits while this work is running, is the consequence acceptable? If the answer is no, keep the work within a non-daemon lifecycle and design a controlled shutdown.

## 6. Thread Pools and Worker Lifecycle

Creating a new thread for every task can be resource-intensive as task volume grows. Thread pools reuse workers, cap concurrency, and provide queue management.

Example with `ExecutorService`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class WorkerPoolDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            pool.submit(() -> process("order-101"));
            pool.submit(() -> process("order-102"));
        } finally {
            pool.shutdown();

            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }

    private static void process(String orderId) {
        System.out.println("Processing " + orderId
                + " on " + Thread.currentThread().getName());
    }
}
```

The default thread factory of common executors creates non-daemon workers. Therefore, if you forget to call `shutdown()` or close the executor, workers waiting for tasks can keep the JVM alive. `shutdown()` stops accepting new tasks and lets submitted tasks finish; `shutdownNow()` requests running workers to stop via interrupt and returns unstarted tasks on a best-effort basis per the implementation.

Design tasks to respond to interrupts and set an appropriate shutdown timeout. Do not turn an entire pool into daemon threads just to hide forgetting to close the executor; that can cause critical tasks to be cut off when the JVM exits.

In modern JDKs, `ExecutorService` can be managed as a closeable resource in environments supporting `AutoCloseable`. Whichever syntax is used, understand when tasks are awaited and the stop timeout limits.

## 7. Virtual Threads and Daemon Threads

Starting in Java 21, virtual threads are lightweight threads scheduled by the JVM onto carrier platform threads. Virtual threads are useful for applications with many concurrent tasks that spend most of their time waiting on I/O. They share much of the `Thread` API with platform threads, though their implementation and resource costs differ.

Virtual threads are always daemon threads. Therefore, virtual threads do not keep the JVM alive by themselves once all non-daemon threads have terminated. If an application starts tasks on virtual threads and lets `main` return immediately, the JVM may exit before the tasks complete.

Example launching a virtual thread:

```java
Thread task = Thread.startVirtualThread(() -> {
    System.out.println("Running in virtual thread: "
            + Thread.currentThread());
    performRequest();
});
```

If a task's result is needed by the application, wait for or coordinate it using `join`, `Future`, structured concurrency where appropriate for the JDK version, or an explicit lifecycle management mechanism. Do not rely on daemon status to determine whether critical tasks complete.

You can use a virtual-thread-per-task executor on JDK 21 and later:

```java
import java.util.concurrent.Executors;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> performRequest());
    executor.submit(() -> performAnotherRequest());
}
```

When closing the executor, the program waits for submitted tasks to finish per the `ExecutorService` contract. This shows that lifecycle management is still needed even though virtual threads are lightweight and daemon.

## 8. Thread Lifecycle States

The Java API provides `Thread.State` with six states. They help interpret thread dumps and `getState()` output:

| State | Meaning |
|---|---|
| `NEW` | `Thread` object created, `start()` not yet called |
| `RUNNABLE` | Executing in the JVM or ready/waiting for OS CPU scheduling; Java state does not separate RUNNING |
| `BLOCKED` | Waiting to acquire a monitor lock to enter or re-enter a `synchronized` block or method |
| `WAITING` | Waiting indefinitely for another action, e.g. `Object.wait()`, untimed `Thread.join()`, or `LockSupport.park()` |
| `TIMED_WAITING` | Waiting for a bounded duration, e.g. `Thread.sleep()`, `wait(timeout)`, or `join(timeout)` |
| `TERMINATED` | `run()` has finished or exited due to an unhandled exception |

A thread normally transitions from `NEW` to `RUNNABLE` when `start()` is called, then moves between `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`. When `run()` finishes, the state becomes `TERMINATED`.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNABLE: start()
    RUNNABLE --> BLOCKED: waiting for monitor lock
    BLOCKED --> RUNNABLE: lock acquired
    RUNNABLE --> WAITING: wait / join / park
    RUNNABLE --> TIMED_WAITING: sleep / wait(timeout) / join(timeout)
    WAITING --> RUNNABLE: notified / unparked / thread terminated
    TIMED_WAITING --> RUNNABLE: timeout or awakened
    RUNNABLE --> TERMINATED: run() finished
    TERMINATED --> [*]
```

`RUNNABLE` does not necessarily mean active CPU usage. A thread can be in Java's `RUNNABLE` state while blocked on an OS-level operation. When diagnosing, read the stack trace and lock/wait information alongside the state rather than relying on a single label.

## 9. Diagnosing an Application That Fails to Exit or Stops Prematurely

### 9.1. Application Does Not Exit After main Finishes

A common cause is a non-daemon worker still running or an executor that was not shut down. Check:

1. Which threads remain alive after `main` finishes?
2. Where were those threads created and what is their daemon status?
3. Are they running work, waiting on a queue, sleeping, or waiting on a lock?
4. Has the owning executor or scheduler been closed?
5. Is any shutdown hook blocked or waiting indefinitely?

You can list threads from application code in a test program:

```java
Thread.getAllStackTraces().keySet().forEach(thread ->
        System.out.printf("name=%s daemon=%s state=%s alive=%s%n",
                thread.getName(), thread.isDaemon(),
                thread.getState(), thread.isAlive())
);
```

This API is useful for observation but does not replace a full thread dump in production. Collection can be expensive, and the result is a point-in-time snapshot; thread states may change immediately afterward.

### 9.2. Using jcmd to Take a Thread Dump

For an observable Java process, run:

```bash
jcmd
jcmd <pid> Thread.print
```

A thread dump typically shows thread names, states, stack traces, and some monitor/lock details. Look for threads named worker, scheduler, pool, or application-assigned names. A worker in `WAITING` may simply be waiting on a queue normally; a group of threads `BLOCKED` on the same monitor may indicate contention.

In some environments, `jstack <pid>` can be used to capture a thread dump. Choose the tool available in the JDK with appropriate access permissions for the target process.

### 9.3. Distinguishing a Hung Application from Legitimate Waiting

A thread in `WAITING` is not necessarily a bug. For instance, an idle worker pool may wait for new tasks; a scheduler may sleep until its next interval; `main` may wait in `join()` for a worker. Correlate the stack, wait duration, CPU usage, and task status.

If the process stays alive without processing requests, investigate deadlocks, lock contention, queues with no consumers, blocked I/O, or workers that died due to exceptions. If the process exits too early, check whether tasks run on daemon/virtual threads without a non-daemon thread or coordination mechanism keeping the application alive.

## 10. Common Pitfalls and Misconceptions

| Misconception or pitfall | Correct understanding |
|---|---|
| When `main` ends, the JVM always exits | The JVM keeps running while any non-daemon thread is alive |
| All background workers should be daemon | Critical workers need a non-daemon lifecycle and explicit shutdown |
| Daemon means low priority | Daemon status does not replace thread priority and does not control CPU priority |
| Calling `run()` creates a new thread | Only `start()` launches a new thread; calling `run()` directly runs on the current thread |
| Daemon status can be changed at any time | Must be set before the thread is started |
| `interrupt()` kills a thread immediately | Interrupt is a cooperative signal; the task must respond |
| The JVM waits for daemons to flush logs before exiting | There is no guarantee daemons complete cleanup during JVM shutdown |
| Turning a thread pool into daemon threads fixes worker leaks | Shut down the executor and manage task lifecycles properly |
| Virtual threads need no management because they are lightweight | Virtual threads still require coordination, awaiting results, and error handling; they are always daemon |

## 11. Hands-On Exercise

Create a program with a main thread, a non-daemon worker, and a daemon heartbeat. Observe when each thread starts and finishes.

1. Run `NonDaemonWorkerDemo` from section 2.1. Note that `main` can return first, yet the process only exits after the worker finishes.
2. Run `DaemonWorkerDemo` from section 2.2. Observe that the heartbeat can stop as soon as the last non-daemon thread exits.
3. Remove `worker.setDaemon(false)` and print `worker.isDaemon()` before `start()`. Explain the default value inherited from its creator thread.
4. Try calling `setDaemon(true)` after `start()` in a separate program. Observe `IllegalThreadStateException`.
5. Create a thread pool, submit a task that sleeps for a finite duration, and try omitting `shutdown()`. Observe that the JVM stays alive because workers are non-daemon by default. Then add `shutdown()` and `awaitTermination()`.
6. Capture `jcmd <pid> Thread.print` while the worker is waiting. Identify the thread name, state, and stack trace.

During the exercise, do not use `System.exit()` to force the program to exit before observing its natural lifecycle. The goal is to explain which threads keep the JVM alive and what mechanism terminates it.

## Key Takeaways

The main thread runs the `main` method, but `main` finishing does not mean the JVM stops. The JVM continues while live non-daemon threads remain. An application background thread describes the work role; daemon is a property affecting the JVM's shutdown decision. Critical workers should be managed with explicit lifecycles, cooperative interrupts, joins, or executor shutdown. Daemon and virtual threads suit work that can be abandoned when the application exits; do not assign them responsibility for persisting critical data without a separate awaiting and completion mechanism.
