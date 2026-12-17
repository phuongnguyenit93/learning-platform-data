# JVM Termination Conditions When No Threads Keep the Process Alive

A Java application may finish executing the `main` method while the JVM process remains active. A common reason is that at least one **non-daemon thread** is still alive, such as a worker thread, a thread in an `ExecutorService`, or an unfinished background task.

The core rule is: **the JVM begins its natural shutdown process when all started non-daemon threads have terminated.** Daemon threads do not keep the JVM alive. Beyond this natural condition, the program or operating system environment can explicitly request the JVM to terminate. Understanding this rule explains why applications fail to exit, how to shut down thread pools properly, and the limitations of shutdown hooks.

## 1. Conditions That Keep the JVM Running

The JVM tracks the lifecycle of threads inside the process. While at least one non-daemon thread remains alive, the JVM continues running normally, even if the `main` thread has already terminated.

A thread is considered alive from after `start()` succeeds until its `run()` method finishes. A thread that is running, sleeping (`TIMED_WAITING`), waiting (`WAITING`), or blocked (`BLOCKED`) is still alive. A waiting state does not strip a thread of its ability to keep the process alive.

| State | Keeps JVM alive? | Explanation |
|---|---|---|
| Non-daemon thread running | Yes | The JVM continues operating until the thread finishes or an explicit shutdown request occurs. |
| Non-daemon thread in `WAITING`, `TIMED_WAITING`, or `BLOCKED` | Yes | The thread is still alive even though it is temporarily not executing Java instructions. |
| Daemon thread running or waiting | No | Daemons do not prevent the JVM from starting shutdown when no non-daemon threads remain. |
| Terminated thread | No | `run()` has returned or exited via an exception; the thread is no longer alive. |
| Thread created but not started (`start()`) | No | The thread has not entered active JVM execution. |

The JVM can also be requested to exit via `System.exit`, `Runtime.exit`, `Runtime.halt`, or events from the operating system. These cases have different procedures and cleanup guarantees, covered in later sections.

## 2. Non-Daemon Threads and Daemon Threads

### 2.1 Non-Daemon Threads

Non-daemon is the standard thread kind and is the default for the `main` thread. If a non-daemon thread is created and started, the JVM must wait for that thread to finish before automatically initiating shutdown.

Example:

```java
public class MainThreadExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(10_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "worker");

        worker.start();
        System.out.println("main finished");
    }
}
```

After printing `main finished`, the `main` thread terminates. However, `worker` is non-daemon by default and sleeps for the specified duration. The JVM remains alive until `worker` finishes. `Thread.sleep` does not make a thread lose its ability to keep the process alive.

### 2.2 Daemon Threads

Daemon threads are commonly used for background support work, such as certain maintenance or monitoring tasks. When only daemon threads remain alive and no other shutdown request has occurred, the JVM can begin shutdown. The JVM does not wait for daemon threads to finish their work.

```java
public class DaemonExample {
    public static void main(String[] args) {
        Thread background = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                    System.out.println("background heartbeat");
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }, "background-worker");

        background.setDaemon(true); // Must be called before start().
        background.start();
        System.out.println("main finished");
    }
}
```

In this example, when `main` finishes, if no other non-daemon threads remain, the JVM starts shutdown. `background` can be stopped when the shutdown sequence completes; there is no commitment that the loop will finish or print another heartbeat line.

### 2.3 Determining Daemon Status

You can check with `isDaemon()` and configure with `setDaemon(true)`:

```java
Thread worker = new Thread(task, "worker");
worker.setDaemon(true);
System.out.println(worker.isDaemon()); // true
worker.start();
```

Rules to remember:

- `setDaemon` must be called before `start()`. Calling it after the thread has started throws `IllegalThreadStateException`.
- A new thread inherits the daemon status of its creator thread by default. Threads created from `main` are usually non-daemon; threads created from a daemon thread usually remain daemon.
- The `main` thread launched by the JVM is non-daemon in standard Java applications.
- Do not use daemon threads for work that must be guaranteed to finish, such as writing critical data, committing transactions, or closing resources. The JVM may exit before the daemon thread completes.

Daemon status is not a CPU priority mechanism and does not make a thread run faster. It only affects the condition under which the JVM automatically starts shutdown.

## 3. Why Does the Process Stay Alive After `main` Finishes?

Ending `main` only ends a single thread. It does not mean the JVM must exit immediately. Other threads created in the program or by libraries can continue running.

Common causes:

- A manually created thread via `new Thread(...).start()` is still running or waiting indefinitely.
- A thread is blocked waiting on I/O, a monitor, a socket, a queue, or a synchronization condition.
- An executor created non-daemon workers and was never shut down.
- A scheduler or background library keeps worker threads active.
- A thread is deadlocked or waiting on a condition that never occurs.

This explains the following situation:

```java
public static void main(String[] args) {
    Thread listener = new Thread(() -> {
        while (true) {
            try {
                Thread.sleep(1_000);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }, "listener");

    listener.start();
    // main finishes, but listener remains alive.
}
```

This loop has an additional flaw: when interrupted, the thread restores the interrupt flag but does not exit the loop. A more cooperative approach exits `run()` upon receiving an interrupt:

```java
Thread listener = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            Thread.sleep(1_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            break;
        }
    }
}, "listener");
```

`interrupt()` is a cooperative request, not a command that forcibly terminates a thread. If code ignores interrupts or gets stuck in an unresponsive operation, the thread can stay alive and keep the JVM running.

## 4. Executors and Thread Pools Can Keep the Process Alive

APIs in `java.util.concurrent` often create threads on the developer's behalf. With `Executors.newFixedThreadPool`, `newSingleThreadExecutor`, and many other default factories, workers created by the default thread factory are non-daemon. Once a task completes, the worker may keep waiting for new tasks; it remains alive and keeps the JVM running.

A commonly confusing example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PoolExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        pool.submit(() -> System.out.println("task done"));
        // Pool is not shut down.
    }
}
```

The task may print `task done`, yet the pool's worker threads keep waiting for the next task. Because workers are non-daemon, the process can stay alive even after `main` returns.

### 4.1 Shutting Down an Executor Properly

`ExecutorService.shutdown()` stops accepting new tasks and allows already submitted tasks to complete. This call does not wait for all tasks to finish. If waiting is required, use `awaitTermination`.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ManagedPoolExample {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            pool.submit(() -> doWork());
            pool.submit(() -> doMoreWork());
        } finally {
            pool.shutdown();
        }

        try {
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    static void doWork() { /* perform work */ }
    static void doMoreWork() { /* perform work */ }
}
```

These methods have distinct meanings:

| Method | Behavior |
|---|---|
| `shutdown()` | Stops accepting new tasks; already accepted tasks are allowed to finish. Does not wait for them to terminate. |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate, up to the specified duration. |
| `shutdownNow()` | Requests an immediate stop by interrupting running tasks and returns unstarted tasks; this is a best-effort attempt. |

Tasks must respect interrupts in order to stop cleanly. `shutdownNow()` cannot guarantee termination of a stuck task or one that deliberately ignores interrupts. If a worker remains non-daemon and alive, the JVM still may not exit.

In Java 19 and later, `ExecutorService` implements `AutoCloseable`, so try-with-resources can be used to close the executor per `close()` semantics (waiting for tasks to complete). On older Java versions, manage `shutdown` and `awaitTermination` explicitly as shown above.

## 5. Virtual Threads and JVM Termination Conditions

Starting in Java 21, virtual threads offer a lightweight option for concurrent tasks. Virtual threads are always daemon threads; the API does not allow changing them to non-daemon. Therefore, virtual threads do not keep the JVM alive on their own.

```java
public class VirtualThreadExample {
    public static void main(String[] args) {
        Thread.startVirtualThread(() -> {
            try {
                Thread.sleep(5_000);
                System.out.println("virtual task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        System.out.println("main finished");
    }
}
```

If `main` finishes and no other non-daemon threads remain, the JVM may shut down before the virtual task prints `virtual task completed`. If the program needs to wait for the task, synchronize explicitly:

```java
public class WaitForVirtualThread {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.startVirtualThread(() -> {
            System.out.println("virtual task completed");
        });

        task.join(); // main waits for the virtual thread to finish.
    }
}
```

Here, `main` remains non-daemon and waits on `join()`. Once the virtual thread finishes, `main` can exit; if no other non-daemon threads exist, the JVM begins shutdown.

The key takeaway is that the number of running virtual threads is not a condition that keeps the process alive. A program needs a non-daemon thread or an equivalent waiting mechanism to preserve the application lifecycle until required tasks finish.

## 6. Ways the JVM Begins Shutdown

Two groups of scenarios should be distinguished: natural shutdown because no non-daemon threads remain, and explicit shutdown requested by the program or the environment.

### 6.1 Natural Shutdown

When all started non-daemon threads terminate, the JVM begins shutdown. Living daemon threads do not prevent this process. The JVM then runs registered shutdown hooks and completes shutdown steps according to the implementation.

