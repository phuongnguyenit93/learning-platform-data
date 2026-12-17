# Daemon Threads and Their Impact on Process Termination Time

A Java program can create background threads to write logs, refresh caches, monitor metrics, or perform auxiliary work. When the main thread completes, the application may keep running because other threads are still active. However, if the remaining thread is a daemon thread, it does not keep the JVM alive. Once no non-daemon threads remain and the JVM begins shutdown, daemon threads are not guaranteed time to finish their work.

This rule directly affects when a process exits, final data writes, resource release, and background task design. Choosing daemon versus non-daemon is therefore an application lifecycle decision, not merely a property set on a `Thread`.

This lesson belongs to the **Java Threads** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management. Learners practice reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

After this lesson, you will be able to:

- Distinguish between daemon threads and non-daemon threads.
- Explain the condition that causes the JVM to start shutting down when threads finish.
- Predict whether an application will keep running after `main()` returns.
- Configure daemon status at the right time and understand inheritance rules from the creating thread.
- Distinguish daemon status from thread priority, state, and scheduling mechanisms.
- Explain the role and limitations of shutdown hooks.
- Manage lifecycles for `ExecutorService`, scheduled tasks, and virtual threads.
- Design a graceful shutdown workflow to finish critical work.
- Diagnose processes that fail to exit or exit before background tasks complete.

## 1. What Is a Daemon Thread?

In Java, every thread has a daemon property. A thread can be:

- **Non-daemon thread:** an ordinary thread; while active, it keeps the JVM running.
- **Daemon thread:** a background thread; its existence does not prevent the JVM from starting shutdown once all non-daemon threads have terminated.

The `main` thread of a typical application is non-daemon. Threads created from `main` normally inherit the daemon status of the creating thread unless the program resets the property before `start()`.

Daemon threads suit background tasks that can be abandoned when the application exits, such as a best-effort monitoring task. They are unsuitable for work that must guarantee completion such as committing transactions, writing critical data, or closing resources in a mandatory sequence.

### Daemon does not mean low-priority thread

Daemon status only helps decide whether the JVM must stay alive for that thread. It does not automatically:

- Make the thread run slower.
- Lower thread priority.
- Limit CPU or memory.
- Prevent the thread from accessing shared objects.
- Guarantee the thread stops immediately when `main()` finishes.
- Provide safe stopping or automatic cleanup mechanisms.

Thread priority is a separate attribute, and how the OS/JVM handles priority is platform-dependent. Do not use daemon status to control scheduling.

## 2. Conditions for the JVM to Keep Running

A typical JVM continues running as long as at least one non-daemon thread has not terminated. When all non-daemon threads have terminated, the JVM begins a natural shutdown process.

Besides natural termination, shutdown can also be initiated via APIs such as `System.exit()` or `Runtime.exit()`, or by termination signals handled by the JVM per platform.

### Case where `main()` ends while a worker is still alive

~~~java
public class ProcessLifetime {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(5_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        worker.start();
        System.out.println("main finished");
    }
}
~~~

By default, `worker` inherits `main`'s daemon status. Because `main` is non-daemon, `worker` in this example is also non-daemon. After `main()` returns, the JVM must keep running until `worker` terminates.

If `worker` is set to daemon before `start()`:

~~~java
worker.setDaemon(true);
worker.start();
~~~

then `worker` does not keep the JVM alive. Once `main()` ends and no other non-daemon threads remain, the JVM can enter shutdown before `worker` finishes sleeping. The line `Worker finished` may never appear.

Do not rely on timing to claim a daemon thread definitely stops right after the last line of `main()`. The JVM initiates shutdown when the liveness condition is met; shutdown hooks can still run before the JVM finishes halting.

### Simple decision table

| Active threads | Is the JVM kept alive by those threads? |
|---|---|
| One non-daemon thread | Yes |
| Multiple non-daemon threads | Yes |
| Only daemon threads | No |
| No threads left | JVM can complete shutdown |
| `System.exit()` called | Shutdown is initiated even if non-daemon threads are still running |
| `Runtime.halt()` called | JVM stops immediately, skipping shutdown hooks |

This rule governs JVM liveness. A process can still terminate due to fatal errors, OS signals, or external termination mechanisms.

