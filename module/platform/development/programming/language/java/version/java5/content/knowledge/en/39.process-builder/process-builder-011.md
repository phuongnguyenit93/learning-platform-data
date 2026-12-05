# waitFor, exitValue, and Process Exit Codes

## 1. Why Wait for a Process and Read Its Exit Code?

When Java launches an external program with `ProcessBuilder.start()`, the subprocess can continue running after `start()` returns. The parent application needs to know when the process finishes and what result that program reported.

The `Process` API provides two important methods:

- `waitFor()` waits for the process to terminate, then returns the exit value.
- `exitValue()` returns the exit code if the process has terminated; if the process is still running, the method throws `IllegalThreadStateException` immediately.

The two methods have different purposes. `waitFor()` is a waiting operation that can block the calling thread; `exitValue()` is a query for an already-completed status, not a way to wait.

This lesson belongs to the **ProcessBuilder** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on the semantics of both methods, exit code meaning, interrupt handling, timeouts, concurrent stdout/stderr reading, avoiding deadlocks, checking results, and asynchronous APIs added in modern Java.

## 2. Basic Process Lifecycle

Common workflow:

~~~text
Ứng dụng Java
    |
    | ProcessBuilder.start()
    v
Tiến trình con bắt đầu chạy
    |
    | waitFor() chờ
    v
Tiến trình con kết thúc
    |
    | waitFor() trả exit code
    v
Ứng dụng kiểm tra kết quả
~~~

`start()` returns `Process` once the process has been created. It does not wait for the subprocess to finish running. The subprocess may exit immediately, run for a long time, wait for stdin data, or block when writing stdout/stderr.

`waitFor()` does not make the process run faster and does not read output data on the application's behalf. It only waits for the process state to transition to terminated.

The exit code is the result the subprocess returns to the operating system. It is independent of Java exceptions thrown when launching or communicating with the process. For example, `start()` can throw `IOException`; meanwhile a successfully launched process can exit with a non-zero exit code without causing `waitFor()` to throw an exception.

## 3. waitFor() Waits Until the Process Terminates

`Process.waitFor()` blocks the current thread until the subprocess terminates and returns the exit code as an int:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--check"
).start();

int exitCode = process.waitFor();

System.out.println("exit code = " + exitCode);
~~~

If the process already terminated before calling `waitFor()`, the method returns immediately with the available exit code. If the process is still running, the calling thread waits.

This method has existed since Java 1.0 and remains a fundamental API in modern Java. In Java 5, this is the wait overload without a timeout.

You should not call `waitFor()` on a UI thread, event loop, or request-serving thread if the process may run for a long time. A prolonged wait call ties up that thread and can degrade responsiveness for other work. Consider offloading process execution to an executor or background task mechanism.

## 4. waitFor() Returns the Exit Code, Without Judging Success Automatically

`waitFor()` returns an integer. It does not automatically throw an exception merely because the exit code is non-zero:

~~~java
int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Chương trình báo thành công");
} else {
    System.err.println("Chương trình báo thất bại: " + exitCode);
}
~~~

The common convention of many command-line tools is:

- `0`: operation succeeded.
- Non-`0`: an error, warning, or special status occurred.

However, the exact meaning of each code is defined by the subprocess. Some tools use multiple codes to distinguish result types; some tools even use non-zero codes for situations that are not severe errors.

Therefore, the application must read the contract of the executable being invoked. Do not assume every non-zero code has the same cause or every program follows the same code table.

## 5. exitValue() Only Reads an Already-Exited Status

`Process.exitValue()` returns the exit code if the process has terminated:

~~~java
Process process = new ProcessBuilder("tool").start();

// Chỉ gọi khi đã biết process kết thúc.
int exitCode = process.waitFor();

System.out.println(process.exitValue()); // cùng mã thoát
~~~

If the process is still running, `exitValue()` throws `IllegalThreadStateException`:

~~~java
Process process = new ProcessBuilder("long-task").start();

