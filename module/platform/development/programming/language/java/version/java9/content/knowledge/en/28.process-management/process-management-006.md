# Monitoring Termination via onExit and CompletableFuture

When creating a child process with `ProcessBuilder`, a program often needs to know whether the process has terminated, obtain its exit code, update job status, or launch the next step. `Process.waitFor()` performs blocking waiting; since Java 9, `Process.onExit()` provides an asynchronous tracking mechanism by returning a `CompletableFuture<Process>`.

When the process exits, the future completes with the `Process` object itself. You can chain actions using `thenApply()`, `thenAccept()`, `whenComplete()`, or other composition methods without writing a custom polling loop.

## Objectives

- Understand the contract and completion timing of `Process.onExit()`.
- Combine process termination results with `CompletableFuture`.
- Safely retrieve the exit code after the process has terminated.
- Choose between asynchronous callbacks and synchronous waiting with `get()` or `join()`.
- Handle errors, timeouts, future cancellation, and process termination properly.
- Manage stdout/stderr to prevent full pipes and hung processes.
- Distinguish `Process.onExit()` from `ProcessHandle.onExit()`.

## 1. Waiting for Process Termination: waitFor and onExit

`Process` represents a process created by the application. After calling `ProcessBuilder.start()`, the process may be running while the Java thread continues doing other work.

### 1.1. `waitFor()` Is a Blocking Wait

The parameterless `waitFor()` blocks the calling thread until the process exits, then returns the exit code:

~~~java
Process process = new ProcessBuilder("some-command").start();
int exitCode = process.waitFor();
~~~

This is a simple approach when the current thread can afford to wait. The `waitFor(timeout, unit)` overload allows waiting within a time limit; it returns `false` if the timeout elapses before the process exits. Timing out does not automatically stop the process.

### 1.2. `onExit()` Provides a Future

Java 9 added:

~~~java
CompletableFuture<Process> exitFuture = process.onExit();
~~~

`onExit()` returns a `CompletableFuture<Process>`. The future completes when the process exits and supplies the corresponding `Process` object. You can register follow-up actions right after obtaining the future:

~~~java
process.onExit().thenAccept(exited ->
    System.out.println("exit code: " + exited.exitValue())
);
~~~

Registering a callback does not require the calling thread to wait in place. When the process exits, the dependent action is executed according to `CompletableFuture`'s mechanism.

### 1.3. `exitValue()` Is Safe Only After Termination

`Process.exitValue()` returns the exit code of the process. If the process is still running, the method throws `IllegalThreadStateException`. When receiving `Process` from the completed future, the process has already exited so the exit code can be retrieved:

~~~java
CompletableFuture<Integer> exitCode = process.onExit()
    .thenApply(Process::exitValue);
~~~

This snippet transforms `CompletableFuture<Process>` into `CompletableFuture<Integer>`. The result can be passed along to subsequent processing stages.

## 2. Combining onExit with CompletableFuture

`CompletableFuture` represents a potential future result. Stage methods allow chaining work when the future completes.

| Method | Purpose |
| --- | --- |
| `thenApply(fn)` | Transforms the result and creates a new future |
| `thenAccept(action)` | Performs an action receiving the result, producing no new result value |
| `thenRun(action)` | Performs an action without needing the previous result |
| `thenCompose(fn)` | Chains another asynchronous step and flattens nested futures |
| `whenComplete(action)` | Observes the result or error on completion, preserving the stage's result |
| `handle(fn)` | Handles both successful results and errors and produces a new result |
| `exceptionally(fn)` | Recovers from or maps an error to a fallback result |

### 2.1. Getting the Exit Code and Processing It

~~~java
CompletableFuture<Integer> exitCode = process.onExit()
    .thenApply(Process::exitValue);

CompletableFuture<Void> report = exitCode.thenAccept(code -> {
    if (code == 0) {
        System.out.println("process completed successfully");
    } else {
        System.out.println("process failed with code " + code);
    }
});
~~~

`exitCode` represents the future exit code. `report` represents the reporting step after the exit code is available. Additional stages can be chained without calling `waitFor()` at each step.

### 2.2. Chaining Another Asynchronous Operation

If the next step also returns a `CompletableFuture`, use `thenCompose()` to avoid creating a `CompletableFuture<CompletableFuture<T>>` structure:

~~~java
CompletableFuture<String> summary = process.onExit()
    .thenCompose(exited -> loadSummaryAsync(exited.exitValue()));
~~~

In this example, `loadSummaryAsync()` is an application method returning `CompletableFuture<String>`. `thenCompose()` connects the inner future's result directly into the outer pipeline.

### 2.3. Observing Success and Errors

`whenComplete()` is useful when you need to log or update status regardless of whether the process completed normally or the future failed:

~~~java
CompletableFuture<Process> exitFuture = process.onExit();

exitFuture.whenComplete((exited, error) -> {
    if (error != null) {
        logFailure(error);
    } else {
        recordExitCode(exited.exitValue());
    }
});
~~~

`whenComplete()` is an observation step; if you need to turn an error into a recovery result, use `exceptionally()` or `handle()` according to application policy.

## 3. Where Is It Non-Blocking and Where Is It Blocking?

`onExit()` lets you register a callback and return control to the calling thread. However, methods that wait for the future's result can still block:

- `future.get()` waits for completion and declares `InterruptedException` and `ExecutionException`.
- `future.join()` waits for completion and throws `CompletionException` if the stage fails.
- `thenApply()` and `thenAccept()` register dependent work; they do not themselves block the calling thread to wait for the process.

For example, `join()` is suitable at the point where the program actually needs the result:

~~~java
CompletableFuture<Integer> exitCode = process.onExit()
    .thenApply(Process::exitValue);

int code = exitCode.join();
System.out.println(code);
~~~

The code still waits because `join()` is a blocking operation. The benefit of a future is being able to compose work and wait only at the boundary where the result is genuinely required.

### 3.1. When to Use Async Callbacks?

Variants such as `thenApplyAsync()` and `thenAcceptAsync()` execute the dependent action via an executor rather than defaulting to the thread that completes the stage. Choose an appropriate executor if the callback is CPU-intensive or performs blocking operations:

~~~java
exitCode.thenAcceptAsync(code -> updateLargeReport(code), executor);
~~~

Callbacks without the `Async` suffix may run on the thread completing the future or on the registering thread if the future has already completed. Therefore, avoid placing long blocking work in non-async callbacks, especially when you do not control the executor.

## 4. Handling Errors and Exit Codes

Two kinds of outcomes must be distinguished:

- **Non-zero exit code:** the process exited normally at the OS level, but the child application reported a failure status or another business outcome.
- **Exceptionally completed future:** an error occurred while managing or processing the future, for example a stage threw an exception. This is not synonymous with a non-zero exit code.

`Process.onExit()` normally completes with `Process` when the process exits; the application then inspects `exitValue()` to determine success or failure according to the child command's convention.

### 4.1. Handling Stage Exceptions

~~~java
CompletableFuture<Integer> exitCode = process.onExit()
    .thenApply(Process::exitValue);

CompletableFuture<Integer> safeCode = exitCode.exceptionally(error -> {
    logFailure(error);
    return -1;
});
~~~

The value `-1` here is only the example's recovery convention; applications should choose an appropriate error representation. Do not collapse launch errors, output reading errors, and process exit codes into a single state if the system needs to distinguish them.

### 4.2. Preserving Interrupted Status

If using `get()` and the thread is interrupted, handle `InterruptedException` according to application policy. For tasks that cannot continue, usually restore the interrupt flag before propagating the error:

~~~java
try {
    int code = exitCode.get();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for process was interrupted", exception);
}
~~~

Do not swallow `InterruptedException` and keep waiting as if no stop request occurred.

## 5. Timeout, Cancel, and Stopping the Process

Future timeout and stopping the process are two distinct actions.

### 5.1. Timeout Does Not Automatically Kill the Process

`CompletableFuture.orTimeout(timeout, unit)` (available since Java 9) completes the future exceptionally with `TimeoutException` if the deadline elapses before a result is available. It does not send a stop signal to the operating system process.

Similarly, `get(timeout, unit)` only bounds how long the calling thread waits. If the time expires, the process may still continue running.

### 5.2. Proactively Requesting Termination

If the process needs to be stopped when time expires, the application must call `destroy()` or `destroyForcibly()` according to the chosen policy, then continue monitoring until the process actually exits:

~~~java
if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}

Process exited = process.onExit().join();
~~~