## 3. Configuring Daemon Status

Java provides two primary methods:

~~~java
thread.setDaemon(true);
boolean daemon = thread.isDaemon();
~~~

`setDaemon(true)` marks the thread as daemon; `setDaemon(false)` marks it as non-daemon.

### Must be set before `start()`

~~~java
Thread worker = new Thread(() -> doBackgroundWork());

worker.setDaemon(true);
worker.start();
~~~

Daemon status cannot be changed after a thread has started. Calling `setDaemon()` on an already started thread throws `IllegalThreadStateException`.

~~~java
Thread worker = new Thread(() -> doWork());
worker.start();

worker.setDaemon(true); // IllegalThreadStateException
~~~

Decide daemon status at thread creation time, before handing the thread over to other components.

### Daemon status is inherited

A new thread inherits the daemon status of the thread creating it by default.

~~~java
Thread parent = new Thread(() -> {
    Thread child = new Thread(() -> doChildWork());

    System.out.println(child.isDaemon());
});

parent.setDaemon(true);
parent.start();
~~~

In this example, `child` is daemon by default because `parent` is daemon.

Inheritance helps threads created inside a work group share the same lifecycle policy. However, the application can still set the child's daemon status explicitly before `start()`.

### Checking daemon status

~~~java
Thread current = Thread.currentThread();

System.out.println("name = " + current.getName());
System.out.println("daemon = " + current.isDaemon());
System.out.println("state = " + current.getState());
~~~

To understand process liveness, inspect daemon status alongside thread state and lifecycle. A `RUNNABLE` daemon thread still does not keep the JVM alive; a `WAITING` non-daemon thread can keep the JVM alive indefinitely.

## 4. Lifecycle of Daemon Threads and Non-Daemon Threads

Daemon and non-daemon threads share the same `Thread` lifecycle. Daemon status does not introduce a new execution state.

Java states include `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED`.

~~~text
       new Thread()
             |
             v
            NEW
             |
       setDaemon() (if needed)
             |
           start()
             |
             v
          RUNNABLE
          /   |   \
         v    v    v
      BLOCKED WAITING TIMED_WAITING
          \    |    /
           \   |   /
            RUNNABLE
                |
           run() finishes
                |
                v
           TERMINATED
~~~

Both daemon and non-daemon threads can block, wait for locks, sleep, wait on I/O, or finish normally. The difference lies in whether the thread prevents JVM shutdown.

### Daemon threads can still hold locks

A daemon thread can hold monitors, mutate shared objects, or perform I/O. If it fails to terminate properly, other threads can still be affected while the JVM remains running.

Daemon status does not replace synchronization, timeouts, cancellation, or resource management.

## 5. Examples Comparing Daemon and Non-Daemon

You can run two separate programs to observe JVM exit timing.

### Example A: non-daemon worker keeps the JVM alive

~~~java
public class NonDaemonExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(3_000);
                System.out.println("non-daemon task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "important-worker");

        worker.setDaemon(false);
        worker.start();

        System.out.println("main returned");
    }
}
~~~

After `main()` returns, `worker` remains non-daemon. The JVM continues running so `worker` can finish and print its message.

### Example B: daemon worker does not keep the JVM alive

~~~java
public class DaemonExample {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(3_000);
                System.out.println("daemon task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "best-effort-worker");

        worker.setDaemon(true);
        worker.start();

        System.out.println("main returned");
    }
}
~~~

Once `main()` finishes and no other non-daemon threads remain, the JVM begins shutdown. The worker may not wake up in time to print the message.

Observed output depends on when the worker is scheduled and how quickly the program exits. The key point is that the application has no guarantee the worker completes.

### Waiting explicitly if `main` needs a daemon task to finish

If a task must complete before the program exits, use `join()`, `Future.get()`, `CountDownLatch`, or an appropriate task management mechanism.

~~~java
Thread worker = new Thread(() -> generateReport());
worker.setDaemon(true);
worker.start();

worker.join();
System.out.println("report completed");
~~~

Here `main` waits for `worker`. While joining, `main` is non-daemon so the JVM remains alive. Marking `worker` as daemon does not disable `join()`.

However, if the task is mandatory work, it is usually better to use explicit lifecycle management instead of choosing daemon and then manually keeping the JVM alive.

