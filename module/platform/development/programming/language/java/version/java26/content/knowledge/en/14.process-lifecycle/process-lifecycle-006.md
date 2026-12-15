# `waitFor`, `exitValue`, and Handling Exit Codes

When Java launches an external program with `ProcessBuilder.start()`, the JVM receives a `Process` object to monitor and control the child process. `waitFor()` waits for the process to terminate and returns its exit code; `exitValue()` only reads the available exit code and throws `IllegalThreadStateException` if the process is still running. The two methods serve two different purposes: waiting for termination and querying the terminated status.

In Java 26, `Process` also implements `Closeable`/`AutoCloseable`. `Process.close()` closes the communication streams and waits for the process to terminate; if the thread is interrupted while `close()` is waiting, the process is forcibly terminated and `close()` continues waiting for it to stop. This is an important change when using `try-with-resources` to manage the process lifecycle. `waitFor(Duration)` has been available since Java 24 and remains a current API in Java 26. These APIs belong to stable Java SE, not preview or incubator. [Java 26 `Process`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html) · [Java 26 `ProcessBuilder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html).

## 1. Basic Lifecycle of a Process

`ProcessBuilder` describes the program to run, arguments, working directory, environment, and how stdin/stdout/stderr are wired. Call `start()` to create an operating system process and receive a `Process`:

```java
List<String> command = List.of("java", "-version");
ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Typical lifecycle:

```text
Java application
      |
      | ProcessBuilder.start()
      v
 OS process is created
      |
      +---- stdin  <---- Process.getOutputStream()/outputWriter()
      |
      +---- stdout ----> Process.getInputStream()/inputReader()
      |
      +---- stderr ----> Process.getErrorStream()/errorReader()
      |
      v
 Process is running
      |
      +---- waitFor() --------------------> wait until termination
      |                                         |
      +---- waitFor(Duration) ------------> bounded wait
      |                                         |
      +---- onExit() ----------------------> receive asynchronous signal
      |                                         |
      v                                         v
 Process has terminated <------------------ exit code available
      |
      +---- exitValue() ----> read exit code
      |
      +---- close() --------> close streams and wait for termination (Java 26+)
```

A `Process` is not a Java thread. It represents a process managed by the operating system; its lifecycle does not automatically end just because the `Process` variable is no longer referenced. If an application drops the reference without closing streams or managing the process, the child process may continue running.

Since Java 5, `ProcessBuilder.start()` is the preferred way to create a process. `ProcessBuilder` accepts a list of command and arguments, avoiding concatenating a shell string and relying on how the shell parses spaces, quotes, or special characters. Pass each argument as a separate element in `List<String>`.

## 2. `waitFor()` Waits and Returns the Exit Code

Signature:

```java
public abstract int waitFor() throws InterruptedException
```

`waitFor()` blocks the calling thread until the process terminates. If the process has already terminated before the call, the method returns immediately. The return value is the child program's exit code.

```java
try (Process process = new ProcessBuilder("java", "-version").start()) {
    int exitCode = process.waitFor();

    if (exitCode == 0) {
        System.out.println("Process completed successfully");
    } else {
        System.err.println("Process failed with exit code: " + exitCode);
    }
}
```

By common convention, `0` indicates normal termination; a non-zero value usually indicates an error or a special status defined by the child program. Java does not enforce a uniform meaning for every non-zero code. The meaning of those values belongs to the contract of the invoked executable and may depend on the operating system.

`waitFor()` does not automatically read stdout or stderr. It only waits for the process to terminate. If the child program writes data to a pipe and the pipe fills up because Java does not read it, the child program may block on write; in that case `waitFor()` will also wait forever. You must manage the streams alongside waiting for the process, or redirect output to a file/other destination.

### `InterruptedException`

If the waiting thread is interrupted, `waitFor()` stops waiting and throws `InterruptedException`. Interrupting a Java thread does not automatically terminate the operating system process. The application must decide whether to continue waiting, send a termination signal, or forcibly kill the process.

If the current method can declare `throws InterruptedException`, propagate the exception to the caller so the caller can decide the cancellation policy. If catching the exception to end the task, restore the interrupt status when not rethrowing the exception:

```java
try (Process process = new ProcessBuilder(command).start()) {
    try {
        int exitCode = process.waitFor();
        handleExitCode(exitCode);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
```

In Java 26, when the exception exits the block, `Process.close()` is called automatically. Because the interrupt status was restored, the wait inside `close()` is interrupted; per the Java 26 contract, close forcibly terminates the process, waits for it to finish, and then restores the interrupt status. If not using `Process.close()` or targeting a runtime older than Java 26, manually call `destroyForcibly()` and wait for the process to finish before returning control.

## 3. `exitValue()` Only Reads the Terminated Status

Signature:

```java
public abstract int exitValue()
```

`exitValue()` does not wait for the process. It returns the exit code if the process has terminated. If the process is still alive, the method throws `IllegalThreadStateException`.

```java
if (process.isAlive()) {
    System.out.println("Process is still running");
} else {
    int exitCode = process.exitValue();
    System.out.println("Exit code: " + exitCode);
}
```

Do not use `exitValue()` as a waiting mechanism. Nor do you need to call `exitValue()` right after `waitFor()` if you only want the exit code, because `waitFor()` already returns that exact code:

```java
int exitCode = process.waitFor(); // Already has the exit code
```

`isAlive()` is useful for observing state, but if the goal is to retrieve the exit code after completion, call `waitFor()` or `waitFor(Duration)` first. Do not rely on the sequence `isAlive()` followed by `exitValue()` to synchronize across multiple threads; the process can change state between the two calls.

| Process state | `waitFor()` | `exitValue()` |
|---|---|---|
| Already terminated before call | Returns the exit code immediately. | Returns the exit code. |
| Running | Blocks the thread until termination. | Throws `IllegalThreadStateException`. |
| Waiting thread interrupted | Throws `InterruptedException`; the process may still continue running. | Does not wait so does not throw `InterruptedException`; throws `IllegalThreadStateException` if the process is still alive. |

## 4. Bounded Waiting with `waitFor(Duration)`

Java 24 added the overload accepting `Duration`, which remains available in Java 26:

```java
public boolean waitFor(Duration duration) throws InterruptedException
```

The method returns:

- `true`: the process terminated on or before the wait deadline.
- `false`: the deadline elapsed and the process has still not terminated.

A timeout does not automatically destroy the process. If it returns `false`, the process may still be running and still needs to be managed. If `Duration` is non-positive, the method returns `false` immediately when the process is still alive; if the process has already terminated, it returns `true`.

```java
import java.time.Duration;

boolean finished = process.waitFor(Duration.ofSeconds(5));

if (finished) {
    int exitCode = process.exitValue();
    System.out.println("Exited with: " + exitCode);
} else {
    System.out.println("Still running after five seconds");
    // Process is still alive. Must decide whether to wait further or terminate.
}
```

The older overload `waitFor(long timeout, TimeUnit unit)` remains a current API and can be used when a codebase accepts timeouts in `TimeUnit`:

```java
boolean finished = process.waitFor(5, TimeUnit.SECONDS);
```

When writing new code in Java 26, `Duration` is generally easier to read and composes naturally with other time APIs. Do not confuse `waitFor(Duration)` with `ProcessHandle.onExit()`: one is a bounded synchronous wait, while the other provides an asynchronous completion signal.

### Timeouts Must Be Paired with a Termination Policy

The example below waits up to 5 seconds, requests normal termination, grants 1 more second for the process to stop on its own, and then forcibly terminates:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeoutException;

static int runWithTimeout(List<String> command)
        throws IOException, InterruptedException, TimeoutException {

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD);

    try (Process process = builder.start()) {
        if (!process.waitFor(Duration.ofSeconds(5))) {
            process.destroy();

            if (!process.waitFor(Duration.ofSeconds(1))) {
                process.destroyForcibly();
                process.waitFor(); // Wait to confirm the process has terminated
            }

            throw new TimeoutException("Process exceeded five seconds");
        }

        return process.exitValue();
    }
}
```

`destroy()` requests terminating the process normally if the platform supports it; the actual mechanism depends on the implementation and operating system. `supportsNormalTermination()` reports whether the implementation supports normal termination. If the process does not stop within the grace period, `destroyForcibly()` requests forcible termination. After this call, the process may still be alive briefly; call `waitFor()` to wait for actual termination.

In this example, stdout and stderr are redirected to `DISCARD` because the program does not need to read output. This prevents pipes from filling while waiting. If output must be saved, redirect to files or read the streams properly.

## 5. Reading stdout and stderr to Avoid Deadlocks

By default, `ProcessBuilder` connects the three streams of the child process to the Java process via pipes:

- `Process.getOutputStream()` is the write end to the child process's stdin.
- `Process.getInputStream()` is the read end from the child process's stdout.
- `Process.getErrorStream()` is the read end from the child process's stderr.

Pipe buffer capacity is finite. If the child process writes large amounts of data to stdout or stderr while Java only calls `waitFor()`, the buffer can fill up. The child process blocks on write and cannot finish; Java keeps waiting for the process to terminate. This is a common form of deadlock.

### Merging stderr into stdout

If you do not need to distinguish normal output from error messages, use `redirectErrorStream(true)` to merge the two streams. Read output until EOF, then retrieve the exit code:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

record ProcessResult(int exitCode, List<String> output) {}

static ProcessResult capture(List<String> command)
        throws IOException, InterruptedException {

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectErrorStream(true);

    try (Process process = builder.start();
         BufferedReader reader = process.inputReader(StandardCharsets.UTF_8)) {

        // Sample program does not need stdin; close to send EOF to child process.
        process.getOutputStream().close();

        List<String> lines = reader.lines().toList();
        int exitCode = process.waitFor();

        return new ProcessResult(exitCode, List.copyOf(lines));
    }
}
```

