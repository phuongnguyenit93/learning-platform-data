# Distinguishing Orderly Shutdown, Forced Termination, and Native Crashes

## 1. Why Distinguish Between These Three Process Termination Modes?

When a Java application stops, merely seeing the process disappear or the service transition to a stopped state is not enough to know what happened. The JVM may have exited normally after finishing its work, executed a shutdown sequence, been forcibly terminated by the operating system, or suffered a fatal error in native code or the virtual machine itself.

Three main scenario groups:

1. **Orderly shutdown:** the JVM initiates a structured shutdown sequence. Registered shutdown hooks run, giving the application an opportunity to stop accepting new work, close resources, and finish in-flight work.
2. **Forced termination:** the process is terminated without completing the JVM's shutdown sequence. Shutdown hooks, `finally` blocks, and normal cleanup steps are not guaranteed to run.
3. **Native crash:** the JVM or native code invoked by the application encounters a fatal error, such as an invalid memory access. The process typically exits abnormally and may produce a fatal error log or core dump.

This distinction directly affects how you investigate. If the application exited via orderly shutdown, shutdown logs and resource states can explain the timeline. If forcibly killed, trailing data may not have been flushed. If a native crash occurred, inspect fatal error logs, core dumps, and JNI/native components rather than looking only for Java exceptions.

| Scenario | JVM shutdown sequence | Common diagnostic evidence |
|---|---|---|
| Orderly shutdown | Yes | Application logs, shutdown hooks, exit code |
| Forced termination | Not guaranteed | OS/orchestrator logs, process state, previously persisted data |
| Native crash | Does not follow normal orderly shutdown | `hs_err_pid*.log`, core dump/minidump, OS logs |

## 2. Termination Lifecycle of a JVM

A Java process normally starts from the Java launcher, creates the JVM, loads the main class, and executes threads. When the program ends, the JVM must determine whether it can shut down normally or must stop through a different mechanism.

### 2.1. Events That Can Initiate Orderly Shutdown

Under the Java runtime model, the shutdown sequence can begin when:

- All non-daemon threads have terminated.
- Application code calls `System.exit(status)` or `Runtime.getRuntime().exit(status)`.
- An external event is handled by the JVM as a shutdown request, such as an interrupt signal or stop request from the runtime environment.

The key point is that the JVM does not terminate merely because the `main` method returned if non-daemon threads are still running. Those threads may be workers, server threads, schedulers, or threads created by libraries.

Daemon threads do not keep the JVM alive. Once no non-daemon threads remain and shutdown starts, daemon threads are not guaranteed to finish their work. Therefore, do not place work that must commit data or close critical resources inside a daemon thread assuming it will always run to completion.

### 2.2. Diagram of the Three Termination Branches

```mermaid
flowchart TD
    A["JVM process is running"] --> B{"What happens?"}
    B -->|"Main and all non-daemon threads finish"| C["Orderly shutdown"]
    B -->|"System.exit or JVM-handled shutdown signal"| C
    B -->|"Runtime.halt or OS force kill"| D["Forced termination"]
    B -->|"Fatal native error / VM error"| E["Native crash"]
    C --> F["Run shutdown hooks"]
    F --> G["Hooks finish"]
    G --> H["JVM stops"]
    D --> I["Cleanup hooks not guaranteed"]
    E --> J["Fatal error handling / dump if created"]
```

The diagram illustrates the high-level branches. OS signals, launcher behavior, and dump generation also depend on the platform, JVM configuration, and deployment environment.

### 2.3. Returning from Main Does Not Mean the Process Has Stopped

Example:

```java
public class Main {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                Thread.sleep(60_000);
                System.out.println("Worker finished");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        worker.start();
        System.out.println("Main finished");
    }
}
```

After `main` returns, the `worker` thread remains non-daemon by default. The JVM continues running until that thread finishes or another shutdown request is processed.

If the created thread is daemon:

```java
Thread worker = new Thread(task, "background-worker");
worker.setDaemon(true);
worker.start();
```

this thread does not keep the JVM alive. Once non-daemon threads terminate, the JVM can begin shutdown even if the daemon worker has not finished. Only mark work as daemon when abandoning it mid-flight cannot break application correctness.

