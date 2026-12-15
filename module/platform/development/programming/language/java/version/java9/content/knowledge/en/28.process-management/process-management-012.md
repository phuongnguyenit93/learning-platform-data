# Managing Wait Deadlines Along with Child Process Lifecycles

When a Java application launches a child process with `ProcessBuilder`, that process has a lifecycle independent of the Java thread managing it. The process may run longer than expected, wait for input, hang while writing output, or persist after the parent application's patience for waiting runs out.

Safe process management requires coordinating three things: **setting wait deadlines**, **deciding how to request termination**, and **confirming the process actually terminated**. Java provides `Process.waitFor(timeout, unit)`, `destroy()`, `destroyForcibly()`, `isAlive()`, and since Java 9 `Process.onExit()` and `ProcessHandle` to carry out those steps.

A timeout only indicates that the wait duration has elapsed. It does not automatically stop the process. After expiration, the application must decide whether to continue waiting, request graceful termination, force termination, or let the process run in the background according to system policy.

## Objectives

- Understand the main states in a child process's lifecycle.
- Use `waitFor(timeout, unit)` to bound wait times.
- Combine `Process.onExit()` with `CompletableFuture` to receive asynchronous termination notifications.
- Distinguish a wait operation timeout from process termination.
- Perform a workflow of gentle stop, grace period wait, and forcible stop when necessary.
- Manage stdout, stderr, stdin, and related resources to avoid deadlocks.
- Handle descendant processes with `ProcessHandle` when the application creates a process tree.
- Guarantee cleanup when errors occur or the managing thread is interrupted.

## 1. Basic Lifecycle of Process

`ProcessBuilder.start()` creates an operating system process and returns a `Process` object. From that moment, the process may run independently of the calling thread.

| State | Meaning | Useful API |
| --- | --- | --- |
| Launched | `start()` succeeded and the OS created the process | `ProcessBuilder.start()` |
| Running | Process has not terminated | `isAlive()` returns `true` |
| Termination requested | Application called `destroy()` or `destroyForcibly()` | Check further with `isAlive()` or `waitFor()` |
| Terminated | Process is no longer running; exit code can be read | `waitFor()`, `exitValue()`, `onExit()` |

`Process` is the handle for controlling and observing the process. Closing a `Process` stream is not synonymous with terminating the process; conversely, the process terminating does not replace the responsibility of closing streams held by the application.

### 1.1. Exit Code Exists Only After Termination

`exitValue()` returns the process's exit code. If the process is still running, the method throws `IllegalThreadStateException`.

~~~java
if (!process.isAlive()) {
    int code = process.exitValue();
    System.out.println("exit code: " + code);
}
~~~

Code `0` is conventionally success and non-zero codes indicate another state or error, though the exact meaning depends on the child program. Do not assign a universal business meaning to every exit code when a child command has its own convention.

## 2. Setting Time Limits with waitFor

The parameterless `Process.waitFor()` blocks the calling thread until the process terminates. The timeout overload allows bounding the wait time:

~~~java
boolean finished = process.waitFor(5, TimeUnit.SECONDS);
if (finished) {
    System.out.println("exit code: " + process.exitValue());
} else {
    System.out.println("deadline reached");
}
~~~

Result:

- `true`: the process terminated before the wait deadline elapsed.
- `false`: the wait deadline elapsed while the process had still not terminated.

**When `false` is returned, the process is still running.** `waitFor(timeout, unit)` only stops the calling thread's wait; it does not call `destroy()` and does not send a termination signal to the operating system.

### 2.1. Per-Operation Timeout vs. Overall Work Deadline

If a workflow has multiple steps, setting a full timeout on each step can push total duration far beyond the desired limit. For example, three steps each waiting up to 10 seconds can consume nearly 30 seconds.

To maintain a shared time budget, you can compute a deadline with `System.nanoTime()` and pass the remaining time to each operation:

~~~java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10);