When `redirectErrorStream(true)` is enabled, stderr is sent to the same destination as stdout; `getErrorStream()` returns a null input stream. The example explicitly uses UTF-8 to read output. If the executable uses a different encoding, select the corresponding `Charset`.

`reader.lines().toList()` holds the entire output in memory. Use it only when the output size is bounded. For large or unbounded output, read line by line and process immediately, or redirect directly to a file:

```java
ProcessBuilder builder = new ProcessBuilder(command)
        .redirectErrorStream(true)
        .redirectOutput(ProcessBuilder.Redirect.appendTo(logFile.toFile()));
```

When output is redirected to a file, `process.getInputStream()` is no longer a pipe containing output; it is a null input stream. Java can wait for the process without needing to drain stdout.

### When stdout and stderr Must Be Kept Separate

If you need to distinguish data from errors, you must read both streams concurrently. You can use two independent reader tasks, each consuming one stream while the coordinating thread waits for the process. Do not read all of stdout before reading stderr if the process can fill stderr before closing stdout; the reverse applies as well.

A simpler option is redirecting one or both streams to separate files. Choose the approach that fits the output volume, log ordering requirements, and file read error handling.

### Sending Input to the Child Process

If the child process needs data from stdin, write using `outputWriter(Charset)` or `getOutputStream()`. Close the writer once finished sending so the child process receives EOF:

```java
try (var writer = process.outputWriter(StandardCharsets.UTF_8)) {
    writer.write("input line 1\n");
    writer.write("input line 2\n");
} // close() sends EOF to the child process's stdin
```

Do not leave stdin open if the child program requires EOF to finish reading data. Also, if writing large amounts of data, ensure the child process is actively reading stdin; otherwise, the stdin pipe can also fill up and block the Java write operation.

## 6. `Process.close()` in Java 26

Java 26 adds `Process.close()` and makes `Process` implement `Closeable`/`AutoCloseable`. This allows managing the process lifecycle with `try-with-resources`:

```java
try (Process process = new ProcessBuilder(command).start()) {
    // Communicate with process, read output, and wait for termination.
    int exitCode = process.waitFor();
    handleExitCode(exitCode);
}
```

Contract of `close()`:

1. Closes all reader and writer streams of the process.
2. Waits for the process to terminate.
3. If the thread is interrupted while `close()` is waiting, the process is forcibly terminated; `close()` continues waiting for the process to terminate.
4. Restores the interrupt status before returning or throwing `IOException`.
5. If closing streams produces an `IOException`, the exception is thrown after the process has terminated; subsequent stream-closing errors are added as suppressed exceptions.
6. Calling `close()` multiple times is safe; after being closed, subsequent calls do nothing.