## 3. Orderly Shutdown

### 3.1. What Happens When the JVM Shuts Down Normally?

When the shutdown sequence begins, the JVM starts registered shutdown hooks. Hooks run concurrently; launch order among hooks is not guaranteed. Once the hooks finish, the JVM proceeds to exit.

A shutdown hook is a pre-registered thread:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        System.out.println("JVM is shutting down");
        // Stop accepting new work and release required resources.
    }, "application-shutdown")
);
```

A hook runs only when the JVM goes through an orderly shutdown sequence. It is not a callback invoked after every way a process can disappear.

Points to remember:

- Hooks must be registered before shutdown begins.
- Multiple hooks run concurrently and have no guaranteed execution order.
- A hook can hang if it waits indefinitely on a lock, thread, or already-stopped service.
- If a hook fails to terminate, the JVM can remain stuck in the shutdown phase until forcibly stopped by the external environment.
- Do not introduce dependencies between hooks based on implicit ordering.
- Do not use hooks to perform large business transactions or work that may take several minutes.

`Runtime.removeShutdownHook` can unregister a hook before shutdown begins. Adding or removing hooks once shutdown has started is not a valid way to coordinate cleanup; registration attempts then fail with `IllegalStateException`.

### 3.2. `System.exit` and `Runtime.exit`

`System.exit(status)` instructs the JVM to begin shutdown and passes a status code to the calling environment. It does not stop only the calling thread; it terminates the entire JVM after shutdown hooks are processed.

```java
public class Main {
    public static void main(String[] args) {
        if (!configurationIsValid()) {
            System.err.println("Invalid configuration");
            System.exit(2);
        }

        runApplication();
    }

    private static boolean configurationIsValid() {
        return true;
    }

    private static void runApplication() {
        System.out.println("Application started");
    }
}
```

`Runtime.getRuntime().exit(status)` serves the same purpose at the Runtime API level. In typical applications, `System.exit` is the more recognizable call.

Common conventions:

- `0`: successful exit.
- Non-zero: an error or a status requiring external attention.

This is a convention for communicating with shells, service managers, and orchestrators, not a standardized business error code system across all applications. Define exit codes with consistent meaning within your system's scope.

Do not call `System.exit` from shared libraries, plugins, or code running inside an application server. That call terminates the entire host process, potentially stopping other applications sharing the JVM. Libraries should throw exceptions, return results, or let the host application decide when to exit.

### 3.3. Shutdown Hooks Do Not Replace `finally` and try-with-resources

`finally` and try-with-resources handle closing resources bound to an execution scope. They run when control flow leaves that scope through Java-handled paths such as return or exceptions.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Paths;

try (InputStream input = Files.newInputStream(Paths.get("input.txt"))) {
    process(input);
} // input is closed when leaving the block according to Java rules.
```

Shutdown hooks are a process-level mechanism meant for long-lived components such as servers, connection pools, or executors. Hooks can stop services and release remaining resources during JVM shutdown.

Note: calling `System.exit` does not unwind the stack of currently executing methods. Therefore, even though the JVM begins orderly shutdown and runs shutdown hooks, open `finally` blocks or try-with-resources blocks at the moment `System.exit` is called do not run as they would on a method return or exception. Close resources in normal control flow before asking the JVM to exit.

Neither `finally`, try-with-resources, nor shutdown hooks are guaranteed to run when a process is forcibly killed, loses power, or experiences a fatal JVM/native crash. Therefore:

- Commit transactions at business boundaries rather than waiting until shutdown.
- Use transaction logs, write-ahead logs, checkpoints, or appropriate durable storage mechanisms.
- Flush critical data periodically or immediately upon completing operations.
- Keep cleanup operations safely repeatable where appropriate.

### 3.4. Designing Safe Shutdown Hooks