long remaining = deadline - System.nanoTime();
if (remaining > 0) {
    boolean finished = process.waitFor(remaining, TimeUnit.NANOSECONDS);
    // Handle finished according to application policy.
}
~~~

`System.nanoTime()` is suitable for measuring elapsed intervals because it does not depend on the system's wall-clock time. When there are multiple wait steps, recompute remaining time rather than resetting the full timeout at every step.

### 2.2. Choosing Explicit Time Units

`TimeUnit` expresses intent without manually converting milliseconds or nanoseconds:

- `TimeUnit.MILLISECONDS` for short millisecond-level timeouts.
- `TimeUnit.SECONDS` or `MINUTES` for readable limits.
- `TimeUnit.NANOSECONDS` when using a deadline computed via `System.nanoTime()`.

Avoid arbitrary integer multiplication/division when converting units, as arithmetic can overflow or lose precision.

## 3. Asynchronous Tracking with Process.onExit

Java 9 added `Process.onExit()`, which returns a `CompletableFuture<Process>`. The future completes when the process terminates and supplies the corresponding `Process` object.

~~~java
CompletableFuture<Process> exited = process.onExit();

exited.thenAccept(finished ->
    System.out.println("exit code: " + finished.exitValue())
);
~~~

Calling `onExit()` does not force the current thread to wait in place. The application can register callbacks to update status, release execution slots, or schedule the next step when the process finishes.

### 3.1. Converting the Future to an Exit Code

`thenApply()` transforms the `Process` result into an exit code:

~~~java
CompletableFuture<Integer> exitCode = process.onExit()
    .thenApply(Process::exitValue);

exitCode.thenAccept(code -> recordExitCode(code));
~~~

Because the stage runs after `onExit()` completes, `exitValue()` is called once the process has already terminated.

### 3.2. Chaining Processing Steps

`CompletableFuture` methods enable building a result processing pipeline:

| Method | Role |
| --- | --- |
| `thenApply()` | Transforms the result value |
| `thenAccept()` | Performs an action with the result |
| `thenRun()` | Performs an action without needing the result value |
| `thenCompose()` | Chains another asynchronous operation returning a future |
| `whenComplete()` | Observes the result or error upon completion |
| `handle()` | Handles both successful results and errors |
| `exceptionally()` | Recovers from or maps an error to another result |

If a callback is time-consuming or performs blocking I/O, consider using `thenAcceptAsync()`/`thenApplyAsync()` variants with an appropriate executor. Callbacks without the `Async` suffix may run on the thread completing the stage or the registering thread if the future has already completed.

## 4. CompletableFuture Timeouts Do Not Stop the Process

Java 9 added `CompletableFuture.orTimeout(timeout, unit)` and `completeOnTimeout(value, timeout, unit)`. These are useful APIs for bounding how long to wait for a future's result, yet they **do not send a stop command to the operating system process**.

### 4.1. orTimeout

`orTimeout()` completes the invoked future exceptionally with `TimeoutException` if the future does not complete within the time limit. The method returns that same future.

~~~java
CompletableFuture<Process> observation = process.onExit()
    .thenApply(exited -> exited)
    .orTimeout(5, TimeUnit.SECONDS);

observation.whenComplete((exited, error) -> {
    if (error != null) {
        System.out.println("exit was not observed within five seconds");
    } else {
        System.out.println("process exited: " + exited.exitValue());
    }
});
~~~

Here, `thenApply(exited -> exited)` creates a separate dependent future before applying `orTimeout()`. The original future from `process.onExit()` can still complete later. If `orTimeout()` is called directly on the original future, that original future itself will be completed exceptionally on timeout.

### 4.2. completeOnTimeout

`completeOnTimeout(value, timeout, unit)` completes the future normally with a fallback value if the deadline elapses before a result arrives. It likewise does not stop the process.

The fallback value must be clearly designed so it is not confused with a real result. For example, if `null` is used, callers must distinguish `null` from a timeout from a valid business outcome.

### 4.3. Distinguishing Three Types of Deadlines