`close()` is not a timeout API. If closing the streams does not cause the process to terminate, `close()` can wait for a long time or indefinitely. If a time limit is needed, call `waitFor(Duration)` first, then apply `destroy()`/`destroyForcibly()` according to a defined policy.

If stdout/stderr data or the exit code is needed, read the streams and wait for the process before calling `close()`. The Java 26 documentation explicitly states that unread stream contents are discarded upon closing; if the exit code matters, wait for the process to terminate before closing. In `try-with-resources`, closing happens automatically when leaving the block.

### Handling Interruption When Using try-with-resources

`waitFor()` throws `InterruptedException` and typically clears the interrupt status when throwing. If the exception propagates out of the block, `Process.close()` will be invoked afterward. For `close()` to recognize the interrupt and terminate the process if needed, restore the interrupt status before exiting the block:

```java
try (Process process = new ProcessBuilder(command).start()) {
    try {
        int exitCode = process.waitFor();
        handleExitCode(exitCode);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
```

When `close()` runs with the interrupt status set, the wait operation inside close is interrupted; per the Java 26 contract, close forcibly terminates the process, waits for it to stop, and re-sets the interrupt status. If not using `Process.close()` or targeting a runtime below Java 26, manually manage process termination and stream closing in `finally`.

Do not use `close()` as a way to get the exit code: the method does not return an exit code. Call `waitFor()` first if the exit code is needed.

## 7. `onExit()` for Asynchronous Processing Flows

If you do not want to block the current thread, use `Process.onExit()`. The method returns a `CompletableFuture<Process>` that completes when the process terminates, regardless of whether the exit code is `0` or non-zero.

```java
Process process = new ProcessBuilder(command).start();

CompletableFuture<Integer> exitCodeFuture = process.onExit()
        .thenApply(Process::exitValue);

exitCodeFuture.thenAccept(code -> {
    if (code == 0) {
        System.out.println("Process succeeded");
    } else {
        System.err.println("Process failed: " + code);
    }
});
```

`onExit()` only notifies that the process has terminated. The Future does not treat a non-zero exit code as an automatic failure; the application must check `exitValue()` in the callback. If a synchronous result is needed later, you can wait on the future, though the thread calling `get()` or `join()` can still block.

When running multiple processes in parallel, `onExit()` allows attaching callbacks and continuing other work. However, you still must manage stdout/stderr, close streams, and release resources. Do not treat future completion as a substitute for reading process output.

## 8. Exit Codes and Application-Layer Handling Rules

An exit code is an integer returned by the child program to the operating system. Java passes that value to the application through `waitFor()` or `exitValue()`; Java does not interpret this code according to a universal table across all executables.

A common convention:

| Exit code | Common interpretation |
|---|---|
| `0` | Completed successfully. |
| Non-zero | Error or an unsuccessful status according to the program's contract. |

For tools developed by your own team, clearly define exit codes in the CLI documentation, e.g., `2` for invalid input, `3` for invalid configuration, `4` for business errors. Do not impose those codes on third-party tools unless that tool's documentation specifies them.

Do not assume error codes have identical meanings across Windows, Linux, and macOS. Nor should you infer that every non-zero code has the same severity. Map exit codes to exceptions or application-level business outcomes according to the executable's contract:

```java
static void checkExitCode(int exitCode) throws IOException {
    switch (exitCode) {
        case 0 -> { /* success */ }
        case 2 -> throw new IOException("Input arguments are invalid");
        case 3 -> throw new IOException("Configuration is invalid");
        default -> throw new IOException(
                "External command failed with exit code " + exitCode
        );
    }
}
```

Codes `2` and `3` in the example are merely illustrative contracts of an application-controlled executable. For other programs, consult that program's official documentation.

## 9. Exceptions and Situations to Distinguish

| Situation | API/exception | Meaning and handling |
|---|---|---|
| Cannot create process | `ProcessBuilder.start()` throws `IOException` | Executable does not exist, insufficient permissions, I/O error, or OS error. Check executable, path, permissions, and working directory. |
| Empty command or null command element | `IndexOutOfBoundsException` or `NullPointerException` | Validate the command list before calling `start()`. |
| Calling `exitValue()` while process is running | `IllegalThreadStateException` | Use `waitFor()` or check status before reading. |
| Thread in `waitFor()` is interrupted | `InterruptedException` | Waiting for exit stopped; process is not automatically terminated. Decide termination policy and restore interrupt status when appropriate. |
| `waitFor(Duration)` times out | Returns `false` | Process is still running; timeout does not auto-destroy. Send `destroy()` or `destroyForcibly()` if policy requires. |
| Stream read/write error | `IOException` | Handle I/O separately; close streams and ensure the process is cleaned up. |
| `Process.close()` interrupted while waiting | Does not throw `InterruptedException`; forcibly terminates process, waits for exit, then restores interrupt status. | This is specific behavior of `close()` in Java 26. |
| Process ends with non-zero exit code | Does not automatically throw an exception | Inspect the code and map it according to the child program's contract. |

## 10. Common Design Mistakes

| Error-prone approach | Why it fails | Correct approach |
|---|---|---|
| Calling `waitFor()` before reading stdout/stderr | Pipes have bounded buffers; child process can block on write. | Drain streams concurrently, merge stderr/stdout, or redirect to files. |
| Calling `exitValue()` to wait | Method does not block; throws `IllegalThreadStateException` if process is still running. | Use `waitFor()`. |
| Treating timeout `false` as process terminated | `waitFor(Duration)` only ends waiting; the process continues running. | Proactively destroy, wait a grace period, then destroy forcibly if needed. |
| Treating Java thread interrupt as process termination | `InterruptedException` only stops the wait operation. | Apply an explicit process termination policy and wait for the process to stop. |
| Not closing stdin after sending input | Child process may wait for EOF forever. | Close `OutputStream`/`BufferedWriter` after finishing sending. |
| Reading only stdout and ignoring stderr | stderr can fill its pipe and block the child process. | Read both streams concurrently or use `redirectErrorStream(true)`. |
| Using `Process.close()` as a timeout | `close()` waits for the process to terminate and has no deadline parameter. | Use `waitFor(Duration)` and a destroy policy before close. |
| Assuming process disappears when reference is lost | OS process can continue running after Java no longer holds `Process`. | Retain handle, track completion, and close streams/process properly through lifecycle. |
| Concatenating command into one shell string | Spaces and special characters may be misparsed; can introduce command injection. | Use `ProcessBuilder(List<String>)` and pass each argument separately. |

## 11. Comprehensive Practical Exercise

Write a function that runs a check tool with a 10-second deadline, saves output to a file, and returns the exit code. The template below redirects stdout and stderr to the same file so Java does not need to read pipes:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeoutException;