## 6. Suitable and Unsuitable Work for Daemon Threads

Daemon threads suit work that can be interrupted mid-flight without corrupting data correctness or transactions.

| Task type | Typically suitable choice | Reason |
|---|---|---|
| Best-effort metrics collection | Controlled daemon | Acceptable to skip the final collection when JVM stops |
| Internal state monitoring without critical writes | Daemon may be suitable | No need to keep process alive solely for auxiliary task |
| Guaranteed audit log writing | Non-daemon or managed executor | Must flush and finish before shutdown |
| Committing transactions | Non-daemon or transaction lifecycle workflow | Must not be abandoned arbitrarily |
| Writing critical output files | Non-daemon or explicit lifecycle management | Must close streams and confirm completion |
| Handling incoming requests | Managed via server/executor lifecycle | Must drain or reject requests on shutdown |
| Rerunnable cache refresh | Daemon may be suitable | Data can be refreshed on next run |
| Periodic task with mandatory state | Managed scheduler and controlled shutdown | Must handle in-flight runs and schedule state |

There is no rule that every background task must be a daemon. Decide based on completion requirements, data durability, and application shutdown procedures.

### Example: best-effort metrics

~~~java
Thread metricsReporter = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        reportMetrics();

        try {
            Thread.sleep(10_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}, "metrics-reporter");

metricsReporter.setDaemon(true);
metricsReporter.start();
~~~

If the JVM terminates, skipping one final metrics send may be acceptable. Even so, the task should still handle interruption and bound outbound call durations.

### Example: writing critical data

Do not rely on a daemon thread to write data that must be guaranteed:

~~~java
Thread writer = new Thread(() -> {
    writeFinalReport();
}, "report-writer");

writer.setDaemon(true);
writer.start();
~~~

If `main()` exits immediately, the JVM may shut down before `writeFinalReport()` completes. Use a managed executor, await `Future` or `join()`, and close resources explicitly.

## 7. What Is a Shutdown Hook?

A shutdown hook is a registered thread that the JVM executes when the shutdown sequence begins. Hooks are commonly used for bounded cleanup such as:

- Stopping acceptance of new work.
- Requesting executor shutdown.
- Flushing buffers and closing resources.
- Recording final status.
- Releasing application resources.

Register a hook via `Runtime`:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("JVM shutdown started");
    closeApplicationResources();
}, "application-shutdown"));
~~~

Hooks must not be started prior to registration. The JVM starts shutdown hooks when the shutdown sequence initiates.

### When are shutdown hooks invoked?

Shutdown hooks typically run when:

- The program terminates naturally because all non-daemon threads finished.
- The application calls `System.exit()` or `Runtime.exit()`.
- The JVM receives certain termination signals handled as shutdown per platform.

Shutdown hooks are not guaranteed to run under every way a process stops. Examples:

- `Runtime.halt()` stops the JVM without running hooks.
- `SIGKILL` on Unix-like systems gives the process no chance to run cleanup.
- Power loss, kernel crash, or forcible process termination can bypass hooks.
- Fatal process errors can prevent cleanup from completing.

Therefore, shutdown hooks are a cleanup opportunity during JVM-managed shutdown, not a guarantee of data durability across all failures.

### Hook ordering and concurrency

Hooks run concurrently and launch order is not guaranteed. If an application registers multiple hooks, never assume hook A will run before hook B.

If cleanup requires ordering, coordinate it inside one hook or invoke a single shutdown method with explicit sequence.

Example:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    stopAcceptingRequests();
    stopBackgroundSubmitters();
    drainApplicationTasks();
    closeDatabaseResources();
}, "application-shutdown"));
~~~

These steps are illustrative. Each step needs timeouts and proper error handling so one hung component does not stall the entire shutdown indefinitely.

### Hooks are not a place for unbounded long-running work

The JVM waits for hooks to finish during the shutdown sequence. A hook that deadlocks or waits indefinitely on I/O can hang the shutdown process.

Hooks should:

- Perform brief, bounded work.
- Have timeouts on external operations.
- Avoid depending on the ordering of other hooks.
- Avoid waiting on a daemon task without ensuring that task is still running.
- Not start unnecessary new processing workloads.
- Handle cleanup idempotently if it might already have been called.