### 6.2 `System.exit` and `Runtime.exit`

An application can instruct the JVM to begin shutdown with:

```java
System.exit(0); // Exit with status code 0.
```

`System.exit(status)` invokes the exit mechanism of `Runtime`. This call initiates the shutdown sequence even if non-daemon threads are still alive. Running application threads are not guaranteed time to complete their work; the JVM runs shutdown hooks and then exits. Status code `0` conventionally indicates success and non-zero values indicate errors.

Do not call `System.exit` inside shared libraries or request-handling code, because it terminates the entire JVM hosting the application. Decisions to stop the process belong in the application orchestration layer.

### 6.3 `Runtime.halt`

`Runtime.getRuntime().halt(status)` forcibly terminates the JVM immediately. It bypasses shutdown hooks and normal shutdown steps. Use it only when an emergency stop is required and the lack of reliable cleanup is acceptable.

```java
Runtime.getRuntime().halt(2);
```

After `halt`, the program cannot rely on `finally` blocks, shutdown hooks, or normal resource-closing mechanisms to complete.

### 6.4 Signals and OS-Initiated Termination

In common environments, signals such as `SIGINT` (e.g., Ctrl+C in a terminal) or `SIGTERM` typically instruct the JVM to perform an orderly shutdown, including running shutdown hooks. Signal handling details depend on the OS, JVM, and how the process was launched.

A forceful termination request such as `SIGKILL` on Unix/Linux (`kill -9`) gives the JVM no opportunity to run shutdown hooks. Similarly, a JVM crash, forced process termination by the OS, power loss, or an instant container kill can bypass application cleanup. Shutdown hooks must not be treated as a guarantee of saving data in every scenario.

## 7. Shutdown Hooks: Cleanup Work on JVM Exit

A shutdown hook is a thread registered with the JVM to perform work when an orderly shutdown begins. Hooks can be used to flush logs, record final metrics, or instruct application components to close resources.

```java
public class ShutdownHookExample {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("JVM is shutting down");
                flushMetrics();
                closeApplicationResources();
            }, "application-shutdown-hook")
        );

        System.out.println("Application started");
    }

    static void flushMetrics() {
        // Write remaining metrics.
    }

    static void closeApplicationResources() {
        // Close application-level resources.
    }
}
```

### 7.1 Ordering and Concurrency

When shutdown starts, the JVM launches registered hooks. Launch order is not guaranteed; hooks can run concurrently. If two hooks depend on order—for example, one hook needs the database open while another closes the database—the program can encounter a race condition.

If cleanup order matters, create a single coordinating hook that invokes closing steps in an explicit order, or let the application lifecycle manager orchestrate stopping before calling `System.exit`.

### 7.2 Limitations of Shutdown Hooks

- A hook must be created but not yet started (`start()`) before passing it to `addShutdownHook`.
- New hooks cannot be registered once shutdown has already begun; doing so can throw `IllegalStateException`.
- Hooks can run concurrently with other hooks. Do not rely on arbitrary ordering.
- The JVM waits for hooks to finish. A deadlocked or indefinitely waiting hook can hang the shutdown process.
- Hooks are not guaranteed to run on `Runtime.halt`, when the process is forcibly killed, or during severe JVM/machine failures.
- Do not call `System.exit` inside a hook or spawn unbounded chains of work during the shutdown phase.

Hooks suit bounded, process-level cleanup that completes quickly. For resources belonging to a specific request, transaction, or task, close them directly within their owning scope using `try-with-resources` or the corresponding lifecycle API.

## 8. Diagram of Termination Paths

```mermaid
flowchart TD
    A[JVM is running] --> B{Explicit exit requested?}
    B -- No --> C{Any live non-daemon thread?}
    C -- Yes --> A
    C -- No --> D[Initiate orderly shutdown]
    B -- Yes: System.exit or supported signal --> D
    D --> E[Launch shutdown hooks]
    E --> F[Wait for hooks to finish]
    F --> G[JVM completes shutdown]
    B -- Runtime.halt or forced kill --> H[Terminate without running hooks]
```

The diagram illustrates common paths. Whether an OS signal results in an orderly shutdown or forced termination depends on the platform and signal type.

## 9. How to Find Threads Keeping the Process Alive

When an application does not exit after `main` completes, identify which threads are still alive and what they are waiting on.

### 9.1 Capturing a Thread Dump with `jcmd`

Find the JVM PID with OS tools or `jps`, then capture a thread dump:

```bash
jps -lv
jcmd <pid> Thread.print
```

