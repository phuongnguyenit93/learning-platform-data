# Daemon Threads, Non-Daemon Threads, and Process Termination

## Objectives

A Java application may finish its work on the `main` thread while the process still does not exit. The cause is often remaining non-daemon threads that are running, waiting on a queue, holding sockets, or sitting inside an unclosed thread pool. Conversely, a background task running on a daemon thread can be cut short when the JVM begins exiting, even if the task has not finished.

Understanding daemon vs. non-daemon properly is part of platform thread management and thread budgeting. Daemon status affects the JVM termination condition; it does not manage resources by itself, does not replace shutdown, and does not make a thread consume less CPU or memory.

After this lesson, learners can:

- Distinguish daemon and non-daemon platform threads.
- Explain the condition under which the JVM begins shutdown when non-daemon threads finish.
- Set daemon status at the right time and understand inheritance from the creating thread.
- Identify thread pools or workers keeping a process alive.
- Design graceful shutdown for executors and background tasks.
- Use shutdown hooks within appropriate scope and understand their limits.
- Investigate non-exiting processes using thread dumps and thread metrics.

## 1. Platform Threads and Daemon Status

A platform thread is a Java thread mapped to a thread scheduled by the operating system. It has its own stack and execution state. On the JVM, every `Thread` has a daemon property:

- **Non-daemon thread:** a normal thread. The JVM must wait for non-daemon threads to terminate before exiting via normal shutdown.
- **Daemon thread:** a background thread that does not keep the JVM alive. When only daemon threads remain running, the JVM can begin shutdown.

The `main` thread of a typical application is non-daemon. Threads created by applications or libraries may be daemon or non-daemon depending on the creating thread, `ThreadFactory`, and specific configuration.

### Daemon Does Not Mean Low Priority

Daemon status does not grant a thread less CPU, shrink its stack size, or automatically limit its resource usage. A daemon thread running an infinite CPU loop can consume CPU just like any other thread while the JVM remains active.

Daemon only governs whether the JVM waits for the thread before terminating. Therefore, do not use daemon status as a CPU or memory optimization.

### JVM Termination Condition Diagram

~~~text
JVM running
    |
    v
At least one non-daemon thread left?
    |
    +-- Yes --> JVM keeps running
    |
    +-- No  --> Start shutdown sequence
                    |
                    v
              Run shutdown hooks
                    |
                    v
              Complete shutdown
~~~

This diagram shows the normal exit path when no explicit shutdown request occurs. `System.exit()` or an external shutdown signal from the environment can initiate shutdown even while non-daemon threads remain.

## 2. When Does the JVM Terminate?

By the standard rule, the JVM keeps running as long as at least one non-daemon thread is active. Once all non-daemon threads have terminated, the JVM begins shutdown. Remaining daemon threads do not prevent this process.

Example:

~~~java
public class NonDaemonExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(5000);
                System.out.println("Worker completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "important-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main completed");
    }
}
~~~

When `main` finishes, `important-worker` is still non-daemon and running. Thus, the JVM stays alive until the worker completes or another shutdown mechanism is triggered.

If a worker hangs indefinitely, the process can also stay alive indefinitely. `Thread.join()` can be used for one thread to wait on another to finish, though `join` neither alters daemon status nor stops the thread on its own.

### Daemon Threads Do Not Keep the JVM Alive

Example:

~~~java
public class DaemonExample {
    public static void main(String[] args) {
        Thread background = new Thread(() -> {
            while (true) {
                doBackgroundWork();
            }
        }, "best-effort-background");

        background.setDaemon(true);
        background.start();

        System.out.println("main completed");
    }

    private static void doBackgroundWork() {
        // Illustrative background work.
    }
}
~~~

After `main` finishes, if no other non-daemon threads remain, the JVM can begin shutdown without waiting for the daemon loop to complete. You cannot rely on a daemon thread running for any guaranteed extra duration.

When the JVM exits, daemon threads can be stopped abruptly. There is no guarantee that `finally` blocks of running tasks will execute or in-flight writes will flush completely. Therefore, daemon fits background work that can be abandoned and recreated, such as certain best-effort monitoring tasks. It is unsuitable for transactions, critical data writes, or tasks that must complete.

## 3. Setting Daemon Status at the Right Time

You can inspect status with `isDaemon()` and configure it with `setDaemon(boolean)`:

~~~java
Thread worker = new Thread(task, "report-worker");
worker.setDaemon(false);
System.out.println(worker.isDaemon());
worker.start();
~~~

`setDaemon()` must be called before `start()`. Calling it after the thread has started causes the JVM to throw `IllegalThreadStateException`.

### Daemon Status Is Inherited

When creating a new platform thread, its default daemon status is inherited from the thread creating it. Consequently:

- A thread created from a non-daemon thread defaults to non-daemon.
- A thread created from a daemon thread defaults to daemon.
- Applications can override the default using `setDaemon()` before calling `start()`.

Inheritance can unintentionally make a new thread a daemon if it is spawned inside a daemon worker. For important threads, set the status explicitly or use a `ThreadFactory` with a deterministic policy.

### Do Not Use Daemon Status as a Lifecycle Contract

A library may create internal threads with different daemon statuses across versions or configurations. Do not assume all library-created threads are daemon. When investigating a non-exiting process, inspect actual live threads via thread dumps or `ThreadMXBean`.

## 4. `ThreadFactory` and Worker Daemon Policies

`ThreadFactory` controls how an executor creates threads. Name, daemon status, and uncaught exception handler can be configured in one place:

~~~java
ThreadFactory workerFactory = task -> {
    Thread thread = new Thread(task, "image-worker");
    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) -> {
        System.err.println(
            "Uncaught failure in " + t.getName() + ": " + error
        );
    });
    return thread;
};
~~~

In real applications, include an index or pool identifier in thread names to make thread dumps easier to read, such as `image-worker-1`, `image-worker-2`. Avoid sharing one name across multiple worker types because it becomes harder to trace what keeps the process alive.

### `Executors` Defaults

Common factories such as `Executors.newFixedThreadPool()` and `Executors.newSingleThreadExecutor()` use the JDK's default thread factory. Threads created by `Executors.defaultThreadFactory()` are non-daemon with normal priority.

That means an un-shutdown executor can keep the JVM alive even after the application finishes `main`. With fixed thread pools, core workers normally stay alive until the executor is shut down.

Some pools have idle timeouts, but timeouts do not replace closing the executor. Do not rely on waiting for workers to expire naturally to exit a process on time.

### Daemon `ThreadFactory` for Best-Effort Tasks

The example below creates daemon workers:

~~~java
ThreadFactory daemonFactory = task -> {
    Thread thread = new Thread(task, "telemetry-worker");
    thread.setDaemon(true);
    return thread;
};
~~~

Use this policy only when tasks can be interrupted without losing critical data or breaking consistency. If telemetry must be flushed before process exit, provide an explicit flush/shutdown step with a bounded wait.

## 5. `ExecutorService` Can Keep the JVM Alive

An executor manages one or more worker threads. Creating an executor does not mean it terminates automatically when no tasks remain. Workers can keep waiting on a queue and hold the JVM alive if they are non-daemon.

Example:

~~~java
ExecutorService executor =
    Executors.newFixedThreadPool(4);

executor.submit(() -> processOrder());

// Without calling shutdown(), workers may stay alive.
~~~

In this example, `main` can finish while pool workers keep waiting for new tasks. This is a common reason CLI programs or test suites fail to exit.

### Two Different Shutdown Methods

| Method | Behavior |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; already-submitted tasks are allowed to finish |
| `shutdownNow()` | Requests immediate stop by interrupting workers and returns queued unstarted tasks |

`shutdownNow()` is a best-effort request. It does not forcibly kill a running thread if the task ignores interrupts or is blocked in an uninterruptible operation.

### Bounded Graceful Shutdown

A common sequence:

1. Call `shutdown()` to stop accepting new tasks.
2. Wait via `awaitTermination()` for a defined duration.
3. If the timeout expires, call `shutdownNow()` to request cancellation of remaining tasks.
4. Wait briefly for workers to respond to interrupts.
5. If threads still do not stop, log the state and investigate uncooperative tasks.

Example:

~~~java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> notStarted = executor.shutdownNow();
            System.err.println(
                "Tasks not started: " + notStarted.size()
            );

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

The 30- and 10-second deadlines are examples only. Choose deadlines based on SLAs and the maximum time the application can spend shutting down.

### Tasks Must Cooperate with Interrupts

Long-running code should check interrupts or use interrupt-responsive APIs:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WorkItem item = queue.take();
    process(item);
}
~~~

`queue.take()` can throw `InterruptedException`; real code must handle it per the worker's stop policy and restore the interrupt when appropriate. Never swallow `InterruptedException` and keep looping as if nothing happened.

