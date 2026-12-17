# Identifying Processes That Fail to Exit Due to Lingering Threads or Tasks

## 1. Why Does the Java Process Stay Alive After the Program Finishes Running?

A Java application may finish printing its output and return from the `main` method, yet the process continues to exist. A common cause is that the JVM still has at least one **non-daemon thread** alive. That thread may be executing, waiting for data, locked, sleeping, or sitting in an executor worker thread waiting for new tasks.

The key point is that the JVM does not exit merely because the `main` thread has finished. The JVM begins its natural shutdown process when no live non-daemon threads remain. Daemon threads do not keep the JVM running; they can be stopped when the JVM exits.

Simple example:

```java
public class ProcessDoesNotExit {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            while (true) {
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }, "background-worker");

        worker.start();
        System.out.println("main finished");
    }
}
```

After printing `main finished`, the `background-worker` thread keeps running and is a non-daemon thread by default. Therefore, the JVM stays alive. If the thread is designed to run forever, the process will likewise continue running until the thread is stopped or another shutdown mechanism is triggered.

## 2. JVM Termination Rules

### 2.1. Non-Daemon Threads and Daemon Threads

Java classifies threads into two groups:

- **Non-daemon thread:** a thread that keeps the JVM running. The JVM does not initiate natural shutdown while at least one non-daemon thread remains alive.
- **Daemon thread:** a background thread that does not keep the JVM running. When no non-daemon threads remain, the JVM can enter shutdown even if daemon threads are still working.

The `main` thread is normally non-daemon. A new thread inherits the daemon status of the thread that created it. Thus, a thread created from `main` is typically non-daemon; a thread created from a daemon thread is typically also daemon unless the application changes its status before calling `start()`.

You can check and configure this using the `Thread` API:

```java
Thread worker = new Thread(() -> doBackgroundWork(), "metrics-worker");

worker.setDaemon(true); // Must be called before start().
worker.start();

System.out.println("daemon=" + worker.isDaemon());
```

`setDaemon()` must be called before the thread starts. Calling it after `start()` throws `IllegalThreadStateException`. Daemon threads are still scheduled and executed normally while the JVM is running; the difference is that they do not prevent the JVM from exiting.

**Do not use daemon threads for work that must finish**, such as writing critical data, committing transactions, or flushing content that must be saved. When the JVM shuts down, the application is not guaranteed that daemon threads will have time to finish or release resources cleanly.

### 2.2. What Happens When the `main` Thread Finishes?

```mermaid
flowchart TD
    A[main starts] --> B[Create and run threads]
    B --> C[main finishes]
    C --> D{Any live non-daemon threads?}
    D -->|Yes| E[JVM continues running]
    E --> F[Wait for non-daemon threads to finish]
    F --> D
    D -->|No| G[Initiate shutdown sequence]
    G --> H[Run shutdown hooks]
    H --> I[Complete shutdown and exit process]
```

The JVM begins natural shutdown once non-daemon threads have terminated. Before the process exits normally, the JVM runs registered **shutdown hooks**. These hooks are commonly used to close connections, stop servers, flush logs, or release resources.

A shutdown hook is not a background thread meant to keep the application running forever. Hooks run after the shutdown process has already begun. The JVM waits for hooks to finish during normal shutdown; execution order among multiple hooks is not guaranteed. Therefore, do not let hooks depend on implicit ordering or wait indefinitely for a resource that another hook is supposed to release.

`System.exit(status)` proactively instructs the JVM to begin shutdown and run shutdown hooks. It is not a substitute for managing the lifecycle of executors, servers, or connections in shared libraries. `Runtime.halt(status)` stops the JVM immediately without running shutdown hooks; this is a forced mechanism unsuitable for normal application shutdown flows.

## 3. Common Sources That Keep the Process Alive

### 3.1. An ExecutorService That Was Never Shut Down

