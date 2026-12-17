# System.exit(), Runtime.halt(), and Process Exit Codes

A Java application can terminate in several ways. The `main` method returns, the last non-daemon thread finishes, the program calls `System.exit(status)`, or the JVM receives an external shutdown request. In orderly shutdown cases, the JVM runs registered shutdown hooks before exiting the process. If `Runtime.halt(status)` is called, the JVM stops forcibly and bypasses the normal shutdown sequence.

Both `System.exit()` and `Runtime.halt()` can terminate a Java process, yet their cleanup behavior differs drastically. Choosing the wrong way to terminate can lose unflushed data, leave transactions incomplete, fail to release application resources, or cause monitoring systems to receive the wrong exit code. This lesson explains the shutdown sequence, how to use exit codes, and how to design a controlled application stop procedure.

## 1. When Does the JVM Terminate on Its Own?

A typical Java process has a main thread that invokes the `main` method, but the moment `main` returns is not necessarily when the JVM terminates.

The JVM keeps running as long as at least one non-daemon thread remains active. For example, a server may create listener threads or an executor to handle requests. After `main` returns, those threads keep the process alive. When all non-daemon threads finish, the JVM starts the normal shutdown process.

Daemon threads do not keep the JVM alive. They typically serve background work and may be terminated when the JVM finishes shutdown. Therefore, do not place work requiring guaranteed completion—such as writing critical data or completing transactions—on a daemon thread without an explicit awaiting mechanism.

Common situations that can initiate normal shutdown:

- The `main` method has returned and no non-daemon threads remain running.
- An application thread calls `System.exit(status)` or `Runtime.getRuntime().exit(status)`.
- The JVM receives an orderly termination request from the environment, such as a `SIGTERM` signal on Unix-like systems when the JVM launcher handles that signal via its shutdown mechanism.
- An operator stops the application through a process manager or deployment platform, if that request translates into a signal the JVM can handle.

Not every way of stopping a process gives the JVM a chance to shut down. For instance, `SIGKILL` on Linux or equivalent forced termination commands on an OS do not give the JVM an opportunity to run shutdown hooks.

## 2. How Does Normal Shutdown Work?

When the JVM begins an orderly shutdown, it runs registered shutdown hooks. Hooks are previously created threads that have not yet been started. The JVM starts them during the shutdown phase; after the hooks finish, the JVM completes termination.

~~~mermaid
flowchart TD
    A["Shutdown condition triggered"] --> B["JVM enters shutdown state"]
    B --> C["Launch shutdown hooks"]
    C --> D["Hooks run concurrently"]
    D --> E{"All hooks finished?"}
    E -- "No" --> D
    E -- "Yes" --> F["JVM completes shutdown"]
    F --> G["Process exits and returns exit code"]
    H["Runtime.halt(status)"] --> I["Forced stop"]
    I --> J["Does not run or wait for hooks"]
~~~

This is a conceptual model. In practice, shutdown hooks can run concurrently with one another and coexist with remaining application threads. The JVM does not guarantee ordering among hooks. If a hook hangs or waits indefinitely, normal shutdown may never finish.

### What are shutdown hooks for?

Hooks are suitable for final process-level cleanup work, such as:

- Stopping acceptance of new requests.
- Signaling workers or executors to stop accepting new work.
- Waiting for in-flight tasks to finish within a finite time window.
- Flushing logs or buffered data when the library provides an appropriate API.
- Closing shared application resources.
- Recording exit status or emitting final metrics.

A shutdown hook is an extra safety layer. Applications should close resources within normal control flow using `try-with-resources`, `close()`, or framework lifecycle APIs. Do not rely solely on hooks to close every file, socket, and database connection.

## 3. Registering and Executing Shutdown Hooks

Use `Runtime.getRuntime().addShutdownHook(Thread)` to register a hook:

~~~java
public class ShutdownHookExample {
    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Cleaning up before JVM stops");
                // Close or flush shared resources here.
            }, "application-shutdown")
        );

        System.out.println("Application is running");
    }
}
~~~

When `main` returns and no non-daemon threads remain, the JVM begins shutdown, runs the hook, and exits. The hook is not invoked as a sequential callback inside `main`; the JVM starts it on its own thread during the shutdown phase.

### Important rules for hooks

- **Order is not guaranteed:** multiple hooks can run concurrently. If step B depends on step A, coordinate that dependency inside a single hook or use explicit synchronization.
- **Must terminate:** the JVM waits for hooks to finish during normal shutdown. A hook waiting indefinitely can keep the process alive forever.
- **No late registration:** once shutdown has started, adding a new hook fails with `IllegalStateException`.
- **Do not call `System.exit()` from a hook:** that call may wait for the current shutdown sequence, while the JVM is waiting for the hook itself to finish. That can cause a deadlock.
- **Do not rely on hooks to finish long-running work:** bound wait times and define a fallback policy if workers do not stop on time.
- **Do not assume every service is still available:** ordering among hooks is undefined, so one hook must not assume another hook has not already closed a dependency.

You can unregister a hook before shutdown begins using `removeShutdownHook(thread)`. This is useful when a component has been stopped explicitly while the application is still running; once shutdown has started, removing hooks is no longer possible.

## 4. System.exit(status): Requesting an Orderly JVM Shutdown

`System.exit(status)` is the standard API to terminate an application and return a status code to the operating system. Under the hood, this method delegates the request to `Runtime.getRuntime().exit(status)`.

~~~java
System.exit(0);  // Exit with conventional success status code.
System.exit(1);  // Exit with conventional error status code.
~~~

When called, the JVM initiates the shutdown sequence. Registered shutdown hooks are started and the JVM waits for them to finish before exiting normally. When called from an application thread, `System.exit` does not return control to that thread under normal termination flow.

### System.exit is not equivalent to return

When a method returns through normal Java control flow, `finally` blocks execute and resources in `try-with-resources` are closed according to language rules. When `System.exit` is called, the JVM initiates process-wide shutdown; the calling thread's stack is not unwound like a normal return. Therefore, you cannot rely on `finally` or `close()` positioned after a `System.exit` call for cleanup.

The following example does not guarantee `finally` will run:

~~~java
try {
    System.exit(2);
} finally {
    System.out.println("Cannot rely on this finally block");
}
~~~

If a resource must be closed before exiting, close it prior to calling `System.exit`, or manage the resource lifecycle with `try-with-resources` before deciding the exit code.

### When should System.exit be used?

`System.exit` fits best at the boundary of a standalone application, especially CLI programs that must return an exit code to the calling shell or system. It can also be used when the application actively determines it cannot continue operating.

Do not call `System.exit` from shared libraries, plugins, or business code embedded inside a server. Those components usually do not own the entire process. If a library calls `System.exit`, it can terminate the host server, test runner, or other applications sharing the JVM. Return an error result or throw an exception so the launch layer can decide what action to take.

## 5. Runtime.halt(status): Forcibly Stopping the JVM

`Runtime.getRuntime().halt(status)` instructs the JVM to stop immediately. This method bypasses the orderly shutdown sequence:

- Does not run shutdown hooks that have not been started.
- Does not wait for currently running shutdown hooks to finish.
- Does not guarantee flushing logs, buffers, or application data.
- Does not guarantee execution of `finally` blocks or `try-with-resources`.
- Does not allow workers handling requests to finish per application shutdown flow.

The operating system still reclaims process-bound resources after the process exits, such as memory and OS handles. However, that is not equivalent to the application finishing data writes, committing transactions, or sending protocol close frames. A file may be closed at the OS level while buffered application data was never written; a transaction may be left incomplete.

### When might Runtime.halt appear?