If a task writes data or processes transactions, define safe stopping points, rollbacks, or commits according to the business contract. Interruption alone does not guarantee resources were closed properly.

## 6. Shutdown Hooks and JVM Exit

Applications can register a shutdown hook to perform cleanup when the JVM starts shutting down:

~~~java
Thread hook = new Thread(() -> {
    stopAcceptingRequests();
    shutdownWorkers();
}, "application-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

A shutdown hook is a thread started by the JVM during the shutdown sequence. Registered hooks start in an unspecified order and can run concurrently. Therefore, do not design a hook to depend on another hook's execution order.

### When Do Shutdown Hooks Run?

Shutdown hooks are typically invoked when:

- All non-daemon threads finish and the JVM begins normal shutdown.
- The application calls `System.exit()` or `Runtime.exit()`.
- The JVM receives a termination signal handled via the shutdown sequence, such as `SIGTERM` on Unix-like environments.

Exact behavior depends on the OS and how the JVM is stopped. Forceful signals like `SIGKILL` (`kill -9`) give the JVM no opportunity to run shutdown hooks.

### Limitations of Shutdown Hooks

- No ordering guarantee across multiple hooks.
- Hooks can run concurrently and contend for resources.
- The JVM waits for hooks to finish; a hung hook delays shutdown.
- No guarantee hooks run if the process is forcibly killed or the machine loses power.
- Do not rely on hooks as the sole mechanism protecting critical data.

Keep hooks short, bounded by timeouts, and safe against repeated execution by design. Avoid depending on already-closed services, avoid deadlocks, and never call `System.exit()` inside a hook.

### Shutdown Hooks Do Not Replace Lifecycle Cleanup

Files, sockets, transactions, buffers, and subscriptions should be closed right at their owners as soon as work ends. Shutdown hooks are only a final process-level cleanup layer, useful for stopping servers, rejecting new requests, and asking executors to finish.

Do not hold onto all resources until JVM shutdown just because a hook exists. In long-running applications, resources would remain held for the entire uptime.

## 7. Distinguishing `shutdown`, `exit`, and `halt`

| Mechanism | Meaning |
| --- | --- |
| All non-daemon threads terminate | JVM begins normal shutdown |
| `System.exit(status)` | Requests JVM to start shutdown sequence with exit status |
| `Runtime.getRuntime().exit(status)` | Equivalent to `Runtime` exit mechanism |
| `Runtime.getRuntime().halt(status)` | Stops JVM immediately, skipping shutdown hooks and normal cleanup |
| `SIGTERM` or handleable stop signal | JVM typically begins shutdown sequence |
| `SIGKILL` / `kill -9` | OS terminates process forcibly; hooks do not run |

`System.exit()` does not simply end the calling thread. It initiates shutdown for the entire JVM. Shutdown hooks get a chance to run before the JVM stops completely.

`Runtime.halt()` bypasses shutdown hooks. Use it only in special situations requiring immediate termination where skipping cleanup is acceptable.

In containers, orchestrators typically send a stop signal and wait for a grace period before forceful kill. Applications must stop accepting requests, drain tasks, and close resources within the granted window. If hooks or shutdown sequences exceed the grace period, the process may be killed before cleanup completes.

## 8. How Virtual Threads Differ from Platform Threads on Daemon Status

Virtual threads are JVM-managed threads scheduled onto a set of platform threads. Per the modern Java specification, virtual threads are always daemon threads. Therefore, virtual threads do not keep the JVM alive once all non-daemon threads have terminated.

This distinction is critical when migrating work from platform threads to virtual threads. A task may be running on a virtual thread while the JVM still begins shutdown if no non-daemon thread or orchestration mechanism keeps the application alive.

Example on JDK 21+:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> performTask());
}
~~~

The `ExecutorService` in this example closes upon exiting `try-with-resources`; closing waits for submitted tasks to finish per the executor's contract. This pattern requires a JDK supporting virtual threads and `AutoCloseable` `ExecutorService`, such as JDK 21.

Do not rely on virtual thread daemon status to manage completion. Join, wait on futures, close the executor, or use structured concurrency appropriate to your JDK version.

## 9. Daemon Threads Still Consume Resource Budgets

Daemon threads still require stacks, management structures, and CPU time when running. Too many daemon threads can still:

- Increase native memory from thread stacks.
- Increase scheduling and context-switching costs.
- Create contention on locks or shared resources.
- Increase the number of threads needing monitoring and investigation.
- Strain OS or container thread/process limits.

Therefore, thread budgets must count both daemon and non-daemon threads. Daemon status is not a substitute for concurrency limits or thread pools.

### Components of a Thread Budget

When budgeting platform threads, consider:

- Server, acceptor, and event-loop threads.
- Worker pools for requests or background tasks.
- Schedulers and timers.
- Client, database driver, and library threads.
- GC, JIT compiler, and internal JVM threads.
- Threads created by JNI or native libraries, if any.

Each platform thread may need a native stack. `-Xss` adjusts Java stack size for platform threads per JVM implementation, though setting it too low risks `StackOverflowError` and setting it too high inflates native budgets with thread count.

### Set Bounds Instead of Unbounded Thread Creation

Avoid spawning a new platform thread per request if load can grow without bounds. Use executors with bounded workers and queues, or appropriate concurrency mechanisms. Set queue capacities, timeouts, rejection policies, and backpressure so the system does not accumulate unbounded work.

A thread pool with too few workers can cause queues to grow and latency to rise; too many workers can inflate CPU contention, native memory, and context switching. Measure throughput, latency, CPU, thread count, and queue depth when tuning.

## 10. Diagnosing a Non-Exiting Process

If an application has logged completion yet the process remains alive, inspect surviving threads rather than guessing the JVM is hung.

### Thread Dumps via `jcmd`

List JVMs:

~~~bash
jcmd -l
~~~

Print a thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Or use `jstack` where available in the JDK:

~~~bash
jstack <pid>
~~~

Thread dumps display thread names, daemon status, state, and stack traces. Look for application threads named like `pool-*`, `worker-*`, `scheduler-*`, `Timer-*`, or library-created names.

### Reading Thread States

| State | Common meaning | Investigation question |
| --- | --- | --- |
| RUNNABLE | May be executing or ready to run | Is there a CPU loop or long-running native call? |
| BLOCKED | Waiting for a monitor lock | Which thread holds the lock and is the critical section too long? |
| WAITING | Waiting indefinitely on a condition | Is a worker waiting on a queue or latch without being woken? |
| TIMED_WAITING | Waiting with a timeout | Is a timer, sleep, or pool worker waiting? |
| TERMINATED | Thread has terminated | No longer keeping the process alive |

State alone does not indicate whether a thread is daemon or non-daemon. Check the daemon flag in the thread dump or query `ThreadMXBean`.

### Monitoring with `ThreadMXBean`

The Java Management API provides thread counts:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean =
    ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("started=" + bean.getTotalStartedThreadCount());
~~~

These metrics track current threads, daemon threads, peak threads, and cumulative started threads. They do not replace thread dumps because they do not show the stacks of threads keeping the process alive.

### Procedure to Find Threads Holding the JVM

1. Confirm the process remains alive after the application reports completion.
2. Take a thread dump and locate surviving application or library threads.
3. Check daemon status and stack traces.
4. If a thread belongs to an executor, locate where it was created and verify `shutdown()`.
5. If waiting on a queue or latch, locate the stop condition and wakeup mechanism.
6. If looping indefinitely, inspect interrupt handling and cancellation.
7. If belonging to a server/client, invoke lifecycle stop/close properly.
8. Re-measure shutdown time and confirm the process exits within the deadline.

Do not immediately kill the process when live threads remain. First verify whether threads are doing valid work, hung, or missing shutdown.

## 11. Designing Shutdown for Server Applications

A server typically has multiple long-lived components: socket listeners, acceptors, worker pools, schedulers, client pools, and background consumers. Shutdown must happen in order so no new work is accepted while underlying components are already closed.

A general sequence:

~~~text
Receive stop signal
       |
       v
Stop accepting new requests
       |
       v
Drain running requests/tasks
       |
       v
Close schedulers and background producers
       |
       v
Shut down worker executors
       |
       v
Close connections, sockets, and underlying resources
       |
       v
JVM exits
~~~

Actual ordering depends on producer/consumer relationships. For example, producers must stop before draining consumer queues; closing consumers too early lets producers keep sending tasks to stopped components.

### Bounded Shutdown Hook Example