This example uses `waitFor(timeout, unit)` to illustrate a synchronous sequence. If the system needs to be fully asynchronous, you can use a scheduler to issue `destroy()` upon timeout and still use `onExit()` to confirm termination.

`destroy()` is a soft stop request within the platform's capabilities; `destroyForcibly()` requests stronger termination. Do not assume a stop request succeeded immediately; confirm via `onExit()` or `waitFor()`.

### 5.3. Cancelling a CompletableFuture Does Not Mean Stopping the Process

Calling `cancel()` on a future is not a portable mechanism to terminate an operating system process. If you need to stop the process, explicitly call the API on `Process` and then track completion. The future only represents the asynchronous result state.

## 6. Managing stdout and stderr

This is a common reason a program waiting on `onExit()` never completes.

By default, `ProcessBuilder` creates pipes for the child process's stdout, stderr, and stdin. If the child process writes substantial data while the parent program does not read stdout/stderr, the pipe can fill up. When a pipe is full, the child process blocks on write and cannot exit; the future from `onExit()` therefore will not complete either.

Ways to handle this:

- Read stdout and stderr concurrently while the process is running.
- Use `redirectErrorStream(true)` to merge stderr into stdout, though you must still read or redirect the resulting pipe.
- Use `redirectOutput()` and `redirectError()` to write to files or inherit console streams when appropriate.
- Close the child process's stdin if the child program waits for input while the parent application has no data to send.

This example inherits the child process's output so stdout/stderr pipes are not left unattended:

~~~java
Process process = new ProcessBuilder(command)
    .redirectErrorStream(true)
    .redirectOutput(ProcessBuilder.Redirect.INHERIT)
    .start();

process.onExit().thenAccept(exited ->
    System.out.println("exit code: " + exited.exitValue())
);
~~~

If you need to save output for analysis, read the stream in a separate task and ensure the reading task runs concurrently with the process. Do not wait for the process to exit before starting to read a pipe that could already be full.

## 7. ProcessHandle.onExit()

Java 9 also added `ProcessHandle`, an abstraction representing an operating system process. `Process.toHandle()` returns the corresponding process handle; `ProcessHandle.of(pid)` allows looking up a handle by PID and returns `Optional<ProcessHandle>`.

`ProcessHandle.onExit()` returns a `CompletableFuture<ProcessHandle>` that completes when the corresponding process exits. It is similar to `Process.onExit()`, except the result is a `ProcessHandle`, not a `Process`.

| API | Future Type | When Appropriate |
| --- | --- | --- |
| `Process.onExit()` | `CompletableFuture<Process>` | Managing a `Process` object created by `ProcessBuilder` and needing the exit value or `Process` operations |
| `ProcessHandle.onExit()` | `CompletableFuture<ProcessHandle>` | Monitoring a process handle, needing identity information, or operating via `ProcessHandle` |

`ProcessHandle` also provides information such as PID, liveness state, and process relationships. Do not use a PID as a long-term identifier: the operating system can reuse a PID after the process exits.

## 8. Complete Runnable Example on Java 9

This example launches the current Java program in child mode. The parent process registers `onExit()`, transforms `Process` into the exit code with `thenApply()`, and then reports the result with `thenAccept()`. The child's output is inherited to prevent the pipe from filling up.

**File:** `ProcessExitDemo.java`

~~~java
import java.nio.file.Paths;
import java.util.concurrent.CompletableFuture;

