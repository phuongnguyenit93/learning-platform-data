# Shutdown Hooks and Coordination with Resource Closing Mechanisms

When a JVM process terminates, the application typically needs to close server sockets, flush data, stop workers, shut down thread pools, release native handles, and complete in-flight operations. Simply letting the process vanish can leave external resources such as files, database transactions, message leases, or remote sessions unclosed under their protocols.

Java provides shutdown hooks to execute cleanup code when the JVM enters a normal shutdown sequence. However, hooks are not guaranteed to run in every situation. Hooks may not run when a process is forcibly killed, the JVM suffers a fatal crash, or the machine loses power abruptly. Hooks also launch concurrently with no guaranteed execution order between them. Therefore, applications need clear lifecycle design: close resources in dependency order, perform normal cleanup via `AutoCloseable`/try-with-resources, and use shutdown hooks as a last line of defense at the process level.

This lesson belongs to the Runtime API chapter of the RUNTIME_JVM_RUNTIME module. It explains the JVM shutdown lifecycle, `Runtime.addShutdownHook`/`removeShutdownHook`, coordinating resource ownership, close ordering, graceful executor shutdown, time limits, error handling, and testing hooks in isolated processes.

## Objectives

After this lesson, you will be able to:

- Explain when the JVM initiates shutdown and when shutdown hooks execute.
- Register and remove shutdown hooks properly.
- Understand that multiple hooks run concurrently with no deterministic order.
- Distinguish shutdown hooks from `finally`, try-with-resources, and lifecycle callbacks.
- Design idempotent, time-bounded cleanup with explicit dependency ordering.
- Shut down an `ExecutorService` using graceful shutdown followed by bounded force shutdown.
- Coordinate closing servers, workers, queues, databases, and native resources.
- Identify scenarios where hooks do not run or fail to complete.
- Avoid deadlocks, calling `System.exit` inside hooks, and unbounded waits.
- Test shutdown using child JVMs, exit codes, logs, and process timeouts.

## 1. What is JVM Shutdown?

Shutdown is the process by which the JVM terminates the process after initiating runtime teardown. During this process, the JVM can run registered shutdown hooks, wait for them to finish, and then execute runtime termination steps.

Common triggers for a normal JVM shutdown:

- All non-daemon threads have terminated.
- The application calls `System.exit(status)`.
- Certain runtime or launcher components request termination via the normal exit mechanism.

Not every process termination goes through the shutdown sequence. For example, `Runtime.halt(status)` stops the JVM without running shutdown hooks.

### 1.1. Shutdown model

~~~text
JVM running
     |
     +-- main and worker threads
     |
     v
Shutdown initiated
     |
     v
JVM begins shutdown sequence
     |
     v
Launch registered shutdown hooks
     |
     +--------+---------+
     |        |         |
   Hook A   Hook B    Hook C
     |        |         |
     +--------+---------+
              |
              v
      Wait for hooks to finish
              |
              v
      Runtime termination
              |
              v
        Process exits
~~~

Conceptual diagram. Hooks may run in parallel; there is no guarantee Hook A runs before Hook B. The JVM waits for hooks to finish before completing normal shutdown, so a hung hook can keep the process alive indefinitely.

### 1.2. Shutdown does not mean all threads stop immediately

When shutdown begins, the JVM starts the hooks. Running threads may still exist during this time. The application must coordinate stopping workers and closing resources itself.

Do not assume the JVM automatically interrupts every thread safely or calls every library's close method.

## 2. Registering a Shutdown Hook

A shutdown hook is a `Thread` registered with `Runtime`:

~~~java
Thread hook = new Thread(
        () -> System.out.println("JVM is shutting down"),
        "application-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

The hook must not be started manually. The JVM starts this thread when the shutdown sequence begins.

### 2.1. Requirements for hook threads

- The hook must be an unstarted `Thread`.
- Do not register the same `Thread` instance multiple times.
- Do not register a hook after shutdown has already begun.
- Do not call `hook.start()` instead of letting the JVM coordinate it.
- Do not assume an execution order among multiple hooks.

If registration is invalid or shutdown has already started, the API may throw `IllegalArgumentException`, `IllegalStateException`, or `SecurityException` depending on the case and environment.

### 2.2. A simple hook

~~~java
public final class HookDemo {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> {
                    System.out.println("cleanup started");
                    System.out.println("cleanup finished");
                }, "cleanup-hook"));

        System.out.println("application started");
    }
}
~~~