This is a very common cause:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorLeak {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        pool.submit(() -> System.out.println("task completed"));
        System.out.println("main finished");
        // Missing pool.shutdown(): workers can keep waiting for tasks.
    }
}
```

`Executors.newFixedThreadPool()` uses non-daemon worker threads by default. After a short task finishes, the worker does not necessarily exit; it can sit waiting in the queue for the next task. If the application does not call `shutdown()` or an equivalent closing mechanism, those workers continue keeping the JVM alive.

Common executors that require lifecycle management:

| Component | Why it can keep the process alive | Action to consider |
|---|---|---|
| `newFixedThreadPool()` | Non-daemon workers wait for new tasks; pool remains open | Call `shutdown()` when no longer accepting work |
| `newSingleThreadExecutor()` | A single worker stays alive to process the queue | Close the executor when the owning component finishes |
| `newCachedThreadPool()` | Idle workers can survive for the keep-alive period before timing out | Shut down explicitly; do not rely on timeouts for lifecycle management |
| `newScheduledThreadPool()` | Workers wait for the next scheduled run or periodic tasks | Cancel schedules appropriately and shut down the scheduler |
| Custom-configured `ThreadPoolExecutor` | ThreadFactory may create non-daemon workers and the pool remains open | Check ThreadFactory, timeouts, and executor state |

An idle pool does not mean a closed pool. A worker's waiting state is normal operation; what must be determined is who owns the pool and when that component must terminate.

### 3.2. Periodic Tasks and Timers

A task scheduled to repeat can keep running after the main work is done:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleAtFixedRate(
        () -> refreshCache(),
        0,
        30,
        TimeUnit.SECONDS
);
```

Schedulers must be shut down when the application or their owning component stops. Otherwise, worker threads can continue waiting for the next execution time.

`java.util.Timer` also creates a background thread. `new Timer()` creates a non-daemon thread; the timer can keep waiting for new schedules even when its queue is temporarily empty. Call `cancel()` to terminate the Timer and discard unrun tasks. The `new Timer(true)` constructor creates a daemon thread, though using daemon does not replace canceling schedules and closing resources properly.

### 3.3. Servers, Clients, and Background Libraries

Some components intentionally keep the process alive to continue serving:

- HTTP servers, socket listeners, or message consumers still accepting connections.
- Clients with background threads for heartbeats, reconnects, or callback handling.
- Drivers, asynchronous logging libraries, or telemetry agents with their own workers.
- A desktop application's GUI event dispatch thread still running.
- Frameworks or containers with lifecycle-managed schedulers, pools, or threads.

In these cases, the process not exiting may be the intended behavior. Identify which component is designed to keep the application active and invoke its proper stop/close API.

### 3.4. Running or Stuck Tasks

A non-daemon thread also keeps the JVM alive if it:

- Runs a loop with no exit condition.
- Waits indefinitely on `wait()`, `join()`, `CountDownLatch.await()`, or a semaphore.
- Is deadlocked waiting for a lock.
- Waits on I/O or a network response without a timeout.
- Executes native code or an external library that has not returned control.
- Ignores interrupts and thus fails to respond to stop requests.

Distinguish **a worker staying alive because the pool was not closed** from **a task genuinely failing to finish**. Both can look identical at the process level, yet the fixes are different.

## 4. How to Close an ExecutorService Properly

`shutdown()` and `shutdownNow()` have different meanings:

- `shutdown()` stops accepting new tasks and allows already submitted tasks to finish.
- `shutdownNow()` requests an immediate stop by sending interrupts to running workers and returns queued tasks that have not started. This is a best-effort request, not a command that forcibly kills threads.
- `awaitTermination()` waits for the executor to terminate within a bounded duration and returns `true` if it has terminated.

Example closing a pool with time bounds:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycle {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            pool.submit(() -> processBatch());
            pool.submit(() -> refreshMetrics());
        } finally {
            pool.shutdown();
            try {
                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                    if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor did not terminate");
                    }
                }
            } catch (InterruptedException e) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

In this example, the application stops accepting new work, waits up to 10 seconds for running tasks, then requests interrupts and waits again. If a task does not respond to interrupts, the executor still may not terminate; the application should log and investigate rather than assuming `shutdownNow()` stopped every thread.

### 4.1. Tasks Must Cooperate When Interrupted