public class ProcessExitDemo {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "child".equals(args[0])) {
            System.out.println("child work complete");
            return;
        }

        String executable = Paths.get(
            System.getProperty("java.home"),
            "bin",
            isWindows() ? "java.exe" : "java"
        ).toString();

        Process process = new ProcessBuilder(
            executable,
            "-cp",
            System.getProperty("java.class.path"),
            ProcessExitDemo.class.getName(),
            "child"
        )
            .redirectErrorStream(true)
            .redirectOutput(ProcessBuilder.Redirect.INHERIT)
            .start();

        CompletableFuture<Integer> exitCode = process.onExit()
            .thenApply(Process::exitValue);

        CompletableFuture<Void> report = exitCode.thenAccept(code ->
            System.out.println("child exit code: " + code)
        );

        report.join();
        System.out.println("process alive: " + process.isAlive());
    }

    private static boolean isWindows() {
        return System.getProperty("os.name")
            .toLowerCase(java.util.Locale.ROOT).contains("win");
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 ProcessExitDemo.java
java ProcessExitDemo
~~~

Output:

~~~text
child work complete
child exit code: 0
process alive: false
~~~

In this run:

1. The `child` branch prints a message and exits with exit code `0`.
2. The parent branch creates a `CompletableFuture<Process>` with `process.onExit()`.
3. `thenApply(Process::exitValue)` converts the result into a `CompletableFuture<Integer>`.
4. `thenAccept()` prints the exit code after the prior future completes.
5. `report.join()` waits for the reporting callback to finish as well; afterward `isAlive()` returns `false`.

The example uses `java.home` and the OS-specific executable name to locate the current Java runtime. It uses the running classpath so the child finds the same class. In real applications, specify the classpath/module path and process arguments according to your deployment setup.

## 9. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Calling `exitValue()` while the process is still running | Exit code is not yet available | Use the `Process` value after `onExit()` completes or wait with `waitFor()` |
| Thinking `onExit()` waits in place automatically | Confusing a future with a blocking operation | Register callbacks or explicitly use `get()`/`join()` at boundaries where waiting is needed |
| Thinking `collect`/callbacks automatically close process streams | Completion notification does not replace managing stdout/stderr/stdin | Read, redirect, and close streams with clear ownership |
| Not reading stdout/stderr | Full pipes cause the child process to block | Drain concurrently or redirect output |
| Using `orTimeout()` and assuming the process stopped | Timeout only completes the future exceptionally | Call `destroy()`/`destroyForcibly()` and confirm with `onExit()` |
| Cancelling the future to kill the process | Future and OS process are two separate objects | Explicitly call stop APIs on `Process` |
| Blocking callbacks inside `thenAccept()` | Callbacks may run on the thread completing the future | Use `Async` stages with an appropriate executor for heavy work |
| Not distinguishing exit code from exceptions | A process can exit with a non-zero code while the future completes normally | Check `exitValue()` and handle future exceptions separately |
| Using PID as a durable ID | Operating system may reuse PIDs | Keep handles within the needed lifecycle scope and do not store PIDs as permanent IDs |

## 10. Practice Rules

1. Use `Process.onExit()` when you want to monitor process termination asynchronously.
2. Use `thenApply()` to extract the exit code and `thenAccept()`/`whenComplete()` to update status or report results.
3. Only call `exitValue()` after the process has exited.
4. Use `get()` or `join()` when you genuinely need to wait; remember that both block.
5. Use `Async` stages and an appropriate executor for CPU-intensive or blocking callbacks.
6. Distinguish non-zero exit codes from exceptional completion of the future.
7. Do not treat future timeout or cancellation as a command to stop the process; call `destroy()`/`destroyForcibly()` when needed.
8. Read or redirect stdout/stderr while the process runs to avoid full pipes.
9. Use `try`/`finally` or appropriate resource management constructs for streams the application opens around the process.
10. Use `ProcessHandle.onExit()` when working with `ProcessHandle`; choose the appropriate return future type.

## 11. Self-Check

- What type does `Process.onExit()` return? `CompletableFuture<Process>`.
- When does the future from `onExit()` complete? When the corresponding process exits.
- Why is `thenApply(Process::exitValue)` safe after `onExit()`? Because the `Process` is passed into the stage after the process has already exited.
- How does `thenAccept()` differ from `thenApply()`? `thenAccept()` only performs an action and produces `CompletableFuture<Void>`; `thenApply()` transforms the result into a new value.
- Is `join()` blocking? Yes, it waits for the future to complete.
- Does `orTimeout()` automatically stop the process? No, it only completes the future exceptionally on timeout.
- Why can failing to read stdout/stderr prevent `onExit()` from completing? Pipes can fill up, causing the child process to block while writing.
- What future type does `ProcessHandle.onExit()` return? `CompletableFuture<ProcessHandle>`.
- Does a non-zero exit code make the `onExit()` future complete exceptionally? Not necessarily; the future can complete normally with the `Process`, while the exit code is inspected separately.

Key takeaway: **`Process.onExit()` signals when a process exits as a `CompletableFuture<Process>`.** Use `CompletableFuture` stages to compose result handling, inspect the exit code separately from future errors, and manage output, timeouts, and process termination explicitly.
