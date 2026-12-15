# Timeouts, Interruption, and Process Termination Policies

When Java launches an operating system program, the child process's lifecycle is independent of the lifecycle of the thread waiting on it. `waitFor()` only waits for the process to terminate; a timeout does not automatically stop the process; interruption also does not automatically send a termination signal to the child process. The application must explicitly choose a policy when time runs out or when the thread is interrupted: continue waiting, request normal termination, force termination, or intentionally leave the process running in the background.

In current Java code, use `ProcessBuilder` to create processes, `Process` to manage processes launched by the application, and `ProcessHandle` to observe/control processes at the operating system level. `Process.waitFor(Duration)` has been available since JDK 24; `Process` implements `AutoCloseable` starting in JDK 26, allowing resource management via try-with-resources. These APIs continue to be available in JDK 27 and are neither preview nor incubator.

## 1. Creating a Process and Waiting for Termination

`ProcessBuilder.start()` is the current way to create a process. Each command argument should be a separate element; avoid concatenating an entire command into an arbitrary shell string.

```java
import java.io.IOException;

Process process = new ProcessBuilder("java", "-version").start();
int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Process completed successfully");
} else {
    System.err.println("Process exited with code " + exitCode);
}
```

Commonly used wait methods:

| API | Result | When to use |
| --- | --- | --- |
| `waitFor()` | Returns exit code after the process terminates | Need to wait indefinitely |
| `waitFor(long, TimeUnit)` | `true` if process terminated within deadline; `false` if timed out | Project requires JDK 8+ compatibility |
| `waitFor(Duration)` | `true` if process terminated within deadline; `false` if timed out | Concise syntax on JDK 24+ |
| `onExit()` | `CompletableFuture<Process>` completing when the process terminates | Need callbacks or asynchronous pipelines |
| `exitValue()` | Current exit code | Call only after the process has terminated |

By common convention, exit code `0` indicates success and a non-zero value indicates an error. This is a convention of the child program; the specific meaning of each code depends on the launched program.

`exitValue()` throws `IllegalThreadStateException` if the process is still running. If you need a bounded wait, use `waitFor(Duration)` and read the exit code only when the method returns `true`.

## 2. Timeout Only Ends the Wait

Example:

```java
boolean finished = process.waitFor(Duration.ofSeconds(10));

if (finished) {
    System.out.println("Exit code: " + process.exitValue());
} else {
    System.out.println("Deadline elapsed; process is still running");
}
```

If `false` is returned, the calling thread is released while the child process continues running. `waitFor(Duration)` does not automatically call `destroy()` or `destroyForcibly()`.

This matters when a timeout is used as a business deadline. After time expires, the application must decide for itself:

- Continue monitoring the process if the work is still valuable.
- Send a normal termination request and wait an additional grace period.
- Forcibly stop it if the process does not exit within the grace period.
- Transfer process management to a service manager if it is designed to run independently.

Do not use `isAlive()` as a busy-wait mechanism in a loop. `waitFor(Duration)` or `onExit()` expresses intent more clearly and avoids hand-written polling.

## 3. Interruption Does Not Automatically Stop the Child Process

`waitFor()` and its timeout overloads throw `InterruptedException` when the waiting thread is interrupted. The exception ends the wait operation; the child process itself is not stopped by that event.

Example:

```java
try {
    int exitCode = process.waitFor();
    System.out.println("Exit code: " + exitCode);
} catch (InterruptedException e) {
    // Thread stopped waiting; the process may still be running.
    throw e;
}
```

When `InterruptedException` is thrown, the thread's interrupt status is cleared. If the current layer can propagate the exception upward, it is usually best to propagate it so the caller decides how to handle it. If catching the exception without propagating it, restore the status with `Thread.currentThread().interrupt()`.

Before leaving the method, there must be a clear policy for the child process. If the process must stop along with the parent thread's work, send a stop request or terminate the process in the interruption handling branch. If intentionally leaving the process running, ensure another component remains responsible for monitoring and reaping it.

## 4. How Do `destroy()` and `destroyForcibly()` Differ?

`Process.destroy()` requests the operating system to terminate the process. Whether the behavior is normal/graceful depends on the implementation and platform. On some platforms, this operation may terminate the process immediately.