static int runTool(List<String> command, Path logFile)
        throws IOException, InterruptedException, TimeoutException {

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectErrorStream(true)
            .redirectOutput(ProcessBuilder.Redirect.to(logFile.toFile()));

    try (Process process = builder.start()) {
        if (!process.waitFor(Duration.ofSeconds(10))) {
            process.destroy();

            if (!process.waitFor(Duration.ofSeconds(2))) {
                process.destroyForcibly();
                process.waitFor();
            }

            throw new TimeoutException("Tool did not finish within 10 seconds");
        }

        int exitCode = process.exitValue();
        if (exitCode != 0) {
            System.err.println("Tool failed. See log: " + logFile);
        }
        return exitCode;
    }
}
```

This function demonstrates several key decisions:

1. Command is a list of arguments, not a shell string.
2. stdout and stderr are merged and written directly to a file.
3. `waitFor(Duration)` bounds the wait time.
4. On timeout, the function requests normal termination first; if unsuccessful, it forcibly terminates and waits for exit.
5. Exit code is read only after confirming the process has terminated.
6. `try-with-resources` calls `Process.close()` to close streams and ensure process lifecycle cleanup in Java 26.

In a real environment, check write permissions and log file size, limit output, resolve the executable from trusted configuration, and avoid passing secrets in command arguments because the operating system process list may expose the command line.

## 12. Java Compatibility and API Status

The APIs in this lesson are stable Java SE APIs:

| API | Available since | Status in Java 26 |
|---|---:|---|
| `Process.waitFor()` | Java 1.0 | Stable API. |
| `Process.exitValue()` | Java 1.0 | Stable API. |
| `ProcessBuilder.start()` | Java 1.5 | Preferred way to create processes. |
| `waitFor(long, TimeUnit)` | Java 1.8 | Still supported. |
| `Process.onExit()` | Java 9 | Stable asynchronous API. |
| `Process.inputReader()` / `outputWriter()` | Java 17 | Charset-aware text read/write API, still current. |
| `waitFor(Duration)` | Java 24 | `Duration`-based timeout API, still current. |
| `Process.close()` | Java 26 | New in Java 26; `Process` implements `Closeable`/`AutoCloseable`. |

No `--enable-preview` or `--add-modules` is needed to use `Process`, `ProcessBuilder`, `Duration`, or `ProcessHandle`; all belong to Java SE and the `java.base` module. When compiling with a newer JDK while targeting Java 26, you can restrict the API using `javac --release 26`.

Note when supporting runtimes older than Java 26: `Process.close()` did not exist prior to Java 26, so this method cannot be called if the application must run on JDK 25 or below. `waitFor`, `exitValue`, `waitFor(Duration)`, and `onExit` each have their own release versions in the table above. Choose APIs according to your actual runtime baseline.

## 13. Pre-Deployment Checklist

- [ ] Used `ProcessBuilder` and passed command/arguments as separate elements.
- [ ] Handled `IOException` if the process cannot be created.
- [ ] Used `waitFor()` to retrieve exit code or `waitFor(Duration)` to bound time.
- [ ] Never called `exitValue()` before confirming the process has terminated.
- [ ] Understood that `waitFor(Duration)` returning `false` does not auto-destroy the process.
- [ ] Defined exit code meanings per the executable's contract; only treated `0` as success by general convention.
- [ ] Read stdout and stderr, merged them, or redirected them to avoid full pipes and deadlocks.
- [ ] Closed stdin when the child process requires EOF.
- [ ] Defined a destroy/grace-period/destroy-forcibly policy on timeout or cancellation.
- [ ] Handled `InterruptedException` and interrupt status properly.
- [ ] Used `Process.close()` in Java 26 to manage streams and process lifecycle; did not confuse close with timeout.
- [ ] Checked output limits, log file permissions, and avoided passing secrets via the command line.
- [ ] Verified JDK baseline and did not enable unnecessary preview/incubator flags.

## Official References

- [Java SE 26 — `Process`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html)
- [Java SE 26 — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE 26 — `ProcessHandle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html)
- [Java SE 26 — `ProcessBuilder.Redirect`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html)
- [Java SE 26 — `Duration`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Duration.html)
- [Java SE 26 Core Libraries Guide — Process API Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf)

*Content updated: 27-11-2026. `waitFor`, `exitValue`, `waitFor(Duration)`, and `Process.close()` are stable Java SE APIs in JDK 26; verify the exit code contract and stream management of the specific executable before deployment.*