Do not turn shutdown hooks into a place to drain the entire backlog of business work in the system.

## 8. `System.exit()`, `Runtime.exit()`, and `Runtime.halt()`

JVM termination APIs have different semantics.

### `System.exit(status)`

~~~java
System.exit(0);
~~~

`System.exit()` requests that the JVM begin shutdown with the provided exit code. Shutdown hooks run according to the JVM's shutdown sequence. Active non-daemon threads cannot block this exit request.

`System.exit()` is commonly used when an application needs to terminate its process in a controlled way. However, calling it from libraries or request-handling code can unintentionally kill the entire application.

### `Runtime.exit(status)`

`Runtime.exit(status)` serves the same role in initiating shutdown as `System.exit(status)`.

### `Runtime.halt(status)`

~~~java
Runtime.getRuntime().halt(1);
~~~

`halt()` stops the JVM immediately. It does not run shutdown hooks and does not execute normal cleanup steps.

Only use `halt()` in extraordinary situations where immediate termination is intentionally accepted. It is not a substitute for executor `shutdown()` or normal cleanup.

### Comparison

| Mechanism | Initiates shutdown sequence? | Runs shutdown hooks? | Application cleanup |
|---|---|---|---|
| All non-daemon threads finish | Yes | Yes | Can run via hooks |
| `System.exit()` | Yes | Yes | Can run via hooks |
| `Runtime.exit()` | Yes | Yes | Can run via hooks |
| `Runtime.halt()` | Not via normal sequence | No | Not guaranteed |
| `SIGKILL` or forcible termination | JVM gets no chance to handle | Not guaranteed | Not guaranteed |

Exit code `0` typically indicates successful termination by application convention; non-zero codes typically indicate errors. Exact meanings of exit codes are defined by the deployment system.

## 9. Managing `ExecutorService` So the JVM Exits on Time

Threads created by executors are typically non-daemon when using `Executors`' default `ThreadFactory`. Therefore, a thread pool can keep the JVM alive even after `main()` returns.

Example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> processOrder());

// Without shutdown, worker threads can keep the JVM alive.
~~~

Common factories such as `newFixedThreadPool()` and `newSingleThreadExecutor()` use the default thread factory, creating non-daemon platform threads. Some pools have workers waiting for tasks in a queue; waiting threads can still keep the process alive.

### Ordered shutdown

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            System.err.println("Executor did not terminate");
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Meaning:

1. `shutdown()` stops accepting new tasks while letting submitted tasks continue running.
2. `awaitTermination()` waits for the executor to finish within a bounded time.
3. On timeout, `shutdownNow()` attempts to interrupt running tasks and returns unstarted tasks.
4. Tasks must cooperate by handling interrupts to stop cleanly.
5. If the managing thread is interrupted, restore the interrupt status after cleanup.

Do not just call `shutdownNow()` and assume every task has stopped. A task ignoring interrupts or stuck in a native call can keep running.

### Custom `ThreadFactory`

You can create daemon workers using a `ThreadFactory`:

~~~java
ThreadFactory daemonFactory = task -> {
    Thread thread = new Thread(task, "best-effort-worker");
    thread.setDaemon(true);
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(2, daemonFactory);
~~~

This makes workers daemon, meaning the pool will not keep the JVM alive when only those workers remain. However, the executor still needs to be shut down to release queues, tasks, resources, and references. Do not treat daemon as an excuse to skip lifecycle management.

If tasks must finish, keep the executor non-daemon and call `shutdown`/`awaitTermination` explicitly.

### `ScheduledExecutorService`

`ScheduledExecutorService` can create threads running periodic tasks. With the default thread factory, workers are typically non-daemon and can keep the JVM alive even when tasks are simply waiting for the next run.

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        1,
        TimeUnit.MINUTES);
~~~

On application shutdown:

~~~java
future.cancel(false);
scheduler.shutdown();
~~~

If you need to wait for an in-flight task to finish, use `awaitTermination()` with a timeout. Review policies for delayed or periodic tasks after shutdown according to `ScheduledThreadPoolExecutor` configuration.

## 10. Virtual Threads and Daemon Status

Virtual threads are Java threads scheduled by the JVM onto carrier platform threads. Since Java 21, virtual threads are a standard feature.