A server application can use a hook to stop accepting requests, tell an executor to terminate, and close resources:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ApplicationLifecycle {
    private final ExecutorService executor;
    private final Server server;

    public ApplicationLifecycle(ExecutorService executor, Server server) {
        this.executor = executor;
        this.server = server;
    }

    public void registerShutdownHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(this::shutdown, "application-shutdown")
        );
    }

    private void shutdown() {
        server.stopAcceptingRequests();

        executor.shutdown();
        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        server.close();
    }
}
```

`Server` here represents an application abstraction. The example should be adapted to the actual framework and dependency order.

Design principles:

1. Stop accepting new work before waiting for in-flight work.
2. Wait for a finite duration to avoid hanging the hook forever.
3. If time expires, request cancellation of remaining tasks and handle interrupts properly.
4. Close resources in dependency order: components using a resource should stop first, underlying resources last.
5. Make cleanup idempotent when possible, as some frameworks may already have started shutdown before the hook runs.

`shutdownNow()` only attempts to interrupt running tasks and returns unstarted tasks; it cannot force a task that ignores interrupts to stop. Thus, tasks need interrupt checkpoints and sensible I/O timeouts.

### 3.5. Shutdown Hooks Run Concurrently

Suppose an application registers two hooks:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(database::close, "close-database")
);

Runtime.getRuntime().addShutdownHook(
    new Thread(server::stop, "stop-server")
);
```

There is no guarantee that `server.stop()` always finishes before `database.close()`. If the server is still handling requests and needs the database, the two hooks can create a race condition.

When order matters, use a single coordinating hook that invokes cleanup steps sequentially:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        server.stopAcceptingRequests();
        server.awaitDrained();
        database.close();
    }, "ordered-shutdown")
);
```

This makes dependencies explicit. Cleanup methods still need timeouts, error handling, and resilience so one failing step still gives remaining steps a chance to run.

## 4. Forced Termination

### 4.1. What Is Forced Termination?

Forced termination occurs when the process is terminated without completing the JVM shutdown sequence. Causes may include:

- An administrator or script issuing a forced kill command.
- A container/orchestrator exhausting its graceful shutdown timeout and sending a kill signal.
- The operating system terminating the process due to resource pressure or policy.
- A parent process forcibly terminating a child process.
- A monitoring tool or service manager executing a force-stop action.

In these cases, the JVM has no opportunity to fully execute shutdown hooks. `finally` blocks, log buffers, uncommitted transactions, and open resources may be left incomplete.

### 4.2. Distinguishing SIGTERM and SIGKILL on Unix-Like OSes

On Linux/macOS, two signals are commonly used when stopping a process:

```bash
kill -TERM <pid>
```

`SIGTERM` is a termination request that a process can handle. With HotSpot on Unix-like systems under standard configuration, the JVM handles this signal as a shutdown request, allowing shutdown hooks to run.

```bash
kill -KILL <pid>
```

`SIGKILL` cannot be caught, blocked, or ignored by the process. The operating system terminates the process immediately, with no opportunity to run shutdown hooks or Java cleanup.

Do not use `kill -9` as the default stop operation. Use `SIGTERM` first and fall back to `SIGKILL` only when the process cannot stop within the allowed window or must be forcibly ended.

On Windows, process termination differs from Unix signals. `taskkill /F` or forced End Task operations can terminate the JVM without running shutdown hooks. To stop a Java application running as a service, prefer stop mechanisms provided by the service wrapper/service manager; for console applications, use an interrupt method supported by the runtime environment.

### 4.3. `Runtime.halt` Differs from `System.exit`

`Runtime.halt(status)` tells the JVM to stop immediately, skipping the normal shutdown sequence:

```java
Runtime.getRuntime().halt(1);
```

Key differences:

| API | Starts orderly shutdown | Runs shutdown hooks |
|---|---|---|
| `System.exit(status)` | Yes | Yes |
| `Runtime.getRuntime().exit(status)` | Yes | Yes |
| `Runtime.getRuntime().halt(status)` | No | No |

`halt` is a specialized API that can be used in emergencies when shutdown is hung and the process must exit. Do not use it to replace `System.exit` in normal processing flow.

### 4.4. `Process.destroy()` and `destroyForcibly()`

When Java spawns a child process via `ProcessBuilder`, the application can ask the child process to terminate:

```java
Process child = new ProcessBuilder("worker-tool", "--run")
    .start();