try {
    int exitCode = process.exitValue();
    System.out.println(exitCode);
} catch (IllegalThreadStateException e) {
    System.out.println("Process vẫn đang chạy");
}
~~~

This method does not wait and does not poll periodically. It returns immediately if the process has finished or throws an exception if not.

In normal code, use `waitFor()` when you need to wait and obtain the exit code. Use `exitValue()` when control flow has already confirmed the process exited, or when needing to query status in a non-blocking manner while handling the still-running case.

## 6. Comparing waitFor() and exitValue()

| Criterion | `waitFor()` | `exitValue()` |
|---|---|---|
| Purpose | Wait for process to finish | Read available exit code |
| Can block thread | Yes | No |
| When process is still running | Continues waiting | Throws `IllegalThreadStateException` |
| Result | Exit code as int | Exit code as int |
| Available since | Java 1.0 | Java 1.0 |
| Built-in timeout in basic overload | No | Not applicable |

A common mistake is calling `exitValue()` right after `start()` assuming the process has already completed. Process execution time is not guaranteed; even a very short command may not have exited at the moment of the query.

Another mistake is calling `waitFor()` and then calling `exitValue()` just to retrieve the same result. This is usually unnecessary because `waitFor()` already returns the exit code. However, querying `exitValue()` after waiting completes is valid if code needs to illustrate or verify status.

## 7. Case When a Process Finishes Very Quickly

The subprocess may finish before the parent thread calls `waitFor()` or `exitValue()`. In that case:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--version"
).start();

int exitCode = process.waitFor();
~~~

`waitFor()` still returns the exit code immediately if the process has already completed. There is no need for a separate branch to handle "process finished before waiting began".

Conversely, the following snippet can be unstable:

~~~java
Process process = new ProcessBuilder("tool").start();
int exitCode = process.exitValue();
~~~

If the process has not exited at the time of the call, the code throws `IllegalThreadStateException`. On one machine or run, the process might finish fast enough and appear to work; in another environment, it can fail.

Do not rely on the subprocess's execution speed to decide whether waiting is needed. Use APIs that clearly express synchronization conditions.

## 8. InterruptedException When a Thread Is in waitFor

`waitFor()` throws `InterruptedException` if the waiting thread is interrupted. This mechanism lets the application ask a thread to stop waiting, commonly occurring when a task is cancelled or an executor is shutting down.