`supportsNormalTermination()` indicates whether the implementation of `destroy()` supports normal termination:

```java
if (process.supportsNormalTermination()) {
    process.destroy(); // Requests normal stop on supporting implementations
} else {
    process.destroyForcibly(); // Implementation lacks normal termination
}
```

`destroyForcibly()` requests a forcible stop. For processes created by `ProcessBuilder.start()`, the implementation must perform forcible termination. However, the process may still be observed as alive briefly after the call; wait using `waitFor()` or `onExit()` to confirm.

| Method | Meaning | Key points to remember |
| --- | --- | --- |
| `destroy()` | Requests process termination | Gracefulness depends on OS/implementation |
| `destroyForcibly()` | Requests forcible termination | Does not guarantee the process disappears instantaneously |
| `supportsNormalTermination()` | Checks normal termination capability of `destroy()` | May differ across Windows, Linux, macOS, and implementations |
| `waitFor()` | Waits for the process to actually terminate | Use after destroy to confirm |

Do not assume `destroy()` is always equivalent to SIGTERM or always runs the child program's shutdown hooks. The Java API lets the implementation and operating system determine how to deliver the termination request.

## 5. Three-Step Policy: Deadline, Graceful Stop, Force Stop

A common policy for short-lived processes is:

1. Wait for the process to finish within the business deadline.
2. If time expires, call `destroy()` and wait an additional grace period.
3. If still not terminated, call `destroyForcibly()` and wait for termination.

Complete example on JDK 26+:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.Objects;

record ProcessResult(boolean timedOut, int exitCode) {}

static ProcessResult runWithPolicy(
        List<String> command,
        Duration timeout,
        Duration gracePeriod
) throws IOException, InterruptedException {

    Objects.requireNonNull(command);
    Objects.requireNonNull(timeout);
    Objects.requireNonNull(gracePeriod);

    if (timeout.isNegative() || gracePeriod.isNegative()) {
        throw new IllegalArgumentException("Durations must not be negative");
    }

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD);

    try (Process process = builder.start()) {
        try {
            if (process.waitFor(timeout)) {
                return new ProcessResult(false, process.exitValue());
            }

            // Deadline elapsed: request normal termination if supported by platform.
            process.destroy();

            if (!process.waitFor(gracePeriod)) {
                // Grace period elapsed: request forcible stop then confirm.
                process.destroyForcibly();
                process.waitFor();
            }

            return new ProcessResult(true, process.exitValue());
        } catch (InterruptedException e) {
            // Policy here: interruption terminates the child process.
            process.destroyForcibly();
            throw e;
        }
    }
}
```

`ProcessResult.timedOut` indicates that the initial deadline elapsed, even if the process subsequently exited normally during the grace period. `exitCode` indicates the final exit code.

The example uses `Redirect.DISCARD` to avoid creating stdout/stderr pipes that the parent program does not read. If logs must be saved, replace with `redirectOutput(File)` and `redirectError(File)`. If output must be captured in Java, read stdout and stderr concurrently or merge stderr into stdout with `redirectErrorStream(true)`; waiting for the process before consuming pipes can fill buffers and cause deadlocks.

In the interruption branch, the code calls `destroyForcibly()` and propagates the exception. `try-with-resources` calls `Process.close()` to close streams and wait for the process to terminate. On JDK 26+, if `close()` itself is interrupted while waiting, it continues forcibly stopping and waiting for process exit, then restores the interrupt status.

## 6. `Process.close()` and try-with-resources Since JDK 26

Starting in JDK 26, `Process` implements `AutoCloseable`. When `close()` is called, Java:

1. Closes the process's readers/writers and streams.
2. Waits for the process to terminate.
3. If the thread is interrupted while waiting, the process is forcibly stopped; `close()` continues waiting until the process terminates and then restores the interrupt status.

Example:

```java
try (Process process = new ProcessBuilder("my-command", "--version")
        .redirectErrorStream(true)
        .start()) {

    try (var reader = process.inputReader()) {
        reader.lines().forEach(System.out::println);
    }

    int exitCode = process.waitFor();
    if (exitCode != 0) {
        throw new IllegalStateException("Command failed: " + exitCode);
    }
}
```

`close()` reclaims streams and waits for the process; it does not replace a deadline/grace-period policy. If the process does not exit when stdin is closed, `close()` may continue waiting. Call `destroy()`/`destroyForcibly()` according to application policy before closing if you need to guarantee a stop request.

If the exit code or output is important, read output and wait for the process before `close()`. `close()` discards unread contents of stdout/stderr. Output data must be consumed before closing the resource.

## 7. `onExit()` for Asynchronous Processing

`Process.onExit()` returns a `CompletableFuture<Process>`. You can register a callback to handle process completion without blocking the current thread:

```java
Process process = new ProcessBuilder("my-command", "--version").start();