Virtual threads are always daemon threads. You cannot change them to non-daemon. Therefore, virtual threads do not keep the JVM alive on their own.

### Example: creating a virtual thread

~~~java
Thread task = Thread.ofVirtual().start(() -> {
    performBackgroundRequest();
});
~~~

If `main()` ends and no other non-daemon threads remain, the JVM can shut down before the virtual thread finishes. This matters when spawning fire-and-forget virtual threads.

### Waiting for a virtual thread to complete

~~~java
Thread task = Thread.ofVirtual().start(() -> {
    generateReport();
});

task.join();
~~~

`join()` makes the calling thread wait for completion. If the calling thread is the non-daemon `main` thread, the JVM stays alive while waiting.

### Virtual-thread-per-task executor

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> fetchData());
    System.out.println(result.get());
}
~~~

Virtual threads do not keep the JVM alive under the daemon rule, yet an `ExecutorService` closed via try-with-resources waits for submitted tasks to finish under the `close()` contract. This ties task lifecycles to a managed scope.

If not using try-with-resources, call `shutdown` and await executor termination similarly to ordinary executors.

### Virtual threads do not replace resource limits

Virtual threads lower the cost of managing many I/O-waiting tasks. They do not give databases, connection pools, file descriptors, or external services unlimited request capacity.

You still must bound downstream concurrency using semaphores, connection pools, rate limits, or admission control.

## 11. System Threads and Other Background Threads

A HotSpot process can contain many internal threads such as compiler threads, GC threads, reference handlers, cleaners, or service threads. Do not infer the daemon status of every internal thread solely from its name.

When inspecting a thread dump, distinguish:

- Application-created threads.
- Executor- or framework-created threads.
- JVM internal threads.
- Native threads created by libraries via JNI or other mechanisms.

Certain workers of `ForkJoinPool.commonPool()` are daemon threads under Java's default implementation. However, do not rely on a specific pool's daemon status to guarantee critical work gets done. Manage task results and lifecycles explicitly.

Internal threads can have their own lifecycles managed by the JVM. Do not attempt to alter daemon status or stop runtime internal threads.

## 12. Graceful Shutdown: Controlled Application Termination

A server application must terminate in order so it avoids accepting new requests while resources are closing or data has not finished writing.

A common sequence:

~~~text
Shutdown requested
        |
        v
Stop accepting new requests
        |
        v
Stop scheduling new background work
        |
        v
Drain in-flight requests and tasks
        |
        v
Shutdown executors
        |
        v
Flush and close resources
        |
        v
Exit JVM
~~~

Exact steps depend on the application, yet it should be clear which component owns each resource.

### Lifecycle management pattern

~~~java
public final class Application implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    public void start() {
        // Start server and background components.
    }

    @Override
    public void close() {
        stopAcceptingRequests();
        executor.shutdown();

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        closeDatabase();
        flushMetrics();
    }
}
~~~

`close()` should be idempotent or stateful to avoid closing the same resource multiple times. In real implementations, each cleanup step should handle exceptions so one failure does not prevent remaining resources from closing.

### Combining with a shutdown hook

~~~java
Application application = new Application();
application.start();

Runtime.getRuntime().addShutdownHook(
        new Thread(application::close, "application-shutdown"));
~~~

The hook serves as an entry point to start cleanup on JVM shutdown. If a framework or container already manages lifecycles, use the framework's shutdown mechanism so multiple places do not close the same resource simultaneously.

Do not rely on hooks to handle every forcible termination. Critical data should be persisted durably during normal processing, not only at shutdown.

## 13. Common Bugs Related to Daemon Threads and Exit Timing