`shutdownNow()` typically uses interrupts to tell a task it should stop. Tasks should:

- Use interruptible APIs such as `sleep`, `wait`, `join`, or interrupt-aware blocking operations.
- Check `Thread.currentThread().isInterrupted()` inside long loops.
- When catching `InterruptedException`, stop work or restore interrupt status if unable to handle it immediately.
- Close sockets, files, and resources inside `finally` or `try-with-resources`.

Example:

```java
public class InterruptibleWorker {
    static void doOneUnitOfWork() throws InterruptedException {
        Thread.sleep(100); // Illustrates a work step that can be interrupted.
    }

    static void releaseResources() {
        // Close resources owned by the worker.
    }

    public static void main(String[] args) {
        Runnable worker = () -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneUnitOfWork();
                }
            } catch (InterruptedException e) {
                // At an interruptible wait point: acknowledge stop request.
                Thread.currentThread().interrupt();
            } finally {
                releaseResources();
            }
        };

        Thread thread = new Thread(worker, "interruptible-worker");
        thread.start();
    }
}
```

In this example, `doOneUnitOfWork()` uses `Thread.sleep()` to illustrate an interruptible operation. For APIs that do not throw `InterruptedException`, check `isInterrupted()` or use that API's own cancellation mechanism. Never silently catch and swallow interrupts, as that can keep workers alive unexpectedly.

### 4.2. Who Is Responsible for Shutdown?

The component that creates an executor is usually its lifecycle owner and must close it. If a library receives an executor from outside, that library generally should not shut down the executor on its own because the executor may be shared with other components. Define clearly:

- Who creates the executor or scheduler?
- Who is allowed to submit tasks?
- Which component is responsible for closing it?
- When the application shuts down, should in-flight tasks finish, be canceled, or be discarded?

Clear ownership design prevents both processes failing to exit and pools closing prematurely while other components still try to submit work.

## 5. Daemon Threads: Using Them for the Right Purpose

Daemon threads suit background work that can be abandoned when the JVM exits, such as certain monitoring activities or rebuildable cache refreshes. They do not suit work that must complete to preserve data integrity.

Example creating a daemon thread:

```java
Thread monitor = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        collectMetrics();
        try {
            Thread.sleep(5_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}, "metrics-monitor");

monitor.setDaemon(true);
monitor.start();
```

If `main` and all other non-daemon threads finish, the JVM can exit even while `metrics-monitor` is sleeping or collecting data. Therefore, ensure losing a background update does not corrupt business state.

Thread factories can also control daemon status. When reading code, do not search only for `new Thread`; inspect `ThreadFactory` implementations, executor-creating libraries, and the actual `isDaemon()` status of workers.

## 6. Virtual Threads and Impact on Process Lifecycle

Starting in Java 21, virtual threads are lightweight threads scheduled by the Java runtime onto platform threads. A key point: **virtual threads are always daemon threads**. They do not keep the JVM running after all non-daemon threads finish.

This can introduce a subtle bug: a program launches a virtual thread to process important work and lets `main` return right away. If no non-daemon threads remain, the JVM may shut down before the virtual thread completes.

Example needing to wait for completion:

```java
public class VirtualThreadLifecycle {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.startVirtualThread(() -> {
            saveImportantResult();
        });

        task.join(); // main waits for the virtual thread to complete.
    }
}
```

`join()` keeps the `main` thread waiting until the task ends. In applications with many tasks, manage them through `Future`, `ExecutorService`, or an appropriate coordination mechanism and await results before leaving the owning scope. Do not rely on virtual threads keeping the JVM alive on their own.

## 7. Reading Thread Dumps to Find Threads Keeping the JVM Alive

When a process fails to exit, a thread dump reveals which Java threads exist, their states, and their stack traces at the time of sampling.

With a JDK supporting `jcmd`:

```bash
jcmd -l
jcmd 24680 Thread.print -l
```

Replace `24680` with the actual PID. You can use `jstack -l 24680` if that tool is included in the installed JDK and compatible with the process.