When `main` exits and no non-daemon threads keep the process alive, the JVM starts shutdown and runs the hook. You can call `System.exit(0)` to trigger shutdown immediately in a lab.

### 2.3. Hooks are not callbacks that can cancel shutdown

Shutdown hooks perform cleanup while the JVM terminates. Hooks are not designed to veto a shutdown request or keep the JVM running forever to continue serving requests.

If shutdown must be rejected because the application is not ready, handle that at the orchestration/lifecycle layer before calling `System.exit` or before the process receives a stop signal.

## 3. Execution Order Across Multiple Hooks Is Undefined

The JVM may start multiple shutdown hooks concurrently. The specification guarantees no order between hooks.

Unsafe example:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(database::close, "close-database"));

Runtime.getRuntime().addShutdownHook(
        new Thread(() -> auditWriter.flush(), "flush-audit"));
~~~

If `auditWriter` requires `database` to remain open, both hooks can run concurrently and `database` may close before flushing completes.

### 3.1. Consolidate ordered cleanup into one coordinator

When resources have dependencies, use a single shutdown coordinator to enforce order:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(() -> {
            stopAcceptingRequests();
            drainRequests();
            flushAudit();
            closeDatabase();
        }, "application-shutdown"));
~~~

In practice, each step must handle errors independently and enforce time limits. Do not let one failing step skip the remaining cleanup steps.

### 3.2. Dependency order

A service may need to close in this sequence:

1. Stop accepting new work.
2. Mark the application as shutting down so new requests are rejected.
3. Wait for in-flight requests to complete within a grace period.
4. Stop workers and schedulers.
5. Flush queues, audit logs, and telemetry.
6. Commit/rollback owned transactions.
7. Close connection pools and clients.
8. Close files, sockets, and native handles.

Actual order depends on architecture. The rule is to close consumers before producers, stop creating new work before draining, and close dependencies only after dependent components have finished.

## 4. Shutdown Hooks vs try-with-resources

Shutdown hooks and try-with-resources address different scopes.

| Mechanism | Scope | Timing |
|---|---|---|
| try-with-resources | A single scope or operation | Upon exiting scope, even on exception |
| `finally` | A control block | When leaving try/catch per Java semantics |
| `AutoCloseable.close()` | Lifecycle of one resource | When caller closes the resource |
| Framework lifecycle callback | Application/component lifecycle | Managed by container/framework |
| Shutdown hook | Entire JVM process | When JVM starts normal shutdown |

### 4.1. Prefer closing resources at their owner

~~~java
try (var input = Files.newInputStream(path)) {
    process(input);
}
~~~

try-with-resources closes the stream immediately when the operation completes or throws an exception. There is no need to wait for the entire JVM to shut down.

### 4.2. Hooks are a process-level safeguard

Hooks are useful for resources spanning the entire process lifetime:

- Server listeners.
- Shared worker pools.
- Telemetry exporters.
- Background schedulers.
- Certain native runtime handles.

Hooks do not replace closing per-request streams, transactions, or file handles in the code that owns them.

### 4.3. Do not rely on finalizers or Cleaner for service shutdown

Finalization gives no timing guarantees. `Cleaner` is useful as fallback cleanup for certain resources, yet it likewise does not replace explicit closing and shutdown coordination. Resources with dependency ordering or flushing needs must be closed through explicit lifecycle management.

## 5. Designing Idempotent Cleanup

Shutdown can be triggered concurrently by the normal close path and the hook. For instance, the application calls `close()` in `finally` while a shutdown signal triggers the hook to also call `close()`.

Cleanup should therefore be idempotent: calling it multiple times must not cause dangerous double closes or corrupt state.