| Mechanism | What Expires? | Does the Process Stop Automatically? |
| --- | --- | --- |
| `process.waitFor(timeout, unit)` | Time the current thread waits | No |
| `future.get(timeout, unit)` | Time the caller waits on the future | No |
| `future.orTimeout(timeout, unit)` | Time the future is allowed to wait before completing exceptionally | No |

To stop the process when the deadline expires, the application must proactively call `destroy()` or `destroyForcibly()` according to the chosen policy, then confirm the process terminated.

## 5. Graceful Stop and Forcible Stop Workflow

A common policy consists of three phases:

1. Wait for work to finish within the deadline.
2. Upon expiration, call `destroy()` to request the process to stop and grant a grace period for it to exit.
3. If still running, call `destroyForcibly()` and continue waiting within a time bound to confirm termination.

~~~java
if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();

        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Process did not terminate");
        }
    }
}

Process exited = process.onExit().join();
~~~

`destroy()` requests process termination. How the operating system executes this can vary; do not assume it is always a gentle shutdown capable of running cleanup hooks, or that it always exits immediately.

`destroyForcibly()` requests forcible termination. Even when the API returns successfully, the process may need additional time before actually exiting. Therefore, still verify with `waitFor()` or `onExit()`.

### 5.1. Exit Code After Being Stopped

The exit code of a stopped process depends on the platform and how the program was terminated. Do not use a fixed number as a portable condition across all operating systems. If the application needs to distinguish timeouts from business errors, store timeout state separately alongside the exit code.

### 5.2. Cleanup in finally

If an error occurs after the process has already launched, the application still needs to decide how to clean up. A `finally` block can check `isAlive()`, request termination, and wait with a bound:

~~~java
try {
    runAndObserve(process);
} finally {
    if (process.isAlive()) {
        process.destroyForcibly();
        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Cleanup timed out");
        }
    }
}
~~~

In production systems, consider how to report cleanup errors without masking the original exception from the main work. Stop failures can be recorded as suppressed exceptions or combined in the operational result.

## 6. Descendant Processes and ProcessHandle

A process can spawn additional processes. Stopping the parent process does not always guarantee all descendant processes stop as well.

Java 9 provides `ProcessHandle` to observe and control processes by PID:

- `process.toHandle()` gets the handle corresponding to `Process`.
- `handle.pid()` returns the PID.
- `handle.isAlive()` checks status.
- `handle.children()` lists direct child processes.
- `handle.descendants()` returns a stream of child and descendant processes.
- `handle.destroy()` and `handle.destroyForcibly()` request process termination.
- `handle.onExit()` returns a `CompletableFuture<ProcessHandle>` when the process terminates.

Example of capturing currently observed descendants and requesting termination:

~~~java
List<ProcessHandle> descendants = process.toHandle()
    .descendants()
    .collect(Collectors.toList());

for (ProcessHandle descendant : descendants) {
    if (descendant.isAlive()) {
        descendant.destroy();
    }
}

process.destroy();
~~~

`descendants()` provides a point-in-time view, not a synchronized lock over the entire process tree. Processes may spawn more children after the snapshot is taken or exit while the application is iterating the list. If reliable process-tree termination is required, coordinate with process groups, job objects, containers, or platform-specific APIs.

Do not treat a PID as a durable identifier: the operating system can reuse a PID after a process exits. Keep `ProcessHandle` within the lifecycle scope being managed and check `isAlive()` before operating on it.

## 7. Managing stdin, stdout, and stderr

Stream management is part of the process lifecycle. By default, `ProcessBuilder` can create pipes connecting the child process's stdin, stdout, and stderr to the Java application.

### 7.1. Full Pipes Can Prevent a Process from Terminating

If the child process writes substantial data to stdout or stderr while the parent application does not read, the pipe can fill up. Then the child process blocks in the write operation and cannot reach its exit point. `waitFor()` or `onExit()` can therefore wait for a very long time even though the child program's logic is nearly finished.

Options:

- Read stdout and stderr concurrently while the process is running.
- Use `redirectErrorStream(true)` to merge stderr into stdout and read one pipe.
- Redirect output/error to files if logs need to be saved.
- Use `ProcessBuilder.Redirect.INHERIT` if output should go directly to the console or an appropriate inherited destination.

Do not read all of stdout before reading stderr if both pipes can fill up simultaneously. Drain concurrently or redirect to avoid deadlocks.

### 7.2. Closing stdin When Sending No Data

If the child process waits for input while the parent application intends to send no data, close `process.getOutputStream()` to send EOF. Otherwise, the child program may keep waiting for data and never exit.

### 7.3. Closing Streams on the Parent Side

Use `try-with-resources` for readers/writers opened by the application. Once the process has exited, read output until EOF if full results need to be collected, then close streams. Closing streams does not replace stopping the process; stopping the process also does not replace closing streams.

## 8. Handling Interruption

`waitFor()` and `waitFor(timeout, unit)` can throw `InterruptedException`. This signals that the managing thread has been requested to stop waiting.

If the application cannot continue waiting, restore the interrupt flag before propagating the error or performing cleanup:

~~~java
try {
    boolean finished = process.waitFor(5, TimeUnit.SECONDS);
} catch (InterruptedException exception) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for child process was interrupted", exception);
}
~~~

The snippet illustrates a policy of stopping the process when the managing thread is interrupted. Depending on the application, you may need to wait for a grace period or force termination before restoring the interrupt flag. Do not swallow `InterruptedException` and keep waiting as if no stop request occurred.

With `CompletableFuture.join()`, stage errors are wrapped in `CompletionException`; if using `get()`, callers must handle `InterruptedException` and `ExecutionException` separately.

## 9. Complete Runnable Example on Java 9

This example runs the current Java class in child mode. The child prints a ready message and sleeps for 10 seconds. The parent waits only 300 milliseconds; when the deadline expires, the parent requests a gentle stop with a forcible stop fallback, then uses `Process.onExit()` and `CompletableFuture` to retrieve the exit code.