In a HotSpot thread dump, each thread typically includes a name, state, ID details, and a stack trace. Daemon threads are usually marked `daemon`; exact formatting depends on version and implementation. To inspect in code, you can list Java threads:

```java
public static void printLiveThreads() {
    for (Thread thread : Thread.getAllStackTraces().keySet()) {
        System.out.printf(
                "name=%s daemon=%s state=%s%n",
                thread.getName(),
                thread.isDaemon(),
                thread.getState()
        );
    }
}
```

This is a point-in-time snapshot. Threads can finish or change state immediately after the list is captured.

### 7.1. Common Signs in Stack Traces

| Sign in thread dump | What may be happening | What to verify |
|---|---|---|
| `ThreadPoolExecutor.getTask()` or `LinkedBlockingQueue.take()` | Idle worker waiting for new tasks | Is the executor still open, and who is supposed to shut it down? |
| `ScheduledThreadPoolExecutor$DelayedWorkQueue.take()` | Scheduler waiting for next scheduled run | Are periodic tasks still active? |
| `LockSupport.park()` | Thread is parked, typically waiting for a signal or work | Stack frames above show which pool, lock, or mechanism is waiting |
| `Object.wait()` or `CountDownLatch.await()` | Thread waiting on a condition or signal | Will the condition ever be signaled? Is there a timeout or stop path? |
| `Thread.sleep()` | Thread is sleeping | Is this an infinite loop or an intentional background schedule? |
| `SocketInputStream.read()` or similar I/O API | Thread waiting for data | Are timeouts, socket closure, and request cancellation handled properly? |
| Stack trace stuck at the same frame across multiple dumps | Thread may be hung or waiting long-term | Check deadlocks, locks, I/O, interrupts, and task progress |

A thread in `WAITING` or `TIMED_WAITING` is not automatically a bug. Idle pool workers normally wait on a queue; if the pool stays open and workers are non-daemon, that waiting state itself keeps the process alive.

### 7.2. Capturing Multiple Thread Dumps for Comparison

A single dump shows where a thread is at one instant, not always whether it is making progress. When suspecting a hung task, take several thread dumps spaced briefly apart and compare them:

1. Which threads still appear?
2. Do stack traces change, or are they frozen at the exact same call?
3. Is the thread normally waiting on a queue or waiting on a condition that is never satisfied?
4. Is there a lock cycle forming a deadlock?
5. Is the thread a worker of an executor, scheduler, timer, or background library?

If a dump reports a deadlock, trace the locks and lock-holding threads. If there is no deadlock yet workers keep waiting on a queue, inspect the executor lifecycle. If a thread is stuck in I/O, inspect timeouts and connection-closing mechanisms.

## 8. Combining JFR and Lifecycle Logs

Java Flight Recorder (JFR) can supplement timeline information such as thread start/end, CPU samples, parks, monitor contention, and runtime events. JFR is especially useful when tracing where a worker was created, how long it ran, or which mechanism it frequently waits on. Available events and granularity depend on JDK version, recording configuration, and implementation.

On HotSpot builds supporting JFR, start a short recording with `jcmd`:

```bash
jcmd 24680 JFR.start name=process-exit-check settings=profile duration=60s filename=process-exit-check.jfr
```

Substitute the PID and file path for your actual environment. Open the `.jfr` file with Java Mission Control or a compatible tool to inspect thread events. JFR does not replace thread dumps: dumps provide current stack snapshots, while recordings show activity over a time span.

Applications can also emit logs at the creation and closure of long-lived components:

- Executor/scheduler name and creation site.
- ThreadFactory and worker names.
- Timestamp when `shutdown()` or `shutdownNow()` is called.
- Running task count, queued task count, and `awaitTermination()` outcome.
- Server/client start and stop timestamps.

Do not log sensitive task payloads or credentials in diagnostic logs. The goal is to identify thread ownership and lifecycle state.

## 9. Shutdown Hooks and Orderly Application Closure

Server applications typically have multiple components to close in order: stop accepting new requests, drain in-flight requests, stop schedulers, shut down executors, close client/database connection pools, and finally flush logs.