~~~java
try {
    int exitCode = process.waitFor();
    handleExitCode(exitCode);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

When `InterruptedException` is thrown, the thread's interrupt status is cleared. If not handling the interrupt locally and wanting to propagate the signal up to the caller, call `Thread.currentThread().interrupt()` before rethrowing or returning.

`InterruptedException` does not mean the subprocess has exited on its own. It only indicates the Java thread is no longer continuing to wait in the current manner. If the application wants to cancel the process when the task is interrupted, it must explicitly request stopping the process and perform cleanup.

Do not catch the exception and ignore it. Swallowing the interrupt signal can disable the application's task cancellation mechanism.

## 9. Interrupting a Thread Does Not Automatically Cancel the Subprocess

A Java thread and an operating system process are two different entities. Calling `Thread.interrupt()` on a waiting thread does not automatically send a termination command to the child process.

Example:

~~~java
workerThread.interrupt();
~~~

This call affects the worker thread. If the worker is inside `waitFor()`, it may receive `InterruptedException`. The child process may continue running if the application does not call process management APIs.

When a task is cancelled, clearly decide the policy:

1. Only stop waiting and intentionally let the process continue running.
2. Request the process to stop with `destroy()`.
3. With Java 8+, wait a grace period and then use `destroyForcibly()` if needed.
4. Close streams and release readers/executors.
5. Record the cancellation result separately from the exit code of a normal run.

Do not equate "thread was interrupted" with "process has exited". If the application must ensure no orphan processes are left behind, manage the process lifecycle in the cancellation branch.

## 10. Exit Codes Differ from Java Exceptions

Two outcome groups must be distinguished:

| Type | Example | Meaning |
|---|---|---|
| Java/API-level error | `IOException` from `start()`, `InterruptedException` from `waitFor()` | Java could not launch or thread did not continue waiting |
| Subprocess result | `exitCode != 0` | Process ran and returned an exit code per its contract |

A process may succeed in process creation yet fail its task and return exit code 2. Then `waitFor()` returns 2 normally.

Conversely, if the executable does not exist, `start()` can throw `IOException` and there is no subprocess exit code to read.

Do not convert every non-zero exit code into `IOException` by default. If the application wants to model non-zero as a business error, create a dedicated domain exception after receiving and interpreting the exit code against the executable's contract.

## 11. waitFor() Does Not Read stdout or stderr

This is a critical point when managing processes. `waitFor()` only waits for the process to exit; it does not consume data from:

- `process.getInputStream()` — the subprocess's stdout.
- `process.getErrorStream()` — the subprocess's stderr.
- `process.getOutputStream()` — stdin that the parent sends to the subprocess.

Pipes have finite capacity. If the process writes large amounts of data to stdout or stderr without the parent reading, the pipe can fill up. Then the child blocks on its write operation and cannot finish; meanwhile the parent thread is waiting in `waitFor()`. Both sides can deadlock.

Risky pattern:

~~~java
Process process = builder.start();

int exitCode = process.waitFor(); // có thể chờ vô hạn nếu pipe bị đầy

String output = readAll(process.getInputStream());
~~~

Reading output after waitFor is only safe when you know the subprocess cannot fill the pipe, or output has been redirected elsewhere.

Start reading stdout/stderr while the process is running. If distinguishing the two streams is unnecessary, merge them with `redirectErrorStream(true)`. If distinction is needed, use two concurrent readers.

## 12. Waiting for the Process and Collecting stdout/stderr Concurrently

A common approach since Java 5 is submitting each stream reader to a separate task:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.concurrent.Callable;

final class StreamReader implements Callable<String> {
    private final InputStream input;

    StreamReader(InputStream input) {
        this.input = input;
    }

    public String call() throws IOException {
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, "UTF-8")
        );

        try {
            StringBuilder output = new StringBuilder();
            String line;

            while ((line = reader.readLine()) != null) {
                output.append(line).append('\n');
            }

            return output.toString();
        } finally {
            reader.close();
        }
    }
}
~~~

Launching the process and readers in a method declaring `IOException`, `InterruptedException`, and `ExecutionException`:

~~~java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class ProcessRunner {

static void runProcess()
        throws IOException, InterruptedException, ExecutionException {

ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder("tool", "--verbose").start();

try {
    Future<String> stdout = readers.submit(
        new StreamReader(process.getInputStream())
    );

    Future<String> stderr = readers.submit(
        new StreamReader(process.getErrorStream())
    );

    // Công cụ không cần stdin: đóng để gửi EOF.
    process.getOutputStream().close();

    int exitCode = process.waitFor();

    String out = stdout.get();
    String err = stderr.get();

    readers.shutdown();
    System.out.println("exit=" + exitCode);
    System.out.println("stdout=" + out);
    System.out.println("stderr=" + err);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
} catch (ExecutionException e) {
    process.destroy();
    throw e;
} catch (IOException e) {
    process.destroy();
    throw e;
} finally {
    readers.shutdownNow();
}
}
}
~~~

Both readers consume pipes while the process runs. `waitFor()` can wait for the process because pipes are being read concurrently; after the process finishes, `Future.get()` waits for readers to finish reading remaining data until EOF.

The example is an illustrative skeleton. In production code, clean up executors/streams in `finally`, handle `InterruptedException` and `ExecutionException`, apply output limits, and cancel the process when the task is cancelled. Do not accumulate unbounded output into a StringBuilder if the program can emit large amounts of data.

## 13. Wait for Completion Before Getting the Stream Reader Futures

When using reader tasks, distinguish two milestones:

- Process exited: `waitFor()` has returned the exit code.
- Reader finished reading all data: `Future.get()` has returned the result.