### 5.1. Atomic guard

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class ManagedResource implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        releaseUnderlyingResource();
    }

    private void releaseUnderlyingResource() {
        System.out.println("resource released");
    }
}
~~~

`AtomicBoolean` ensures only one caller enters the cleanup block in this example. If `close` can fail partway through, state modeling needs finer granularity: `OPEN`, `CLOSING`, `CLOSED`, or `FAILED`; never mark `CLOSED` before knowing the resource was handled per policy.

### 5.2. Per-step exception handling

~~~java
static void closeSafely(String name, AutoCloseable resource) {
    try {
        resource.close();
    } catch (Exception ex) {
        System.err.println("Could not close " + name + ": " + ex);
    }
}
~~~

One resource failing to close should not automatically prevent closing remaining independent resources. Log with context and continue per policy. For critical failures, explicitly decide whether to abort the cleanup chain or proceed best-effort.

### 5.3. Do not blindly catch and ignore every Throwable

Hooks run as the process terminates, so best-effort cleanup is often needed. However, catching `Throwable` silently can mask severe errors. To ensure subsequent steps still run, record the error, continue independent steps, and summarize results.

## 6. Properly Stopping an ExecutorService

`ExecutorService` is a classic lifecycle-managed resource. On shutdown:

- Stop accepting new tasks.
- Let already submitted tasks finish.
- Wait for a grace period.
- If overdue, request interruption of running tasks.
- Wait an additional bounded interval.