This is a specialized API that should only be considered in very narrow operational scenarios, such as an emergency mechanism to terminate the JVM when a shutdown hook is stuck and the process must end so a supervisor can restart it. In most applications, `System.exit` or the framework's graceful shutdown procedure is the appropriate choice.

Do not use `halt` as a normal substitute for stopping executors, closing sockets, or releasing resources. It forfeits cleanup opportunities and can leave data in an inconsistent state.

## 6. Comparing System.exit and Runtime.halt

| Behavior | `System.exit(status)` / `Runtime.exit(status)` | `Runtime.halt(status)` |
|---|---|---|
| Initiates orderly shutdown | Yes | No |
| Runs unstarted shutdown hooks | Yes | No |
| Waits for hooks to finish | Yes, during normal shutdown | No |
| Guarantees `finally` in calling thread | No | No |
| Guarantees closing Java resources | Only if hooks or cleanup logic do so | No |
| Returns status code to OS | Yes | Yes |
| Forcefulness | Terminates after shutdown sequence | Forced immediate stop |

Note: shutdown hooks run only when the JVM has an opportunity to begin an orderly shutdown. If the process is forcibly killed, loses power, or suffers a severe JVM crash, hooks may not run even if the application registered them.

## 7. What Is a Process Exit Code?

An exit code (exit status) is a numeric value returned by a process upon termination. The operating system passes this status to the parent process or invoking environment. Shells, deployment scripts, CI pipelines, schedulers, and process supervisors can use the exit code to decide the next step.

Common conventions:

| Code | Common meaning |
|---|---|
| `0` | Success |
| Non-zero | Error or unsuccessful outcome |
| `1` | General error by application convention |
| `2` | Invalid syntax or input arguments by application convention |
| Other codes | Can represent specific application-defined error categories |

Except for certain shell and tool conventions, Java does not enforce a standard meaning for every non-zero code. Applications should document their own exit code table so scripts and monitoring systems interpret results consistently.

### Exit codes across operating systems

Java accepts an `int` parameter, but how the operating system represents and delivers exit status is platform-dependent:

- On Unix-like systems, normal exit status observed by shells is typically in the range 0–255. Shells may also apply specific conventions to represent a process terminated by a signal.
- On Windows, a process exit code is typically represented as a 32-bit value in process status.
- Intermediate tools, shells, container runtimes, or supervisors may normalize or transform status codes before reporting them to the caller.

Therefore, for cross-platform compatibility, use small, non-negative codes with documented meanings. Do not rely on arbitrary `int` values being preserved intact across all shells and operating systems.

## 8. Designing Exit Codes for CLI Applications

A CLI application should have an exit-code decision layer. This layer classifies failures and exits the process after required work has been closed.

~~~java
public class ImportTool {
    public static void main(String[] args) {
        int status;

        try {
            runImport(args);
            status = 0;
        } catch (IllegalArgumentException e) {
            System.err.println("Invalid arguments: " + e.getMessage());
            status = 2;
        } catch (Exception e) {
            System.err.println("Could not complete import: " + e.getMessage());
            status = 1;
        }

        if (status != 0) {
            System.exit(status);
        }
    }

    private static void runImport(String[] args) throws Exception {
        // Perform work and close resources before returning.
    }
}
~~~

In the example, the success path lets `main` return naturally; error codes are returned via `System.exit`. In a real program, `runImport` should use `try-with-resources` for files, streams, connections, and closeable resources. If you choose to call `System.exit(0)` on success as well, ensure all cleanup has completed before that call.

A simple code table helps shell scripts handle results:

| Example code | Meaning in ImportTool | Caller script action |
|---|---|---|
| `0` | Import completed | Mark job as succeeded. |
| `1` | Error while reading or writing data | Record failure and alert operations. |
| `2` | Missing or invalid arguments | Show usage instructions; do not auto-retry. |
| `3` | Dependent service unavailable | May retry according to bounded policy. |