The two milestones are related yet not identical. After the child exits, a reader may still have buffered data in the pipe to read before receiving EOF.

Therefore, the usual sequence is:

1. Start reader tasks before or right after the process is created.
2. Send input if needed, then close stdin once sent.
3. Wait for the process with `waitFor()`.
4. Retrieve reader results with `Future.get()`.
5. Check exit code and output against the contract.
6. Shut down the executor and close remaining resources.

If a reader task encounters IOException, `Future.get()` throws `ExecutionException`. The application must inspect the cause and decide whether to treat the task as failed, stop the process, or report a data error.

Do not call `Future.get()` before starting readers or use an executor with no free threads to read pipes. A misconfigured executor can recreate deadlock at the application layer.

## 14. Only Use exitValue() for Non-Blocking Checks

You can use `exitValue()` when you want to check whether a process has finished without waiting:

~~~java
try {
    int exitCode = process.exitValue();
    System.out.println("Đã kết thúc: " + exitCode);
} catch (IllegalThreadStateException e) {
    System.out.println("Vẫn đang chạy");
}
~~~

This is useful when a coordination loop manages multiple processes and only wants to query instantaneous status. However, do not build a busy loop:

~~~java
while (true) {
    try {
        return process.exitValue();
    } catch (IllegalThreadStateException stillRunning) {
        // lặp ngay liên tục
    }
}
~~~

The loop above consumes CPU without useful progress. If waiting is needed, use `waitFor()`; if polling with delays is needed, design bounded check intervals and a stopping condition. Timeout or asynchronous APIs in newer Java are usually more suitable.

Java 8 added `Process.isAlive()` for a clearer running-state query. Still, if the final result is needed, the exit code must be retrieved after the process finishes.

## 15. waitFor with Timeout in Java 8+

Java 8 added the `waitFor(long timeout, TimeUnit unit)` overload. The method returns a boolean:

- `true` if the process exited within the wait duration.
- `false` if time expired while the process was still running.

Example:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (finished) {
    int exitCode = process.exitValue();
    handleExitCode(exitCode);
} else {
    System.out.println("Quá thời gian chờ");
}
~~~

This overload does not automatically destroy the process on timeout. If stopping is required, the application must call `destroy()` or `destroyForcibly()` per policy.

Example with a grace period:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}

int exitCode = process.exitValue();
~~~

`destroyForcibly()` and the timed waitFor overload belong to Java 8+. After requesting forcible stop, still wait for completion if the application needs to confirm status and obtain the final exit code.

The process wait timeout does not automatically limit stream-reading time or cleanup time. Readers must also have a stop policy and resources must be closed when the task times out.

## 16. Handling Timeouts Separately from Exit Codes

A timeout is an outcome of the application's wait policy; it is not an exit code from the subprocess.

For example, if `waitFor(30, SECONDS)` returns false, that means the process is still running after 30 seconds. Do not arbitrarily assign exit code 1 or 124 and claim it as the child's actual exit code.

You can model application outcomes with dedicated statuses:

| Task status | Meaning |
|---|---|
| COMPLETED | Process finished and has an exit code |
| TIMED_OUT | Wait timeout expired before process finished |
| CANCELLED | Caller requested cancellation |
| START_FAILED | Could not create process |
| INTERRUPTED | Coordinating thread was interrupted |
| OUTPUT_FAILED | Could not read stdout/stderr as required |

If the system needs an internal status code, name it distinctly like `TaskOutcome` or `ExecutionStatus`. Do not mix that internal status with exit codes returned by the executable.

## 17. onExit() and Asynchronous Waiting in Java 9+

Java 9 added `Process.onExit()` returning `CompletableFuture<Process>`. This API lets processing continue when the process finishes without blocking the calling thread:

~~~java
Process process = new ProcessBuilder("tool").start();

CompletableFuture<Process> completion = process.onExit();

completion.thenAccept(finishedProcess -> {
    int exitCode = finishedProcess.exitValue();
    System.out.println("exit=" + exitCode);
});
~~~