child.destroy(); // Requests termination; actual mechanism is platform-dependent.

if (child.isAlive()) {
    child.destroyForcibly();
}
```

`destroy()` requests process termination via platform mechanisms; implementations may support normal termination or may force termination. On Java 9 and later, `supportsNormalTermination()` reports whether the implementation supports normal termination via `destroy()`. `destroyForcibly()` requests forced termination. If the child process is a JVM, only a stop method that the JVM handles as a shutdown request gives shutdown hooks a chance to run.

On Java 9 and later, `ProcessHandle` provides an API to observe and manage OS processes. Access permissions and specific behaviors remain constrained by the platform and running user.

### 4.5. What Can Be Lost When Killed?

Suppose the application is:

- Writing a log line whose buffer has not yet been flushed.
- Updating in-memory data with an uncommitted transaction.
- Sending a request to another service without yet receiving a response.
- Writing a temporary file not yet renamed to the final file.
- Processing a request without yet sending the response back to the client.

If the process is force-killed, these operations may be left partially complete. Distributed systems must assume clients can retry and an operation may have been partially processed.

Risk-reduction measures include transactions, idempotency keys, durable queues, checkpoints, atomic file replacement when appropriate, timeouts, and post-restart recovery mechanisms. Shutdown hooks cannot replace those durability guarantees.

## 5. Native Crashes and JVM Fatal Errors

### 5.1. What Is a Native Crash?

A native crash is a failure occurring in code running outside the normal Java exception model, for example:

- A JNI library accessing an invalid memory region.
- Native code corrupting memory or dereferencing a dangling pointer.
- An ABI-incompatible native library or incorrect calling convention.
- A fatal bug inside the JVM or JIT compiler.
- A platform fault causing the process to receive a fatal signal/exception.

On Linux, common signals for memory errors include `SIGSEGV` and `SIGBUS`. On Windows, invalid memory accesses may appear as `EXCEPTION_ACCESS_VIOLATION`.

When a native crash occurs, the JVM may no longer be in a safe state to continue. HotSpot typically writes a fatal error log and then terminates the process. This is not a Java exception that an application can catch with `try/catch`.

### 5.2. Distinguishing Java Exceptions from Native Crashes

| Symptom | Nature | Common indicators |
|---|---|---|
| Uncaught exception | Exception/Error in the Java model | Java stack trace, thread exits or application handles via handler |
| `OutOfMemoryError` | Java-level Error due to inability to allocate requested resource | Java stack trace; limited cleanup may still be possible |
| `UnsatisfiedLinkError` | JVM cannot load or link a native library/method | Java Exception/Error naming the library or symbol |
| Native access violation | Native code or VM accesses invalid memory | Fatal error log, problematic frame, core dump/minidump if produced |
| Process killed by SIGKILL/force kill | OS forces process termination | No guaranteed final Java stack trace; OS/orchestrator logs |

An `OutOfMemoryError` is not synonymous with a native crash. Exhausting the Java heap usually produces a Java-level `OutOfMemoryError`. However, native memory exhaustion, VM-layer allocation failures, or OS actions can manifest differently. Inspect logs and system evidence before drawing conclusions.

Similarly, `UnsatisfiedLinkError` is normally a library linking/loading failure represented as a Java throwable; it does not necessarily mean the library caused memory corruption.

### 5.3. Fatal Error Log `hs_err_pid`

HotSpot typically creates a fatal error log file upon encountering a fatal error. The default filename usually looks like:

```text
hs_err_pid12345.log
```

The file can contain:

- JVM version, vendor, and operating system.
- Signal type or exception that caused the error.
- Failing thread and associated stack trace.
- A `Problematic frame` line helping identify the code region at crash time.
- Command line and selected system properties.
- Thread list, registers, native libraries, and memory info depending on platform.
- Where the JVM attempted to write a core dump, if applicable.

`Problematic frame` is an important clue, though it does not always pinpoint the root cause. Native code may have corrupted memory earlier; the crash appears only later when the JVM or another library touches the corrupted region.

You can specify the fatal error log location:

```bash
java -XX:ErrorFile=/var/log/acme/hs_err_pid%p.log -jar app.jar
```

`%p` is replaced by the process ID. The target directory must exist and the user running the JVM must have write permissions. If the JVM cannot write to the specified path, fallback behavior depends on implementation and platform; verify the actual file after running.

### 5.4. Core Dumps and Minidumps

Fatal error logs are plain text. A core dump on Unix-like OSes or a minidump on Windows additionally captures process state at crash time, potentially including memory regions, threads, and registers. This data is valuable when deep analysis with a debugger or native tooling is required.

On Linux, core dump creation depends on process limits, kernel configuration, and the service manager. Check the limit from the shell:

```bash
ulimit -c
```

In a test shell session, you can allow unlimited core dumps:

```bash
ulimit -c unlimited
```

Actual service settings may differ from an interactive shell; `core_pattern`, systemd-coredump, write permissions, and disk space also affect where dumps are stored. Do not assume core files always land in the working directory.

On Windows, Windows Error Reporting and system dump settings can provide minidumps or full dumps. Enabling and collecting them typically requires OS configuration or appropriate administrative privileges.

Core dumps may contain sensitive data from process memory: tokens, passwords, customer data, or request payloads. Restrict access permissions, encrypt at rest and in transit, and apply an appropriate retention policy.

## 6. Stopping Applications in a Controlled Way in Production

### 6.1. Graceful Stop Sequence

A Java service should have an explicit stop sequence:

1. Receive a stop request from the service manager or orchestrator.
2. Stop accepting new requests or messages.
3. Mark the instance as no longer taking traffic if health/readiness checks exist.
4. Wait for in-flight requests or tasks to finish within a configured time window.
5. Close executors, connection pools, clients, and shared resources in order.
6. Flush logs and complete required cleanup operations.
7. Exit the JVM with an appropriate status.

This sequence should be implemented at the application/framework layer and wired to a shutdown hook as the final trigger mechanism. Many server frameworks already have dedicated lifecycle callbacks; use those mechanisms to stop the server and dependencies in an order the framework understands.

### 6.2. Grace Periods and Forced Kills

Operational environments usually wait only for a finite duration. For example:

- Container runtime sends a stop signal first.
- Orchestrator waits for the termination grace period.
- If the process has not stopped before the deadline, the system sends a forced termination signal.

Therefore, total cleanup duration must be shorter than the grace period granted by the deployment system. If the application waits indefinitely, the hook may hang and still get force-killed.

Do not configure overly long per-component timeouts whose sum exceeds the deadline. Maintain one overall shutdown deadline and allocate time budgets across request draining, stopping executors, and closing connections.

### 6.3. Application-Level Signal Handling

Do not install custom native signal handlers for shutdown without a specific reason. On HotSpot, the JVM already manages the system signals it needs; improper interference can conflict with the runtime.

Applications should use shutdown hooks or framework lifecycle APIs. If remote control is needed, build a protected admin endpoint or IPC command to initiate graceful stop; the service manager remains responsible for timeouts and force kills if the sequence fails to finish.

### 6.4. A Note on SIGQUIT and Thread Dumps

On Unix-like HotSpot, `SIGQUIT` is typically used to request printing a thread dump to standard error/logs without terminating the process:

```bash
kill -QUIT <pid>
```

This is a standard HotSpot diagnostic behavior and should not be confused with `SIGTERM` or `SIGKILL`. Exact behavior can differ across platforms and JVMs. Use supported tools like `jcmd` whenever possible.

## 7. Tools and Evidence for Investigation

### 7.1. When Application Shutdown Is Slow or Hung

If the process stays alive during shutdown, capture a thread dump to see which hook or thread is holding the JVM:

```bash
jcmd <pid> Thread.print -l
```

You can use `jstack -l <pid>` if tools and permissions allow. Look for signs such as:

- Thread `application-shutdown` waiting on a lock or condition.
- Executor workers that have not stopped.
- Threads waiting on I/O or network timeouts.
- Deadlocks between cleanup components.
- A hook waiting for another thread while that thread waits on the hook.

A thread dump reflects state only at the instant captured. If the problem is intermittent, capture several dumps briefly apart to compare stacks and states.

### 7.2. When a JVM Native Crash Occurs

Collect:

- `hs_err_pid*.log`.
- Core dump/minidump if the system was configured to produce one.
- Application logs right before crash time.
- JDK version, CPU architecture, OS, and loaded native libraries.
- Command line, JVM flags, and relevant environment variables.
- Recent changes to JNI/native dependencies or the JDK.

Locate fatal error logs by checking the directory configured in `-XX:ErrorFile`, the working directory, and fallback paths reported by the JVM in logs. Do not look only inside the project directory if the application runs under a service account or container.

### 7.3. Using Java Flight Recorder to Capture Pre-Incident Context

Java Flight Recorder (JFR) can record runtime events such as threads, allocations, lock contention, GC, and certain JVM events. If a recording was running before the crash, persisted data or periodic dumps can help explain what happened beforehand.

Example starting a recording at launch:

```bash
java -XX:StartFlightRecording=name=runtime,filename=/var/log/acme/runtime.jfr,dumponexit=true -jar app.jar
```

`dumponexit=true` requests writing the recording when the JVM exits via paths supported by the feature. Do not assume JFR is always flushed completely on force kills or native crashes. For critical systems, consider continuous recordings with periodic dumps, and verify file write permissions and disk capacity.

### 7.4. Do Not Use Exit Codes as Sole Evidence

Exit codes are a useful signal for service managers and pipelines, but insufficient to determine root cause:

- `0` usually indicates successful termination.
- Non-zero codes can result from explicit `System.exit`, launcher errors, startup failures, or internal conventions.
- Signaled processes may be represented by shells using special codes, commonly `128 + signal` in some Unix shells.
- Windows has different exit status conventions; do not interpret Windows codes using Unix rules.

Correlate exit codes with JVM logs, application logs, OS events, and orchestrator status.

## 8. Triage Workflow for a Java Process Termination

When receiving a report that "the application stopped by itself," gather evidence in order:

### Step 1: Confirm whether the process terminated or merely stopped serving

Check the PID, service status, health checks, and logs. The application might still be alive while server threads stopped or the listener stopped accepting connections.

### Step 2: Record timestamps and exit status

Collect timestamps from the service manager, container/orchestrator, and application. Record any exit code or signal information. Avoid inferring the cause from a single number alone.

### Step 3: Look for signs of orderly shutdown

Search logs for events like:

- Stopping acceptance of new requests.
- Beginning request or message draining.
- Shutdown hook invocation.
- Closing of executors and connection pools.
- Framework reporting context stopped.
- Application writing its final shutdown message.

If these steps appear in a coherent sequence, the JVM likely went through orderly shutdown. However, final log lines can still be lost if unflushed or if the process exited immediately afterward.

### Step 4: Look for evidence of forced termination

Check:

- Did the orchestrator exhaust its grace period and force-kill?
- Did an administrator or script send a kill signal?
- Did the kernel record the OOM killer terminating the process?
- Did the service manager report a timeout, restart policy, or stop timeout?
- Is there an abrupt gap in logs with no shutdown sequence?

On Linux, distinguish a Java heap `OutOfMemoryError` from the kernel OOM killer. The kernel OOM killer can terminate the process directly, typically with no Java exception or shutdown hook. Inspect kernel/system logs and container events to confirm.

### Step 5: Look for evidence of a native crash

Search for `hs_err_pid*.log`, core dump/minidump, messages with `SIGSEGV`, `SIGBUS`, `EXCEPTION_ACCESS_VIOLATION`, `Problematic frame`, or native library errors. If found, cross-check the native libraries and JDK version reported.

### Step 6: Reproduce and collect targeted data

If JNI or a native library is suspected, build a minimal reproduction and compare across library/JDK versions in a controlled environment. If a hung shutdown is suspected, capture multiple thread dumps while the process is alive. If runtime or GC issues are suspected, enable JFR/GC logging per an observation plan before reproducing.

## 9. Example Analysis of Three Scenarios

### Scenario A: Service stops and logs complete cleanup

Logs:

```text
10:00:00.100 Received stop request
10:00:00.110 Stop accepting new requests
10:00:01.400 In-flight requests drained
10:00:01.450 Executor terminated
10:00:01.500 Database pool closed
10:00:01.510 Shutdown complete
```

Interpretation: the service appears to have received a stop request and executed cleanup. Cross-check the exit code and service manager status to confirm normal process termination.

### Scenario B: No shutdown logs; orchestrator reports force kill

Deployment events show the process received a stop request, did not exit within the grace period, and was subsequently forcibly terminated.

Interpretation: this is forced termination. Find why shutdown dragged out using thread dumps if reproducible; check request draining, executors, hooks, network timeouts, and deadlocks. Do not expect shutdown hooks to have completed on the force-killed run.

### Scenario C: Fatal error log points to a native frame

The fatal error log shows information similar to:

```text
# A fatal error has been detected by the Java Runtime Environment
# SIGSEGV (0xb) at pc=...
# Problematic frame:
# C  [libnativecodec.so+...]
```

Interpretation: the JVM reported a fatal signal with a problematic frame in a native library. This is evidence to investigate `libnativecodec.so`, ABI compatibility, JNI contracts, and input data. However, analyze the core dump and related stacks to confirm the root cause; the problematic frame line does not always prove the bug originated at that exact point.

## 10. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| When `main` returns, the JVM stops immediately | Living non-daemon threads can keep the JVM running. |
| Shutdown hooks always run when a process ends | Hooks run only during orderly shutdowns the JVM gets a chance to execute. |
| `finally` guarantees cleanup when killed | Forced termination, power loss, or native crashes can bypass `finally`. |
| `System.exit` only stops the calling thread | It requests terminating the entire JVM via the shutdown sequence. |
| `Runtime.halt` is the same as `System.exit` | `halt` skips shutdown hooks and the normal shutdown sequence. |
| A Java exception is a native crash | Java exceptions and native memory access faults are different failure classes. |
| Having an `hs_err_pid` proves JNI is at fault | The bug may be in the JVM, JIT, native library, or platform interaction; investigate further. |
| A non-zero exit code proves the process crashed | An application can intentionally return a non-zero code during an orderly exit. |
| Shutdown hooks are where all critical data is saved | Hooks are best-effort; critical data must be persisted durably during normal operation. |

## 11. Operations and Investigation Checklist

**Before deployment**

- Define exit codes and how the service manager interprets them.
- Provide lifecycle callbacks to stop accepting requests and drain work.
- Register a simple shutdown hook with timeouts and no dependency on other hooks' ordering.
- Verify executors, connection pools, and clients can shut down safely.
- Configure a sufficiently long yet finite grace period.
- Ensure critical logs and business data are persisted durably before shutdown.
- Configure where fatal error logs are written and verify write permissions.
- Review core dump/minidump settings and sensitive data protection policies.
- For applications with JNI, manage native library builds per OS/CPU.

**When an incident occurs**

- Record PID, timestamps, exit code, and signal if available.
- Collect application, service manager, container, and OS logs.
- Look for shutdown hook/lifecycle logs to identify orderly shutdown.
- Look for evidence of timeouts, force kills, or the OOM killer.
- Search for `hs_err_pid*.log`, core dumps, or minidumps when a native crash is suspected.
- If the process stays alive with a hung shutdown, run `jcmd <pid> Thread.print -l`.
- For pre-incident context, inspect saved JFR recordings and GC logs.
- Do not conclude based solely on missing final logs or a single exit code.

## 12. Key Takeaways

Orderly shutdown is the path where the JVM can run shutdown hooks and give the application an opportunity to close resources. Forced termination is when the OS or process manager terminates the process before cleanup completes. A native crash is a fatal fault in the JVM or native code, typically requiring fatal error logs and dumps to investigate.

In operations, design graceful shutdown at the application level, align timeouts with the grace period, and persist critical data durably while the application is running. When a process disappears, classify the event using shutdown logs, exit status, OS/orchestrator events, `hs_err_pid`, and dumps. Properly distinguishing these three termination modes avoids mistaking a normal stop for a runtime failure, and directs investigation to the right layer: Java, JVM, native, or operating system.