process.onExit().thenAcceptAsync(exited -> {
    int exitCode = exited.exitValue();
    System.out.println("PID " + exited.pid() + " exited with " + exitCode);
}, callbackExecutor);
```

The Future completes when the process terminates, regardless of whether the exit code is `0` or non-zero. If you need to know success or failure, check `exitValue()` inside the callback.

Canceling the future does not terminate the process:

```java
var exitFuture = process.onExit();
exitFuture.cancel(true); // Only cancels tracking via the future
// The process may still be running.
```

If you need to stop the process, you must call `destroy()` or `destroyForcibly()` on `Process`/`ProcessHandle`. Similarly, `exitFuture.get(timeout, unit)` only bounds how long to wait for the future; timing out does not automatically stop the process.

## 8. Process and ProcessHandle: Managing One Process or the Whole Process Tree

`Process` represents a process created by `ProcessBuilder.start()` or `Runtime.exec(...)`, and also provides streams to communicate with it. `ProcessHandle` represents an operating system process, allowing inspection of PID, status, info, and requesting termination.

```java
Process process = new ProcessBuilder("my-command").start();
ProcessHandle handle = process.toHandle();

System.out.println("PID: " + handle.pid());
System.out.println("Alive: " + handle.isAlive());
System.out.println("Command: " + handle.info().command().orElse("unknown"));
```

`ProcessHandle` can also be obtained from a PID via `ProcessHandle.of(pid)`, though PIDs can be reused by the operating system. Do not save a PID and assume it always represents the same process in the future. `ProcessHandle` is value-based; do not use an instance as a synchronization monitor with `synchronized`.

A process can spawn child or grandchild processes. `process.destroy()` controls the process represented by `Process`; do not assume all descendants are also stopped. You can obtain a subtree snapshot with:

```java
var descendants = process.descendants().toList();