`onExit()` completes when the process finishes. Inside the callback, the exit code can be read with `exitValue()` because the process has completed.

This API was added in Java 9; Java 5 has neither CompletableFuture nor onExit. In modern applications, it is useful when coordinating multiple processes or integrating with asynchronous pipelines.

onExit does not automatically read stdout/stderr and does not automatically apply a timeout. Output consumption must still be started, resources managed, and behavior defined when the process runs too long. Avoid performing long blocking operations inside the callback if the callback runs on a thread shared across many completions.

## 18. Verifying Exit Codes Against the Executable Contract

There is no single exit code table for all programs. When integrating a tool, determine:

- Which code indicates success.
- Which code indicates invalid input.
- Which code indicates a missing resource.
- Which code indicates an internal error.
- Which code indicates a valid status that differs from the desired result.
- What format stdout/stderr follow and whether parsing is needed.

For example, an application might define:

~~~java
static void verifyExitCode(int exitCode) {
    if (exitCode == 0) {
        return;
    }

    if (exitCode == 2) {
        throw new IllegalArgumentException(
            "Tham số dòng lệnh không hợp lệ"
        );
    }

    throw new IllegalStateException(
        "Công cụ thất bại, exit code=" + exitCode
    );
}
~~~

The value 2 in the example is merely a hypothetical convention of the integrated tool, not a universal meaning in Java or the operating system.

If the executable uses non-zero exit codes for "changes found", "not found", or "needs further processing", the application must classify them according to the executable's documentation rather than equating all with fatal errors.

## 19. Exit Codes Do Not Replace stdout and stderr

An exit code is usually just a brief integer value. It does not contain complete diagnostic information.

One process may return exit code 1 and write error details to stderr. Another process may return exit code 0 while printing warnings to stderr. Some tools write machine-readable results to stdout and diagnostic logs to stderr.

Combine:

- Exit code to determine status according to contract.
- stdout to retrieve results or output data.
- stderr to retrieve diagnostics, warnings, or error information.
- Java exceptions to detect errors at process creation, stream reading/writing, or thread coordination.

Do not parse stderr to determine success if the executable already has a stable exit code contract, unless its documentation requires it. Do not treat empty stdout as an error if the tool is not obligated to produce output.

## 20. Exit Codes and Cross-OS Portability

`Process` returns the exit value as an int, yet its meaning and exit code mapping depend on the executable and platform. Java does not provide a portable error code catalog for all external programs.

When writing cross-platform applications:

- Use executables supported on the target operating systems.
- Read exit code documentation for each platform or tool version.
- Avoid assuming every system uses the same shell or the same signal-delivery semantics.
- Test success, invalid argument errors, permission errors, and stopped-process scenarios.
- Record command, runtime, exit code, and diagnostics per security policy; do not log secrets or sensitive data.

Do not interpret exit codes as HTTP codes, errno, or signal numbers without a specific conversion contract.

## 21. Practical Example: Running a Command and Classifying Results

Java 5 example using waitFor, reading merged output, and checking the exit code:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;

public final class ProcessResultExample {

    public static int run(File workingDirectory)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(
            "java",
            "-version"
        );

        builder.directory(workingDirectory);
        builder.redirectErrorStream(true);

        Process process = builder.start();

        BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                process.getInputStream(),
                "UTF-8"
            )
        );

        try {
            String line;

            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }

            int exitCode = process.waitFor();
            verifyExitCode(exitCode);
            return exitCode;
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            reader.close();
        }
    }

    private static void verifyExitCode(int exitCode) {
        if (exitCode != 0) {
            throw new IllegalStateException(
                "Lệnh thất bại, exit code=" + exitCode
            );
        }
    }

    public static void main(String[] args) throws Exception {
        run(new File("."));
    }
}
~~~

The example illustrates merging streams, reading output to EOF, waiting for the process, and interpreting the exit code. The `java -version` command often writes version info to stderr on some runtimes, so enabling `redirectErrorStream(true)` collects everything together.