| Symptom | Possible cause | Check direction |
|---|---|---|
| Program exits before background task finishes | Worker is daemon and `main` finished | Check `isDaemon()`, `join()`, or `Future` |
| Program does not exit after `main` ends | Non-daemon worker remains or executor not shut down | Thread dump, thread names, executor lifecycle |
| Final log entries are lost | Logging on daemon thread or not flushed on shutdown | Manage logger lifecycle and flush |
| Thread pool keeps JVM alive | Default worker threads are non-daemon | `shutdown()`, `awaitTermination()` |
| Scheduled task keeps process alive | Scheduler still active or periodic task not cancelled | Cancel future and shut down scheduler |
| `setDaemon()` throws `IllegalThreadStateException` | Called after `start()` | Set daemon status before `start()` |
| Shutdown hook does not run | `Runtime.halt()`, `SIGKILL`, or forcible termination | Check how the process was terminated |
| JVM shutdown hangs | Hook waits indefinitely, deadlocks, or untimed I/O | Thread dump during shutdown and cleanup timeouts |
| Virtual thread disappears when `main` ends | Virtual threads are always daemon, no non-daemon thread keeps JVM alive | `join()` or close executor waiting on tasks |
| Data not finished writing when process exits | No graceful shutdown or tasks not drained | Manage tasks, flush, and close resources |

## 14. Diagnosing with Thread Dumps and Runtime Tools

### Checking which threads keep the JVM alive

Take a thread dump:

~~~bash
jcmd <pid> Thread.print
~~~

Or:

~~~bash
jstack -l <pid>
~~~

In HotSpot output, thread headers typically display information such as name, daemon status, priority, and native thread ID. Exact formatting can vary across versions.

Focus on finding:

- Application threads still `RUNNABLE`.
- Non-daemon threads `WAITING` indefinitely.
- Executor workers waiting on a queue.
- Schedulers waiting for their next execution.
- Threads holding monitors or `BLOCKED`.
- Shutdown hooks running or waiting on resources.

A `WAITING` thread is not necessarily harmless to process lifetime. If it is a non-daemon thread, it can still keep the JVM alive.

### Checking with the Java API

You can list threads visible from the application:

~~~java
Thread.getAllStackTraces().keySet().forEach(thread -> {
    System.out.printf(
            "name=%s daemon=%s state=%s%n",
            thread.getName(),
            thread.isDaemon(),
            thread.getState());
});
~~~

This API helps in-process diagnostics, though the list may not reflect every native thread managed by the JVM or libraries. Thread dumps usually give a broader picture.

### Using Java Flight Recorder

JFR can record thread start/end events and related runtime events depending on configuration.

~~~bash
jcmd <pid> JFR.start name=shutdown-study settings=profile duration=60s filename=shutdown-study.jfr
~~~

Then:

~~~bash
jfr summary shutdown-study.jfr
~~~

JFR helps observe thread lifecycles, thread creation times, contention, and activity before shutdown. To determine daemon status, correlate with thread dumps or logs from `Thread.isDaemon()`.

### Purposeful lifecycle logging

When creating workers, you can log:

~~~java
System.out.printf(
        "created thread=%s daemon=%s%n",
        worker.getName(),
        worker.isDaemon());
~~~

When the application shuts down, record:

- Timestamp shutdown request was received.
- Number of active tasks and queue length.
- Which executors have shut down.
- Drain wait duration.
- Which resources were flushed/closed.
- Which threads remain alive after timeout.

Lifecycle logs help distinguish a JVM failing to exit due to remaining non-daemon threads from an application hung inside a shutdown hook.

## 15. Designing and Testing Termination Timing

You can test daemon behavior using two separate Java processes.

### Testing daemon threads

Create a program that starts a daemon worker sleeping for a few seconds while `main()` exits immediately. Observe that the process can exit before the worker prints its message.

### Testing non-daemon threads

Run the same program with the worker set as non-daemon. The process will remain alive until the worker completes, unless another shutdown event occurs.

### Testing shutdown hooks

Register a hook that writes a log line and either call `System.exit()` or let `main` finish naturally. Verify the hook executes during the shutdown sequence.

Then try `Runtime.halt()` in a separate test program to see that the hook is not called. Do not use `halt()` in user-facing applications.

### Testing executors

Create a fixed thread pool, submit a task, and let `main` return without shutting down. Observe that non-daemon workers can keep the process alive. Re-run with `shutdown`/`awaitTermination` to confirm the process terminates cleanly.