// Request child processes in the snapshot to stop first.
descendants.forEach(ProcessHandle::destroy);
process.destroy();
```

If the grace period expires, you can send a force-stop request to that snapshot:

```java
descendants.forEach(ProcessHandle::destroyForcibly);
process.destroyForcibly();
```

`children()` and `descendants()` return a snapshot at the time of the query. Processes can spawn more children or terminate immediately after the snapshot is taken; thus, the snippet above is best-effort, not an atomic transaction guaranteeing all descendants stop. If strict process-tree control is needed, use operating system mechanisms such as process groups/sessions on Unix or Job Objects on Windows, or delegate management to a container/service manager.

## 9. Avoiding Deadlocks When Reading stdout and stderr

By default, stdout and stderr of a child process are connected to two pipes. The operating system only provides finite buffers. If the child program writes a lot of data to a pipe while Java is not reading, the buffer can fill up and the child blocks on write. If Java is simultaneously in `waitFor()`, both sides can wait on each other indefinitely.

Approaches to handle this:

- Use `redirectOutput()`/`redirectError()` to write directly to files.
- Use `Redirect.DISCARD` if contents are not needed.
- Use `redirectErrorStream(true)` to merge stderr into stdout and read one stream.
- If stdout and stderr must be kept separate, read both concurrently with two tasks/virtual threads and manage reader lifecycles.

Do not call both `getInputStream()` and `inputReader()` for the same stdout; the reader already buffers data from the stream and the two read paths will compete, making data unpredictable. The same rule applies to `getErrorStream()` and `errorReader()`.

## 10. JVM Shutdown Hooks Do Not Replace Process Management

`Runtime.addShutdownHook()` registers work to run when the JVM itself begins its shutdown sequence, such as via `System.exit()` or an external signal. Shutdown hooks run concurrently and order is not guaranteed. Hooks should be short, thread-safe, and must not wait indefinitely.

An application can register a hook to request stopping child processes when the JVM exits, but the hook still needs a timeout and force-stop policy. If a hook hangs, the JVM may fail to finish its shutdown sequence. `Runtime.halt()` terminates the JVM without running shutdown hooks; when the JVM is forcibly halted, `finally` and try-with-resources are also not guaranteed to run.

Therefore, managing child processes directly inside the component that owns them remains the primary approach. A shutdown hook is only a supplemental safeguard for normal JVM shutdown cases.

## 11. Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `waitFor(Duration)` returns `false` while process keeps running | Timeout only ends waiting | Call `destroy()` and wait a grace period; then `destroyForcibly()` if needed |
| Thread is interrupted while child keeps running | `InterruptedException` does not automatically stop the process | Choose a child cancellation policy in catch or explicitly transfer management |
| `exitValue()` throws `IllegalThreadStateException` | Read exit code before the process terminated | Wait for `waitFor()`/`onExit()` to complete first |
| `onExit().cancel(true)` while child keeps running | Cancel only affects the tracking future | Call `destroy()`/`destroyForcibly()` on the process |
| Application hangs when reading output | stdout/stderr pipe filled up or only one stream was read | Redirect, merge streams, or read concurrently |
| `destroy()` does not terminate process as expected | Behavior depends on OS/implementation | Check `supportsNormalTermination()` and use force stop after grace period |
| Child process stays alive after parent exits | Only root process was stopped; descendants have separate lifecycles | Use `ProcessHandle.descendants()` as best-effort or manage process groups/job objects |
| JVM hangs on shutdown | Shutdown hook waits indefinitely or child does not exit | Keep hooks short, with a deadline and force-stop policy |

## 12. Choosing a Policy by Workload Type

| Process type | Appropriate policy |
| --- | --- |
| Short command, result needed immediately | `waitFor(Duration)` with a deadline; read exit code after completion |
| Command that may hang or has external dependencies | Deadline → `destroy()` → grace period → `destroyForcibly()` |
| Long-running process, monitored asynchronously | `onExit()` to receive callbacks; keep a component managing the process and streams |
| Process spawning child processes | Track `ProcessHandle.descendants()` and use OS-level process groups/job objects when process-tree guarantees are needed |
| Interactive via stdin/stdout | Close stdin when done sending, read stdout/stderr concurrently, then wait for exit |
| Child service that must stop with the JVM | Manage lifecycle directly in the service; shutdown hook only supports cleanup with a deadline |

## Key Takeaways

- Use `ProcessBuilder` to create processes; avoid deprecated `Runtime.exec(String)` because it easily misparses commands.
- `waitFor(Duration)` has been available since JDK 24 and only returns `false` when the wait times out; it does not automatically stop the process.
- `InterruptedException` stops waiting; it does not automatically stop the child process.
- `destroy()` is platform-dependent; `destroyForcibly()` may also take time for the process to actually terminate.
- Common policy: deadline → graceful request → grace period → force stop → confirm exit.
- `Process.close()` implements `AutoCloseable` starting in JDK 26; closes streams and waits for the process, and if close is interrupted while waiting, force-stops and continues waiting.
- `onExit()` completes regardless of exit code; canceling the future does not stop the process.
- stdout/stderr pipes have finite buffers; you must redirect or read streams concurrently.
- `ProcessHandle.descendants()` is a snapshot and does not guarantee atomic management of the entire process tree.
- Shutdown hooks are supplemental cleanup for normal JVM shutdown, not a replacement for child process management.

## References

- [Process, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html) — `waitFor(Duration)`, `onExit`, `destroy`, `destroyForcibly`, and `close()` since JDK 26.
- [Process, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Process.html) — confirms process lifecycle APIs and behavior on JDK 27.
- [ProcessBuilder, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html) — creating processes, command arguments, and I/O redirection.
- [ProcessHandle, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html) — PID, children, descendants, onExit, and process control.
- [Handling Processes When They Terminate with the onExit Method](https://docs.oracle.com/en/java/javase/26/core/managing-processes-asynchronously-onexit-method.html) — handling process completion using `CompletableFuture`.
- [Runtime, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html) — shutdown sequence, shutdown hooks, `exit`, and `halt`.