In production applications, if output can be large or merging the two streams is undesirable, run concurrent readers as in section 12. Timeouts, cleanup on interrupt, and an exit-code contract tailored to the executable in use are also needed.

## 22. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Calling exitValue immediately after start | `IllegalThreadStateException` if process has not exited | Use waitFor or completion API |
| Thinking waitFor throws an exception on non-zero exit code | Failure result goes unchecked | Check returned int |
| Thinking interrupting thread stops process automatically | Process may keep running | Call destroy per cancellation policy |
| Catching InterruptedException and ignoring it | Loses cancellation signal | Cleanup and restore interrupt |
| Waiting for waitFor before reading large pipe output | Deadlock due to full pipe | Read stdout/stderr concurrently |
| Thinking waitFor has already read all output | Lost data or reader has not received EOF | Wait for reader Futures to complete |
| Treating exit codes as portable codes | Misclassification across tools | Follow executable contract |
| Assigning fake exit code for timeout | Mixes app status with child outcome | Represent timeout separately |
| Polling exitValue continuously | Busy loop, wastes CPU | Use waitFor, timeout, or onExit |
| Thinking onExit collects output automatically | Pipes can still fill up | Manage readers independently |
| Not checking exit code | Misses external program failures | Classify codes per documentation |
| Closing streams before readers finish | Readers lose data or encounter errors | Manage ownership and cleanup order |

## 23. Self-Check Exercises

### Exercise 1 — waitFor()

What does `Process.waitFor()` do and what data type does it return?

**Answer:** Blocks the current thread until the process exits and returns an exit code of type int.

### Exercise 2 — exitValue()

If the process is still running, what does `exitValue()` do?

**Answer:** Throws `IllegalThreadStateException` immediately without waiting.

### Exercise 3 — Non-Zero Exit Code

Does `waitFor()` throw an exception when the child returns exit code 1?

**Answer:** No. It returns the number 1; the application interprets it according to the executable's contract.

### Exercise 4 — Interrupt

If a thread is interrupted while calling waitFor, does the process stop automatically?

**Answer:** No. The thread receives InterruptedException; the application must decide whether to call destroy to cancel the process.

### Exercise 5 — Pipe Deadlock

Why should you not call waitFor before reading stdout/stderr of a process that may produce large output?

**Answer:** Pipes can fill up, the child blocks on write and cannot finish; the parent thread continues waiting, potentially causing deadlock.

### Exercise 6 — Timeout

Which Java version introduced the waitFor overload accepting a timeout and what does it return when time expires?

**Answer:** Java 8; returns false if the process still has not finished.

### Exercise 7 — onExit

Which version introduced `Process.onExit()` and what type does it return?

**Answer:** Java 9; returns `CompletableFuture<Process>` that completes when the process exits.

### Exercise 8 — Distinguishing Timeout Status

Is a timeout an exit code returned by the subprocess?

**Answer:** No. Timeout is an application wait status; only when the process exits is there an actual exit code.

## 24. Key Takeaways When Applying in Modern Java

**`waitFor()` waits for the process to exit and returns the exit code; `exitValue()` only reads an already-available exit code and throws `IllegalThreadStateException` if the process is still running.** Code 0 usually indicates success, but the meaning of every code must follow the executable's contract. A non-zero exit code does not automatically cause waitFor to throw an exception.

`waitFor()` can be interrupted; interrupting the thread does not automatically cancel the process. If a task is cancelled, the application must decide whether to destroy the process, close streams, and release readers/executors. Do not wait on a process before consuming large output: read stdout/stderr concurrently to prevent pipe deadlock, then wait for readers to finish and check the exit code.

Java 8 added timed waitFor, isAlive, and destroyForcibly; Java 9 added onExit with CompletableFuture. Timeouts, cancellation, launch failures, and exit codes are distinct outcomes and should be represented separately. These principles make external program integration observable, controllable, and properly error-handled in modern Java.