### 6.1. Graceful shutdown pattern

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(
        ExecutorService executor,
        long graceSeconds,
        long forceSeconds) {

    executor.shutdown();

    try {
        if (!executor.awaitTermination(
                graceSeconds, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(
                    forceSeconds, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

`shutdown()` does not wait for tasks to complete; it only rejects new tasks and lets accepted tasks finish. `awaitTermination()` does the waiting. `shutdownNow()` attempts to interrupt active tasks and returns awaiting tasks; it cannot safely force-stop arbitrary Java code.

### 6.2. Tasks must cooperate with interruption

Tasks should:

- Check `Thread.currentThread().isInterrupted()` where appropriate.
- Respect `InterruptedException`.
- Close their own resources in `finally`/try-with-resources.
- Exit loops upon receiving a cancellation signal.

Never catch `InterruptedException` and keep looping forever. If unable to handle it locally, restore interrupt status with `Thread.currentThread().interrupt()`.

### 6.3. Never wait indefinitely inside a hook

A hook blocked in an unbounded `awaitTermination` can keep the JVM process alive forever. Always set timeouts for draining, flushing, closing, and worker termination. Total cleanup duration must fit within the orchestrator's or service manager's grace period.

## 7. Coordinating Shutdown with Resource Dependencies

Resources typically form a dependency graph:

~~~text
Request Listener
      |
      v
Request Workers
      |
      +------> Database Pool
      |
      +------> Message Producer
      |
      +------> Audit Writer
                    |
                    v
               File Storage
~~~

At shutdown, stop the listener first so no new requests arrive. Then drain workers while the database and producer remain open. Flush audit logs before closing file storage. Finally close underlying dependencies.

### 7.1. Reverse-dependency shutdown order

If A depends on B, typically stop A before closing B. From the diagram:

1. Stop Request Listener.
2. Drain Request Workers.
3. Flush/close Message Producer and Audit Writer once workers stop sending data.
4. Close Database Pool and File Storage when no consumers remain.

This is a general principle. Exact order must follow each library's contract.

### 7.2. Use a lifecycle manager

In large applications, avoid letting many classes register separate hooks. Create one lifecycle manager that owns the sequence:

~~~java
public interface ShutdownStep {
    String name();
    void stop() throws Exception;
}
~~~

The coordinator can hold an ordered list of steps, run each step with its own timeout, log durations, and continue when an independent step fails.

### 7.3. Avoid calling back into closed components

During shutdown, a worker may hit an error and emit a log via a telemetry exporter. If the exporter closed before the worker, cleanup generates cascading errors. Stop producers/consumers in proper order and keep minimal logging operational until the end.

## 8. Registering and Removing Hooks

### 8.1. addShutdownHook

~~~java
Thread hook = new Thread(this::shutdown, "service-shutdown");
Runtime.getRuntime().addShutdownHook(hook);
~~~

Register early after the lifecycle manager is constructed and before the application begins accepting work. Registering too late risks shutdown having already begun.

### 8.2. removeShutdownHook

~~~java
boolean removed =
        Runtime.getRuntime().removeShutdownHook(hook);
~~~

`removeShutdownHook` returns `true` if the hook was removed, `false` if it was not registered or already removed. Once shutdown has begun, the call may throw `IllegalStateException`. Security policies may also restrict this operation in older runtimes or specialized environments.

### 8.3. When to remove a hook?

If the application has already completed normal shutdown and closed its resources, removing the hook avoids re-running cleanup when the JVM exits later. Because normal shutdown can race with `removeShutdownHook`, cleanup must remain idempotent.

Example:

~~~java
try {
    application.run();
} finally {
    application.close();

    try {
        Runtime.getRuntime().removeShutdownHook(hook);
    } catch (IllegalStateException shutdownAlreadyStarted) {
        // Hook may already be running; close() must be idempotent.
    }
}
~~~

In practice, also handle exceptions from `application.close()` and `removeShutdownHook` according to application policy.

## 9. Cases Where Shutdown Hooks Do Not Run

Shutdown hooks apply only to the JVM's normal shutdown sequence. Do not rely on hooks to guarantee cleanup when:

- The process is terminated by `SIGKILL` on Unix-like systems.
- `Runtime.halt(status)` is called.
- The JVM suffers a fatal native crash or process access violation.
- The operating system crashes or the machine loses power.
- A container/runtime is killed after the grace period expires.
- The process is terminated in a way that prevents the JVM from running its shutdown sequence.

`SIGTERM` typically gives the process an opportunity to handle shutdown on Unix-like systems, though actual behavior depends on the launcher, container runtime, OS, and how signals are delivered to the JVM. No single assumption holds across all platforms.

### 9.1. Shutdown hooks are not a durability mechanism

Never rely solely on hooks to ensure messages are durably persisted or transactions are not lost. Use:

- Transaction commit semantics.
- Write-ahead logs or durable queues.
- Idempotent processing.
- Checkpoints and recovery.
- Leases/visibility timeouts.
- External supervisors and health checks.

Hooks are only a best-effort cleanup opportunity during normal shutdown.

### 9.2. Orchestrator grace period

In container orchestration, a process may receive a stop signal and have a grace period before being killed. Total time:

\[
\text{shutdown time} =
\text{stop accepting}
+ \text{drain}
+ \text{close resources}
\]

must be smaller than the grace period with a safety margin. If the hook exceeds the limit, the orchestrator may kill the process and remaining cleanup steps will not run.

## 10. What Not to Do Inside a Shutdown Hook

- Do not call `System.exit()` from a hook to ask the JVM to exit again.
- Do not call `Runtime.halt()` except in dedicated emergency paths.
- Do not wait indefinitely on a thread or remote service.
- Do not initialize large new subsystems during shutdown.
- Do not depend on ordering between independent hooks.
- Do not hold locks another thread might need to finish cleanup.
- Do not invoke callbacks on already-closed components.
- Do not log through a logger that may have shut down without a fallback.
- Do not run migrations or long unbounded tasks without timeouts.
- Do not use hooks as a substitute for try-with-resources on local resources.

### 10.1. Why not call System.exit inside a hook?

While a hook runs, the JVM is already in shutdown state. Calling `System.exit` from a hook can throw `IllegalStateException` because shutdown has already been initiated. It is not a way to exit a hook or speed up shutdown.

### 10.2. Avoiding deadlocks

Dangerous example:

1. Thread A holds the resource manager's lock and waits for a worker.
2. The shutdown hook needs that same lock to close the resource.
3. The worker needs that lock to terminate.
4. The hook waits for the worker, the worker waits for the lock, and shutdown stalls.

Design cleanup so locks are not held across long blocking operations. Separate state transitions from thread joins; set timeouts and establish lock ordering.

## 11. Lab: Coordinating AutoCloseable with a Shutdown Hook

This lab simulates an application with a worker pool and a lifecycle-managed resource. Normal execution calls `close` explicitly; the shutdown hook acts as a process-level fallback.

### 11.1. Source code

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShutdownLifecycleLab implements AutoCloseable {
    private final ExecutorService workers =
            Executors.newFixedThreadPool(2);
    private final AtomicBoolean closed = new AtomicBoolean();

    public void start() {
        workers.submit(() -> {
            while (!Thread.currentThread().isInterrupted()) {
                try {
                    Thread.sleep(250);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
            System.out.println("worker stopped");
        });
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        System.out.println("shutdown started");
        workers.shutdown();

        try {
            if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                System.out.println("forcing worker shutdown");
                workers.shutdownNow();

                if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("worker pool did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }

        System.out.println("shutdown finished");
    }

    public static void main(String[] args) throws Exception {
        ShutdownLifecycleLab app = new ShutdownLifecycleLab();
        Thread hook = new Thread(app::close, "application-shutdown");
        Runtime.getRuntime().addShutdownHook(hook);

        app.start();

        if (args.length > 0 && args[0].equals("exit")) {
            System.exit(0);
        }

        try {
            Thread.sleep(1000);
        } finally {
            app.close();
            try {
                Runtime.getRuntime().removeShutdownHook(hook);
            } catch (IllegalStateException shutdownStarted) {
                // Shutdown already started; hook and close() share the idempotent guard.
            }
        }
    }
}
~~~

### 11.2. Compile and run

~~~bash
javac ShutdownLifecycleLab.java
java ShutdownLifecycleLab
java ShutdownLifecycleLab exit
~~~

Running without arguments reaches `finally`, closes the worker pool, and removes the hook if the JVM has not started shutting down. Running with `exit` calls `System.exit(0)`, causing the JVM to begin shutdown and invoke the hook.

### 11.3. What to observe

- The hook is registered before the application begins work.
- Workers are non-daemon threads created by the executor, so they can keep the process alive.
- The normal close path calls `close()`.
- The shutdown hook also calls the same `close()`.
- `AtomicBoolean` makes cleanup idempotent.
- The executor has a graceful timeout and a force timeout.
- The hook finishes before normal JVM shutdown completes.

If you test `Runtime.halt(0)` in the lab, the hook will not run. Perform that experiment only in a separate lab process because `halt` terminates the JVM immediately.

## 12. Lab: Observing Ordering Between Multiple Hooks

Register two hooks:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("hook A start");
    sleep(500);
    System.out.println("hook A end");
}, "hook-A"));

Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("hook B start");
    sleep(500);
    System.out.println("hook B end");
}, "hook-B"));
~~~

Output can show both hooks starting close together and interleaved output. Never infer a fixed ordering from a single run. The specification does not guarantee hook order.

If B requires A to finish first, do not rely on registering A before B. Combine both operations into a single coordinator or use an explicit synchronization protocol with a timeout.

## 13. Testing Shutdown Using a Child Process

To test hooks, run the application inside a separate JVM process. The external test process can:

1. Launch a child JVM.
2. Read stdout/stderr.
3. Trigger normal shutdown or call `System.exit` via test mode.
4. Wait for child exit within a timeout.
5. Check the exit code and cleanup markers.
6. Run additional timeout/force cases to verify limits.

Never call `Runtime.halt` inside the test runner's own JVM, as doing so terminates the entire test process.

### 13.1. Verifying hooks run

The child process writes a marker to a file or stdout inside the hook. The parent test waits for exit and asserts the marker appears. Place marker files in a temp directory and clean up afterward.

### 13.2. Verifying hooks do not run on halt

In another child process, call `Runtime.halt`. The parent verifies the marker does not appear. This test demonstrates hook limitations rather than normal shutdown.

### 13.3. Verifying timeouts

Create an intentionally slow hook in the lab. The parent test uses `Process.waitFor(timeout, unit)` to verify the child does not exit within the limit. Afterward, the test harness terminates the child to avoid hanging the suite.

Never ship an intentionally hanging hook in production code.

## 14. Integrating with Framework Lifecycles

Frameworks and application servers typically have their own lifecycle callbacks such as stop, destroy, preDestroy, or context close. These callbacks generally understand the container's dependency graph better than a hand-written shutdown hook.

### 14.1. Prefer framework lifecycle management

If the framework already manages beans/resources, register cleanup through the framework's mechanism. The framework can:

- Close components in dependency order.
- Wait for active requests.
- Stop listeners.
- Flush telemetry.
- Close connection pools.

Do not register an extra independent hook to close the same resources without explicit coordination, as the two cleanup paths can race.

### 14.2. Application-level hooks

A process-level hook can ask the application context to start shutdown and wait for the framework to complete within a timeout. Avoid closing individual beans manually outside the container when the framework owns their lifecycle.

### 14.3. Container orchestrators

In Kubernetes or service managers, the application can receive a termination signal and the framework initiates graceful shutdown. Verify:

- Which signal is sent.
- Whether the JVM launcher forwards the signal properly.
- Readiness/liveness changes when shutdown starts.
- Request drain time.
- Container grace period.
- Whether hooks finish before the process is killed.

## 15. Observing Shutdown and Diagnosing Hung Hooks

If the JVM fails to exit after a shutdown request:

- Check which hooks are currently running.
- Capture a thread dump.
- Identify whether a hook is waiting on locks, I/O, network, or executors.
- Check whether non-daemon worker threads remain alive.
- Verify cleanup timeouts and ordering.

### 15.1. Thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Look for threads with hook names such as `application-shutdown` or `shutdown-hook`. Stack traces show whether the hook is stuck in `close()`, `awaitTermination()`, `flush()`, socket I/O, or lock acquisition.

### 15.2. Logging per-step duration

Each cleanup step should record:

- Resource/step name.
- Start and end timestamps.
- Duration.
- Success/failure/timeout.
- Exception cause.

Do not log secrets or sensitive payloads during shutdown.

### 15.3. JFR

JFR can provide thread states, monitor contention, socket/file I/O, and CPU samples during shutdown if a recording is active. Available events depend on JDK and recording settings.

Do not rely entirely on JFR's shutdown hook to write the final recording if the JVM lacks time to complete; configure dump-on-exit and save recordings during runtime when evidence is critical.

## 16. Designing an Overall Timeout Budget

Suppose an orchestrator gives the process 30 seconds to stop. The application might allocate:

| Step | Illustrative Budget |
|---|---:|
| Stop accepting requests | 2 seconds |
| Drain in-flight requests | 12 seconds |
| Stop workers | 6 seconds |
| Flush audit/telemetry | 4 seconds |
| Close dependencies | 3 seconds |
| Reserve buffer | 3 seconds |
| Total | 30 seconds |

This is only an example. Actual budgets must reflect latency, workload, and the environment's grace period. Steps may run in parallel where dependencies allow, provided order and deadlines are explicitly defined.

### 16.1. Shared deadline

Rather than granting a full independent timeout to each step, the coordinator can compute a shared monotonic deadline. Each step uses only the remaining time. This prevents total elapsed time from exceeding the grace period when every step exhausts its own timeout.

### 16.2. Prioritizing work

When nearing the deadline:

- Prioritize operations required to prevent data loss.
- Stop accepting new work.
- Skip non-critical best-effort cleanup after recording a timeout.
- Never start new long-running tasks.

Policy must align with the application's durability and data consistency requirements.

## 17. Common Errors and Misconceptions

1. **"Shutdown hooks always run when the process terminates."** Incorrect. `halt`, `SIGKILL`, crashes, and power loss can bypass hooks.
2. **"Hooks registered first run first."** Incorrect. Ordering between hooks is not guaranteed.
3. **"The JVM automatically closes all Java resources."** Incorrect. Applications must manage resource lifecycles.
4. **"Hooks replace try-with-resources."** Incorrect. Scope-local resources must be closed by their owners.
5. **"ExecutorService.shutdown() waits for tasks to finish."** Incorrect. It stops new task submissions; `awaitTermination` waits.
6. **"shutdownNow() guarantees stopping all tasks immediately."** Incorrect. It sends interrupt requests; tasks must cooperate.
7. **"Hooks can wait indefinitely."** Do not do this. Hung hooks can keep the JVM process alive.
8. **"Calling System.exit() inside a hook speeds up exit."** Incorrect. Shutdown has already begun; the call may throw `IllegalStateException`.
9. **"A separate hook per resource is always best."** Incorrect when resources have dependency order; use a coordinator when ordering matters.
10. **"Calling close once is enough."** Not necessarily. Normal close and hooks can race; make cleanup idempotent.
11. **"finally always runs even if the process is killed."** Incorrect. Forcible termination can bypass both `finally` and shutdown hooks.
12. **"Hooks guarantee messages were durably saved."** Incorrect. Durability requires transactions, logs, or queue semantics.
13. **"SIGTERM and SIGKILL are the same."** Incorrect. `SIGTERM` normally permits handling; `SIGKILL` cannot be caught or handled by the process.
14. **"Process exit means all remote operations completed."** Incorrect. Protocol acknowledgements, timeouts, and recovery are required.

## 18. Shutdown Report Template

~~~text
Application / build:
JDK vendor/version/build:
Runtime environment:
Shutdown trigger:
Orchestrator grace period:

Lifecycle:
  Stop accepting started:
  Request drain completed:
  Worker shutdown completed:
  Audit/telemetry flush completed:
  Dependency close completed:
  Hook completion:
  Process exit:

Resources:
  Resource owner:
  Close order:
  Idempotent:
  Timeout:
  Failure handling:

Evidence:
  Shutdown logs:
  Exit code:
  Thread dump if timeout:
  JFR if available:

Result:
  Completed within deadline:
  Timed out steps:
  Remaining risks:
  Follow-up:
~~~

Record times with timestamps and durations using a consistent timezone when correlating logs. If a piece of evidence is unavailable, write `N/A` instead of guessing.

## 19. Implementation Checklist

- Identified resource owners and lifecycles for every resource.
- Used try-with-resources/`AutoCloseable` for scope-bound resources.
- Implemented an application lifecycle coordinator if multiple resources have dependencies.
- Registered the hook early and only once.
- Ensured hooks do not depend on ordering with other hooks.
- Made cleanup idempotent.
- Bounded every step with a timeout or shared deadline.
- Managed executors with `shutdown`, `awaitTermination`, and `shutdownNow` per policy.
- Ensured workers cooperate with interruption.
- Stopped request listeners before draining workers.
- Closed producers/consumers and dependencies in proper order.
- Ensured an error in one step does not silently skip independent steps.
- Avoided calling `System.exit` or waiting indefinitely inside hooks.
- Kept shutdown commands/logs free of sensitive data.
- Tested normal exit, `System.exit`, timeouts, and forcible termination in separate processes.
- Verified the orchestrator's grace period is sufficient for shutdown.
- Provided durability/recovery mechanisms independent of shutdown hooks.

## Conclusion

Shutdown hooks offer a cleanup opportunity when the JVM begins normal shutdown. Hooks are registered via `Runtime.addShutdownHook` and can be removed prior to shutdown via `removeShutdownHook`. Multiple hooks run concurrently with undefined order; a hung hook can keep the process alive, while `halt`, `SIGKILL`, crashes, or power loss can prevent hooks from running altogether.

Reliable design starts with explicit ownership and lifecycle management. Close scope-local resources with try-with-resources, use framework lifecycles for container-managed components, and consolidate process-level cleanup into a single coordinator when dependencies require ordering. Cleanup must be idempotent, time-bounded, stop workers with graceful then forced shutdown per policy, and record per-step failures. Test in separate child JVMs to verify normal shutdown, timeouts, and hook limits; critical data still demands transactions, durable logs, or recovery protocols rather than relying on hooks.