Run experiments in separate processes so a hung non-daemon worker does not hold open the test runner session.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A daemon thread is a low-priority thread. | Daemon status and thread priority are two separate attributes. |
| When `main()` finishes, the JVM always exits. | The JVM continues while non-daemon threads remain, unless shutdown is requested otherwise. |
| Daemon threads stop immediately when `main()` returns. | The JVM initiates shutdown when no non-daemon threads remain; daemons are not guaranteed to finish during that process. |
| All background tasks should be daemons. | Tasks that must complete need explicit lifecycle management, result awaiting, and cleanup. |
| `setDaemon()` can be called anytime. | Must be called before `start()`. |
| Child threads are always non-daemon. | New threads inherit the daemon status of their creating thread by default. |
| Shutdown hooks always run when a process stops. | `halt()`, `SIGKILL`, and forcible termination can bypass hooks. |
| Shutdown hooks run in registration order. | Hooks run concurrently; order is not guaranteed. |
| `shutdownNow()` guarantees every task stops immediately. | It only attempts to interrupt running tasks and returns unstarted tasks. |
| Virtual threads keep the JVM alive like platform threads. | Virtual threads are always daemon threads. |
| Un-shut-down executors vanish when `main` ends. | Non-daemon workers can keep the JVM alive. |
| Daemon threads need no resource management. | Resources still need management; the JVM just does not wait for daemons to finish. |

## 17. Self-Check Exercises

### Exercise 1: Predicting JVM exit time

A `main()` program creates a worker that sleeps 10 seconds, calls `start()`, and returns. Daemon status is not set on the worker.

**Question:** Can the JVM exit right after `main()`? Why or why not?

**Hint:** A new thread inherits daemon status from the `main` thread.

### Exercise 2: Turning the worker into a daemon

Keep the example above, but call `setDaemon(true)` before `start()`.

**Question:** Is the log line after 10 seconds guaranteed to appear? What happens when `main()` finishes and no non-daemon threads remain?

**Hint:** Daemons do not keep the JVM alive and have no completion guarantee.

### Exercise 3: Changing daemon status too late

A thread is started first, then `setDaemon(true)` is called on it.

**Question:** Which exception can occur? Why does Java restrict when this can be changed?

**Hint:** Daemon status participates in the process liveness policy and must be decided before the thread runs.

### Exercise 4: Executor keeps the JVM alive

An application uses `Executors.newFixedThreadPool(4)`, submits one task, and `main()` finishes, yet the process stays alive.

**Question:** Why? Write the sequence of `shutdown`, `awaitTermination`, and `shutdownNow` on timeout.

**Hint:** The default thread factory creates non-daemon platform worker threads.

### Exercise 5: Shutdown hook and `halt`

An application registers a shutdown hook to flush logs. Then the application exits via `System.exit()` in one case and `Runtime.halt()` in another.

**Question:** Which case runs the hook? Why should you not rely on hooks to guarantee all data is saved?

**Hint:** `halt()` skips the shutdown sequence; processes can also be forcibly terminated.

### Exercise 6: Virtual threads and process lifetime

`main` creates a virtual thread to write a report without calling `join` or waiting for an executor to finish.

**Question:** Why might the report be incomplete when the JVM exits? Fix it using `join()` or a virtual-thread-per-task executor with explicit lifecycle.

**Hint:** Virtual threads are always daemon.

### Exercise 7: Diagnosing a process that fails to exit

The application already logged `main finished`, yet the process does not terminate.

**Question:** How will you use `jcmd Thread.print`, `isDaemon()`, and JFR to find live non-daemon threads? Distinguish a worker waiting on a queue from a deadlock.

**Hint:** `WAITING` does not mean the thread is not keeping the JVM alive.

## 18. Takeaways for Designing with Daemon Threads

When deciding whether a thread should be daemon, answer four questions:

1. **Must the work complete?** If yes, manage tasks and await completion explicitly.
2. **Who owns the thread lifecycle?** Identify the component responsible for starting, interrupting, shutting down, and cleaning up.
3. **What happens during JVM shutdown?** Check non-daemon threads, shutdown hooks, executors, and virtual threads.
4. **How can it be verified?** Use thread dumps, `Thread.isDaemon()`, JFR, and isolated process experiments.

Daemon threads prevent the JVM from staying alive merely for best-effort background work. Non-daemon threads keep the process alive until managed work concludes. Shutdown hooks provide a cleanup opportunity during JVM-managed shutdown, yet do not replace durable persistence and normal lifecycle management. Choose daemon status based on completion requirements and verify behavior with thread dumps and runtime tests.