**File:** `ProcessDeadlineDemo.java`

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public class ProcessDeadlineDemo {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "child".equals(args[0])) {
            System.out.println("child ready");
            System.out.flush();
            Thread.sleep(10_000L);
            System.out.println("child finished normally");
            return;
        }

        String javaExecutable = Paths.get(
            System.getProperty("java.home"),
            "bin",
            isWindows() ? "java.exe" : "java"
        ).toString();

        Process process = new ProcessBuilder(
            javaExecutable,
            "-cp",
            System.getProperty("java.class.path"),
            ProcessDeadlineDemo.class.getName(),
            "child"
        ).redirectErrorStream(true).start();

        try (BufferedReader output = new BufferedReader(
                new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
            System.out.println("child says: " + output.readLine());

            CompletableFuture<Integer> exitCode = process.onExit()
                .thenApply(Process::exitValue);

            boolean finishedInTime = process.waitFor(300, TimeUnit.MILLISECONDS);
            if (finishedInTime) {
                System.out.println("completed before deadline");
            } else {
                System.out.println("deadline reached; requesting stop");
                process.destroy();
                if (!process.waitFor(1, TimeUnit.SECONDS)) {
                    System.out.println("grace period expired; forcing stop");
                    process.destroyForcibly();
                    if (!process.waitFor(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Process did not terminate");
                    }
                }
            }

            int code = exitCode.join();
            System.out.println("exit code category: " + (code == 0 ? "zero" : "non-zero"));
            System.out.println("child alive: " + process.isAlive());
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
                if (!process.waitFor(2, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Process cleanup timed out");
                }
            }
        }
    }

    private static boolean isWindows() {
        return System.getProperty("os.name")
            .toLowerCase(Locale.ROOT).contains("win");
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 ProcessDeadlineDemo.java
java ProcessDeadlineDemo
~~~

Output on the runtime used to test the example:

~~~text
child says: child ready
deadline reached; requesting stop
exit code category: non-zero
child alive: false
~~~

The process was stopped before completing `Thread.sleep(10_000L)`, so the exit code is categorized as non-zero on the test runtime. The exact numeric exit code and `destroy()` behavior can differ across platforms; the program only prints the exit code category to avoid depending on a single number.

The `grace period expired; forcing stop` branch is a fallback if the process has not exited after one second. It did not appear in this test run because the process exited after the `destroy()` request.

## 10. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Timeout expired yet the process keeps running | Timeout only bounds waiting | Call `destroy()` or another stop policy, then confirm termination |
| Calling `exitValue()` while the process is still alive | Exit code is not yet ready | Wait for `waitFor()` or `onExit()` to complete |
| Thinking `orTimeout()` automatically kills the process | Future timeout does not control the OS process | Use timeout to detect expiration, then call process stop APIs |
| Calling `orTimeout()` directly on the original future and expecting it to complete later | The original future has been completed exceptionally | Use a separate dependent future if you need a deadline view while keeping the real exit future |
| Only calling `destroy()` and assuming the process has stopped | A stop request does not mean already terminated | Wait a grace period, check, and use `destroyForcibly()` when needed |
| Not checking descendant processes | Parent process may spawn other still-living processes | Use `ProcessHandle.descendants()` and an appropriate process-group mechanism |
| Not reading stdout/stderr | Full pipes cause child to block on write | Drain concurrently or redirect output/error |
| Leaving stdin open when the child expects EOF | Child keeps waiting for input | Close `process.getOutputStream()` when sending no data |
| Cancelling `CompletableFuture` to stop the process | Future and process are two separate objects | Call `destroy()`/`destroyForcibly()` on `Process` or `ProcessHandle` |
| Swallowing `InterruptedException` | Loses stop signal from the managing thread | Clean up per policy and restore the interrupt flag |

## 11. Practice Rules

1. Set explicit deadlines for the process and for the overall workflow managing it.
2. Use `waitFor(timeout, unit)` when the current thread can wait for a bounded duration.
3. Use `Process.onExit()` when you need asynchronous exit notifications and want to compose steps with `CompletableFuture`.
4. Distinguish a wait operation timeout from the process actually being stopped.
5. Upon expiration, carry out a gentle stop policy, grace period, and forcible stop if needed.
6. Confirm termination with `waitFor()`, `isAlive()`, or `onExit()`; do not infer it merely from having called `destroy()`.
7. Retain the original future from `onExit()` if you need to observe true termination; apply timeouts on a separate dependent stage when a timeout is needed for one view.
8. Drain or redirect stdout/stderr and close stdin when the child needs no input.
9. Manage process descendants if the application creates a process tree; understand snapshot limits and race conditions.
10. Handle interruption and cleanup on every exit path after the process has launched.

## 12. Self-Check

- What does `waitFor(5, SECONDS)` returning `false` mean? The wait time expired, yet the process still has not terminated.
- When `waitFor(timeout)` returns `false`, does the process stop automatically? No.
- What type does `Process.onExit()` return? `CompletableFuture<Process>`.
- Does `orTimeout()` send a stop signal to the process? No; it only completes the future exceptionally on timeout.
- Why should `destroy()` be used before `destroyForcibly()`? To give the process a window to terminate under a gentle stop policy before forcing termination.
- Why is confirmation needed after `destroyForcibly()`? Because a stop request does not mean the process has terminated immediately.
- Why can `onExit()` wait forever if stdout is not read? Pipes can fill up, causing the child process to block while writing.
- Is `ProcessHandle.descendants()` an immutable snapshot of the entire process tree? No; the process tree can change concurrently during querying.
- When the managing thread is interrupted in `waitFor()`, what should be done? Clean up according to policy and restore the interrupt flag if propagating the error upward.

Key takeaway: **a deadline defines how long to wait; destroy defines the stop request; onExit/waitFor confirms the process has terminated.** Manage all three together with streams and process descendants to prevent child processes from hanging or outliving the lifecycle expected by the application.