On HotSpot, the thread dump usually displays daemon information in the thread header. Inspect:

- Thread names, such as `pool-1-thread-1`, `scheduler-1`, or application-assigned names.
- Whether the thread is marked `daemon`.
- States: `RUNNABLE`, `WAITING`, `TIMED_WAITING`, or `BLOCKED`.
- Stack traces to see where the thread was created, what loop is running, or what operation it is waiting on.

A `WAITING` worker in a default thread pool can still be non-daemon and keep the JVM alive. Do not assume a thread is harmless just because it consumes no CPU.

### 9.2 Using `jstack`

On JDKs that include `jstack`, capture a dump with:

```bash
jstack -l <pid>
```

Depending on the version and environment, `jcmd <pid> Thread.print` is usually the convenient built-in option. If you cannot attach to the process, check user permissions, container namespaces, PID, and runtime configuration.

### 9.3 Listing Threads from Inside the Application

For temporary diagnostics in code, you can print the name, daemon status, and state of current threads:

```java
Thread.getAllStackTraces().keySet().stream()
    .filter(Thread::isAlive)
    .forEach(thread -> System.out.printf(
        "name=%s daemon=%s state=%s%n",
        thread.getName(),
        thread.isDaemon(),
        thread.getState()
    ));
```

This is a snapshot at the moment of invocation; threads may finish or change state immediately afterward. Use a thread dump when you need full stack traces and lock/wait relationships.

## 10. Practical Scenarios

| Symptom | Common cause | Resolution |
|---|---|---|
| `main` finishes printing but process does not exit | Non-daemon worker still alive. | Take a thread dump, locate live threads, and design an explicit stop condition. |
| Program using a fixed thread pool does not exit | Executor was not shut down; workers are non-daemon by default. | Call `shutdown`, wait with `awaitTermination`, then use `shutdownNow` if needed. |
| Scheduler keeps the application running | Scheduler has a non-daemon worker waiting for the next run. | Call the scheduler's shutdown API when the application stops. |
| Thread stays `WAITING` forever | Waiting on a queue, latch, monitor, or un-signaled condition. | Inspect the stack trace and the signaling thread; add a timeout or cancellation mechanism. |
| Application exits before background task finishes | Task runs on a daemon or virtual thread. | Use `join`, latch, future, or executor lifecycle to await mandatory work. |
| Shutdown hook does not finish | Hook deadlocked, waiting indefinitely on I/O, or depending on an already-closed component. | Minimize work in the hook, set I/O timeouts, and coordinate cleanup in an explicit order. |
| Cleanup did not run after process was killed | Forced termination or JVM crash. | Use durable transactions, safe writes, and startup recovery; do not rely on hooks as the sole guarantee. |

## 11. Application Lifecycle Design Process

A server or worker application should have a proactive stop sequence:

1. Stop accepting new requests or tasks.
2. Tell schedulers and executors to stop accepting new work.
3. Allow in-flight requests to complete within a bounded duration.
4. Cancel or interrupt remaining work when the timeout expires; handler code must cooperate with interrupts.
5. Close connection pools, clients, files, sockets, and native resources in dependency order.
6. Log the shutdown outcome and allow the main coordinating thread to exit.

In applications running under a service manager or container, the platform's graceful shutdown timeout must also be accounted for. If the application takes too long, the environment may send a forced kill signal after the timeout. Shutdown hooks should complete within that time budget.

## 12. Key Points to Remember

- The JVM starts shutdown automatically when all started non-daemon threads finish. A waiting or blocked non-daemon thread still keeps the process alive.
- `main` finishing does not mean the process exits; workers and executors may remain alive.
- Daemon threads do not keep the JVM alive. Do not assign daemons work that must be guaranteed to complete.
- Virtual threads from Java 21 are always daemon; use `join`, futures, or coordination mechanisms to await essential tasks.
- `ExecutorService.shutdown()` stops accepting new tasks without waiting; use `awaitTermination` to wait and `shutdownNow` to request interrupts when needed.
- `System.exit` initiates orderly shutdown; `Runtime.halt` skips shutdown hooks. Forced OS termination can also skip cleanup.
- Shutdown hooks run concurrently without guaranteed ordering and can hang shutdown if they do not terminate.
- When a process does not exit, capture a thread dump and locate live non-daemon threads before arbitrarily changing daemon settings.

To control the JVM lifecycle, control the lifecycle of the threads and executors the application creates: launch intentionally, stop accepting new work, await mandatory work, close resources, and allow the process to exit only once application state is safe.