These codes are illustrative application conventions, not universal JVM standards.

## 9. Reading Exit Codes from Shells and Parent Processes

### Bash on Linux or macOS

After running a process, the shell stores the exit code of the most recent command in the special variable `$?`:

~~~bash
java -jar import-tool.jar input.csv
status=$?

echo "Exit code: $status"
if [ "$status" -eq 0 ]; then
  echo "Import succeeded"
else
  echo "Import failed"
fi
~~~

Save `$?` immediately after the command being checked because any subsequent command overwrites its value.

### PowerShell on Windows

For directly executed native processes, PowerShell stores the exit code in `$LASTEXITCODE`:

~~~powershell
java -jar import-tool.jar input.csv
$status = $LASTEXITCODE
Write-Output "Exit code: $status"
~~~

### Windows Command Prompt

In CMD, the latest exit code can be read using `%ERRORLEVEL%`:

~~~bat
java -jar import-tool.jar input.csv
echo Exit code: %ERRORLEVEL%
~~~

When placing commands in batch files, pay attention to variable expansion timing and `if` blocks; in some constructs, delayed expansion may be needed.

### Parent Java process reading child process results

If Java launches another process using `ProcessBuilder`, it can read the exit code after the child process exits:

~~~java
Process process = new ProcessBuilder("java", "-jar", "worker.jar")
    .inheritIO()
    .start();

int status = process.waitFor();
System.out.println("Worker exit code: " + status);
~~~

`waitFor()` waits for the child process to finish and returns its exit code. Calling `exitValue()` before the child finishes can throw `IllegalThreadStateException`. In server applications, avoid waiting for child processes on request-handling threads if execution duration is unbounded; manage timeouts and destroy processes when policy requires.

## 10. Graceful Shutdown for Java Services

For long-running services, orderly shutdown typically consists of these steps:

1. Stop accepting new work.
2. Notify the load balancer or service registry that the instance is no longer accepting requests.
3. Give in-flight requests and tasks a time window to finish.
4. Close executors, connection pools, clients, and shared resources.
5. Flush logs or required state.
6. Exit the process with an appropriate status code.

A shutdown hook can serve as the entry point for this sequence:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class ServiceLifecycle {
    private final ExecutorService workers;
    private final Server server;

    public ServiceLifecycle(ExecutorService workers, Server server) {
        this.workers = workers;
        this.server = server;
    }

    public void registerShutdownHook() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                server.stopAcceptingRequests();
                workers.shutdown();

                try {
                    if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                        workers.shutdownNow();
                    }
                } catch (InterruptedException e) {
                    workers.shutdownNow();
                    Thread.currentThread().interrupt();
                }

                server.close();
            }, "service-shutdown")
        );
    }
}
~~~

This is an illustrative skeleton; `Server` is an application-defined type. In production implementations, ensure `server.close()` is also called if awaiting workers throws an error, apply timeouts at each stage, and follow dependency closing order. If the server framework already provides a lifecycle manager, use that mechanism rather than creating a competing custom hook.

### Graceful shutdown requires time bounds

If an application waits for requests forever, the shutdown hook may never finish. Services generally need an overall deadline for stopping. This deadline must be shorter than the grace period granted by the container or supervisor.

For example, if the platform waits 30 seconds before a forced kill, the application might allocate 20 seconds to drain requests and 5 seconds to close resources, keeping a buffer. Specific numbers must be based on SLAs, request processing times, and deployment policy.

## 11. Shutdown Hooks Are Not a Data Durability Guarantee

Shutdown hooks are helpful, but they are not durable transactions. The following situations can prevent hooks from running or completing:

- JVM crash due to native errors, fatal runtime errors, or hardware faults.
- Process receiving `SIGKILL` or being forcibly terminated.
- Host or container shutting down abruptly, power failure, or kernel crash.
- A hook deadlocking, waiting indefinitely, or throwing errors that leave cleanup incomplete.
- `Runtime.halt()` being called.