Example registering an application-level hook:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("Stopping application...");
    httpServer.stop(5);
    workerPool.shutdown();
    closeDatabasePool();
}, "application-shutdown"));
```

This illustrates the integration point; the `stop`, `shutdown`, and `close` calls must be implemented against the actual server and pool APIs. Hooks should have wait deadlines, error handling when closing each component, and no dependence on the ordering of other hooks.

A sound design defines explicit `close()` or `stop()` methods on components that own threads. An application-level shutdown hook simply calls those lifecycle methods as a final safety net. Do not use hooks as the sole place managing normal application state.

## 10. Workflow to Investigate a Process That Fails to Exit

When a Java process stays alive after main work finishes, proceed in order:

1. **Verify PID and timestamp:** confirm the living process is the application under investigation rather than another Java process.
2. **Take a thread dump:** use `jcmd PID Thread.print -l` or `jstack -l PID`.
3. **Locate non-daemon threads:** distinguish threads marked daemon from live non-daemon user threads; confirm via `Thread.isDaemon()` where possible.
4. **Group by name and stack:** look for worker pools, schedulers, timers, server listeners, logging, telemetry, or application tasks.
5. **Determine states:** separate RUNNABLE, BLOCKED, WAITING, TIMED_WAITING, and threads in native/I/O calls.
6. **Find the owner:** trace back to the component creating the thread or executor; locate its `shutdown`, `cancel`, `stop`, or `close` API.
7. **Check progress:** capture additional dumps or use JFR to see whether tasks are progressing, legitimately waiting, or stuck.
8. **Fix lifecycle management:** stop accepting new work, finish or cancel tasks per policy, shut down executors, and await termination within explicit bounds.
9. **Verify:** re-run the scenario, inspect thread dumps after shutdown, and confirm the process exits promptly.

Do not simply switch all workers to daemon to make the process exit. That can mask resource-ownership bugs and lose in-flight work when the JVM terminates.

## 11. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| When `main` ends, the JVM must exit | The JVM keeps running while non-daemon threads remain |
| A thread in `WAITING` is definitely hung | Idle workers can legitimately wait on a queue; inspect the stack and owner |
| Once executor tasks finish, the executor closes automatically | Workers may keep waiting for new tasks until the executor is shut down or workers time out per config |
| `shutdownNow()` kills all workers immediately | It sends interrupts and requests stopping; tasks must cooperate, and some operations may not respond |
| Marking every thread daemon is the right fix | Daemons do not keep the JVM alive, but critical work may be cut off mid-flight |
| Shutdown hooks keep the application running | Hooks run only once shutdown has started; hooks must finish closing resources |
| Virtual threads keep the JVM alive like platform threads | Virtual threads are always daemon; tasks must be awaited or managed explicitly |
| `System.exit()` replaces shutting down executors | Exit starts JVM-wide shutdown; orderly lifecycle management and resource closing are still needed |

## 12. Knowledge Check

1. Why does the JVM not exit immediately when the `main` method returns?
2. How do daemon threads differ from non-daemon threads? How does a new thread inherit daemon status?
3. Why can a fixed thread pool keep the JVM alive even when no tasks are currently running?
4. Distinguish `shutdown()`, `shutdownNow()`, and `awaitTermination()`.
5. Why is interrupt a cooperative request mechanism rather than a forced thread-termination command?
6. How can a `ScheduledExecutorService` or `Timer` keep a process alive?
7. What impact do virtual threads have on JVM termination rules starting in Java 21?
8. When a thread dump shows workers in `LinkedBlockingQueue.take()`, what should you check?
9. Why take multiple thread dumps when suspecting a hung task?
10. What work should shutdown hooks handle, and what are their limitations?

## 13. Key Takeaways

The JVM terminates naturally when no live non-daemon threads remain. Thus, a process persisting after `main` finishes is usually caused by an unclosed executor, periodic task, timer, server/client thread, or a waiting or stuck task. Use thread dumps to identify threads and stacks, use JFR when timeline context is needed, and trace back to the owning component to close it properly. Daemon threads and virtual threads do not keep the JVM alive, but should not be used to hide unmanaged resource lifecycles.