~~~java
Thread hook = new Thread(() -> {
    server.stopAcceptingRequests();
    shutdownExecutor(requestWorkers);
    shutdownExecutor(backgroundWorkers);
    closeConnections();
}, "server-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

`server`, `shutdownExecutor`, and `closeConnections` are application abstractions. Ensure:

- Hooks do not depend on the execution order of other hooks.
- Each step has a timeout or deadline.
- Cleanup continues for remaining resources if one step fails.
- Interrupted tasks can stop cooperatively.
- Total duration fits within the deployment platform's grace period.
- Logs capture enough context without leaking sensitive data.

### Do Not Let a Hook Wait on Itself

A hook must not wait indefinitely for an executor or service that can only terminate via another hook. Because hooks run concurrently in an undefined order, dependencies between them can deadlock or time out. Coordinate shutdown centrally within a single lifecycle owner whenever possible.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Marking critical workers as daemon | JVM can exit before work finishes | Use non-daemon and manage shutdown |
| Assuming daemon threads use less CPU | Threads can still saturate CPU | Bound concurrency and measure CPU |
| Forgetting to shut down executors | Non-daemon workers keep process alive | Call `shutdown` and `awaitTermination` |
| Treating `shutdownNow` as a forced kill | Tasks ignoring interrupts keep running | Design cooperative cancellation and deadlines |
| Calling `setDaemon` after `start` | `IllegalThreadStateException` | Set daemon status before `start` |
| Unaware daemon status is inherited | New threads get unexpected daemon status | Set explicitly in `ThreadFactory` |
| Using daemon for critical data writes | Tasks may abort on JVM exit | Flush and wait for completion in lifecycle |
| Using shutdown hooks as sole cleanup | No cleanup on `SIGKILL` or power loss | Close resources immediately when scope ends |
| Hook depending on another hook's order | Race conditions or deadlocks | Centralize coordination in one owner and avoid hidden dependencies |
| Creating too many platform threads | Increased native memory and scheduling overhead | Thread budgets, bounded executors, and backpressure |
| Not naming threads | Difficult to find threads holding the process | Use `ThreadFactory` with meaningful names |

## 13. Examples of Choosing Daemon vs. Non-Daemon

| Workload | Usually suitable choice | Reason |
| --- | --- | --- |
| Worker processing accepted transactions | Non-daemon | Must complete or shut down in a controlled manner |
| Consumer writing durable data | Non-daemon | Should not lose tasks just because `main` exited |
| Server serving threads | Non-daemon | Must keep server alive until shutdown arrives |
| Best-effort telemetry tasks | Can be daemon | Acceptable to drop on process exit if explicitly accepted |
| Repeatable cache refresh | Depends on lifecycle | Must decide whether the final refresh must be awaited |
| Work required to finish before returning results | Non-daemon or explicitly joined/awaited | Completion must be managed explicitly |
| Virtual threads | Daemon by specification | Callers must wait or manage executors if work must finish |

There is no single daemon/non-daemon choice right for every application. Decide based on durability requirements, completion guarantees, shutdown deadlines, and work ownership.

## 14. Daemon and Process Termination Checklist

- [ ] Identified which threads must keep the JVM alive and which are best-effort.
- [ ] Daemon status is set before calling `start()`.
- [ ] Understood that default daemon status is inherited from the creating thread.
- [ ] Inspected `ThreadFactory` of executors and libraries.
- [ ] Included both daemon and non-daemon threads in the thread budget.
- [ ] Every `ExecutorService` has a clear owner and shutdown lifecycle.
- [ ] Used `shutdown`/`awaitTermination` with appropriate deadlines.
- [ ] Long tasks handle interrupts and have safe stop points.
- [ ] Shutdown hooks are short, bounded, and independent of other hooks' order.
- [ ] Not relying on shutdown hooks for mandatory cleanup when forceful kills can occur.
- [ ] Distinguished `System.exit`, `Runtime.exit`, and `Runtime.halt`.
- [ ] Accounted for grace periods when running in containers/orchestrators.
- [ ] Used thread dumps or `ThreadMXBean` when processes do not exit.
- [ ] Named threads to simplify investigation.
- [ ] Verified processes exit within deadlines and critical data finishes cleanly.

Daemon threads do not keep the JVM alive, whereas non-daemon threads keep the process running until they terminate or shutdown is explicitly requested. The daemon decision must be based on work completion requirements; releasing executors, sockets, buffers, and other resources still requires separate lifecycle cleanup. Thread dumps, `ThreadMXBean`, and deadline-bounded shutdown help pinpoint components holding a process open and terminate applications in a controlled manner.