If data must survive any type of failure, use durable storage mechanisms: transactions, write-ahead logs, checkpoints, idempotent operations, or message acknowledgments. Hooks can help flush data during an orderly shutdown, but they do not replace durability design.

Do not rely on finalizers or `Cleaner` to ensure resources are released promptly at shutdown. GC-based cleanup mechanisms have non-deterministic execution timing; during forced shutdown, they may not run at all.

## 12. Diagnosing Why a Process Exited

When a JVM disappears from the system, distinguish among:

- Normal application exit after no non-daemon threads remained.
- Explicit `System.exit(status)` call by the application.
- `Runtime.halt(status)` call by the JVM or a library.
- JVM crash causing the OS to terminate the process.
- Stop signal sent by a supervisor or operator.
- Kernel/container OOM killer terminating the process for exceeding memory limits.

Useful evidence sources:

| Source | What it can reveal |
|---|---|
| Application logs | Why the application decided to stop, errors before shutdown, logs from hooks. |
| Exit code | Process status code reported to the parent process or shell. |
| GC logs / JFR | JVM activity near termination time, if data was written in time. |
| `hs_err_pid*.log` | Crash report details when the JVM managed to write an error file. |
| Container / supervisor events | Stop signals, restarts, OOM kills, timestamps, and exit status. |
| OS event logs / journal | Process termination events, signals, kernel or service manager records. |

Do not infer the cause from the exit code alone. An application may return code 1 by internal convention, while a signaled process may be represented by a different value by the shell. Correlate the exit code with logs, supervisor events, and actual timestamps.

### Inspection commands

On Linux:

~~~bash
# Run the application and capture the exit code
java -jar service.jar
status=$?
printf 'exit=%s\n' "$status"

# View service logs with systemd if managed as a service
journalctl -u my-java-service --since "10 minutes ago"

# View container exit status and OOMKilled state with Docker
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}} {{.State.FinishedAt}}' my-container
~~~

On Windows, check exit codes with `$LASTEXITCODE` in PowerShell or `%ERRORLEVEL%` in CMD; Event Viewer and service manager logs can provide additional context on why the process stopped.

## 13. Common Design Mistakes

| Design | Consequence | Improvement |
|---|---|---|
| Calling `System.exit` from a library | Can terminate the entire host process | Return an error result or throw an exception to the caller. |
| Calling `System.exit` inside a `finally` block before closing resources | Subsequent cleanup steps do not run | Close resources first; decide exit status at the outermost layer. |
| Hook waiting indefinitely for workers | JVM never finishes shutting down | Set a deadline and a timeout strategy. |
| Multiple hooks depending on implicit order | Cleanup runs out of order or races | Consolidate dependent steps into one lifecycle coordinator. |
| Using `Runtime.halt` as a normal stop method | Bypasses hooks, flushing, and resource closing | Use graceful shutdown; reserve halt for explicitly designed emergency paths. |
| Returning code 0 when a job fails | CI, scheduler, or supervisor misinterprets failure as success | Standardize exit codes and verify all error branches. |
| Relying on shutdown hooks for data durability | Data loss on crash or forced kill | Use transactions, checkpoints, and durable writes. |

## Key Takeaways

`System.exit(status)` initiates an orderly shutdown and runs shutdown hooks; `Runtime.halt(status)` stops forcibly and skips hooks. Returning from `main` only terminates the main thread; the JVM keeps running if non-daemon threads remain. Exit codes help parent processes, shells, and operational systems understand execution outcomes, though exact conventions must be defined by the application and can undergo platform-specific translation.

Close resources in normal control flow, use shutdown hooks for time-bounded final cleanup, and reserve `System.exit` for the layer that owns the process lifecycle. Reserve `Runtime.halt` for exceptional forced-stop scenarios where skipping cleanup is an accepted risk.
