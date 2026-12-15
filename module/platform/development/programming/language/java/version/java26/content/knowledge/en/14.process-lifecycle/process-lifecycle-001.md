# Process Implements AutoCloseable and Closeable Since Java 26

When Java launches an external program using `ProcessBuilder.start()`, the application receives a `Process` object to send data to stdin, read stdout/stderr, wait for termination, and retrieve the exit code. Before Java 26, `Process` could not be placed directly in the resource header of `try-with-resources`; developers had to close the streams manually and manage the process lifecycle themselves. Starting in Java 26, `Process` implements `Closeable` and therefore is also `AutoCloseable`.

This addition makes releasing child process resources more explicit. When the `try` block exits, `Process.close()` closes the process's readers/writers and waits for the process to terminate. However, `close()` is not a timeout operation and is not synonymous with `destroy()`: if the child program does not exit after the streams are closed, the call may continue waiting. To control execution time, applications still need `waitFor(Duration)`, `destroy()`, and `destroyForcibly()` according to their own policy.

## Learning Objectives

After this lesson, you will be able to:

- Explain the change to `Process` in Java 26 and the relationship between `Closeable` and `AutoCloseable`.
- Manage child processes with `try-with-resources` and understand the exact behavior of `Process.close()`.
- Read stdout/stderr, send stdin, close input to signal EOF, and retrieve the exit code in the right order.
- Avoid deadlocks caused by pipe buffers when a child program writes a large amount of data.
- Combine `waitFor(Duration)`, `destroy()`, and `destroyForcibly()` to enforce timeouts.
- Distinguish between closing a stream, closing the `Process` object, and requesting the operating system to terminate the process.
- Assess compatibility when compiling for JDK versions prior to Java 26.

## 1. Process Manages an Operating System Process and I/O Channels

`ProcessBuilder` describes the command, arguments, working directory, environment, and standard I/O redirection. Calling `start()` creates an operating system process and returns a `Process` representing it.

By default, Java connects the three standard channels of the child process to pipes accessible by the parent process:

| Child process side | Java-side API | Data direction |
|---|---|---|
| stdin | `getOutputStream()` or `outputWriter()` | Java writes; child program reads |
| stdout | `getInputStream()` or `inputReader()` | Child program writes; Java reads |
| stderr | `getErrorStream()` or `errorReader()` | Child program writes; Java reads |

The API names are from the parent process's perspective. Therefore, `Process.getOutputStream()` is the stream Java writes data into for the child program to receive via stdin; `Process.getInputStream()` is the stream Java reads the child program's stdout from.

Example of launching a command:

```java
import java.io.IOException;
import java.util.List;

public class StartProcess {
    public static void main(String[] args) throws IOException {
        List<String> command = List.of("java", "--version");
        ProcessBuilder builder = new ProcessBuilder(command);

        Process process = builder.start();
        System.out.println("PID: " + process.pid());
    }
}
```

This example only demonstrates creating a process. When the application no longer needs the process or I/O channels, it must manage the lifecycle and close resources. Never assume that dropping the reference to `Process` automatically kills the process; the child process may continue running independently.

You should pass the executable and each argument as separate elements of `List<String>` or varargs to `ProcessBuilder`. Avoid concatenating an entire command into a single shell string and appending untrusted data to it. `ProcessBuilder.start()` is the recommended way to create a process; `Runtime.exec` still exists, but there is no need to use it in new examples.

## 2. Change in Java 26: Process Is Closeable and AutoCloseable

Starting in Java 26, the API declaration of `Process` implements `Closeable`. Because `Closeable` extends `AutoCloseable`, a `Process` can be managed directly in `try-with-resources`:

```java
try (Process process = new ProcessBuilder("java", "--version").start()) {
    // Read output, wait for the process, and check the exit code.
}
```

Key points of `Process.close()` in Java 26:

- Closes all readers and writers attached to the process's standard input, output, and error.
- Waits for the operating system process to terminate.
- Is idempotent: calling `close()` again after the process has already been closed has no effect.
- Throws `IOException` if closing one or more streams encounters an error; any additional closing errors are attached as suppressed exceptions.
- If the thread calling `close()` is interrupted while waiting for the process to terminate, the implementation calls `destroyForcibly()`, continues waiting for the process to terminate, and restores the interrupted status before returning or throwing `IOException`.
- If stdout or stderr data is still needed, it must be read before calling `close()`. Unread data will be discarded.
- If the exit code is needed, `waitFor()` must be called before `close()`; `close()` does not return an exit code.

The `close()` method was added in Java 26. It is a standard API, not preview or incubator, and does not require `--enable-preview`.

## 3. close() Is Not destroy()

Three operations are often confused:

| Operation | Meaning | Expected outcome |
|---|---|---|
| Closing a stream, e.g. `process.getOutputStream().close()` | Ends a communication channel | The other end receives EOF/channel closure; the child process may exit if it handles EOF |
| `process.close()` | Closes the process's readers/writers and waits for the process to terminate | Releases I/O resources and waits for the process to exit; has no built-in timeout |
| `process.destroy()` / `destroyForcibly()` | Requests the operating system to terminate the process | `destroy()` is platform-dependent; `destroyForcibly()` requests forcible termination |

Closing a stream on one end does not directly send a kill command to the process on the other end. Typically, a child program receives EOF on stdin and exits on its own. If the program ignores EOF, waits for more data, or is executing work unrelated to stdin, `Process.close()` may wait for a very long time.

Therefore, do not use `close()` as a timeout mechanism for an untrusted process or one that might hang. Set a deadline using `waitFor(Duration)`; when the deadline expires, request termination and wait for the process to actually finish before leaving the managed scope.

## 4. Example: Reading Output and Retrieving the Exit Code with try-with-resources

When the child program is known to produce finite output and then exit, you can merge stdout and stderr so only one pipe needs to be read. After reading all the data, call `waitFor()` to retrieve the exit code, and let `try-with-resources` close the reader and the process:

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

        // No stdin data is sent; close so the child program receives EOF.
        process.getOutputStream().close();

        // Only suitable for commands with finite output that will terminate.
        List<String> output = reader.lines().toList();

        // Must retrieve the exit code before Process.close() is called.
        int exitCode = process.waitFor();
        return new ProcessResult(exitCode, output);
    }
}
```

When exiting the block, resources are closed in the reverse order of declaration: `reader` first, then `process`. Since the reader has already read to EOF, there is no remaining data to keep. `Process.close()` closes the remaining streams, and `waitFor()` returns immediately because the process has already terminated.

In this example, `redirectErrorStream(true)` merges stderr into stdout. If you need to distinguish the two outputs, do not read all of stdout before reading stderr while the process is running; read both streams concurrently or redirect them to separate files. Otherwise, the pipe of the unread stream may fill up and block the child program.

Do not use `reader.lines().toList()` for unbounded or very large output because the entire result will be held in memory. For large logs, read line by line and write to a file/consumer or use `ProcessBuilder.redirectOutput(...)`.

## 5. Sending Data to stdin and Signaling EOF

When a child process reads stdin until EOF, you must close the writer after finishing sending data. `flush()` only pushes buffered data; it does not signal that input has ended.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.util.List;

static int sendText(List<String> command, String text)
        throws Exception {

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectErrorStream(true);

    try (Process process = builder.start();
         BufferedWriter writer = process.outputWriter(StandardCharsets.UTF_8);
         BufferedReader reader = process.inputReader(StandardCharsets.UTF_8)) {

        writer.write(text);
        writer.newLine();
        writer.close(); // Sends EOF to the child program's stdin.

        reader.lines().forEach(System.out::println);
        return process.waitFor();
    }
}
```

This example illustrates the flow of sending data and then reading the response. The actual command must be chosen so that it reads stdin and replies according to a known protocol. When using these resources in the same `try`, the writer and reader are closed before the process. `Process.close()` closes the streams again; closing the process is idempotent, and closing an already closed stream generally has no effect.

If the child program both reads stdin and writes large amounts of stdout, make sure output is drained while input is being sent. Writing all input first and only then reading output can deadlock if the stdout buffer fills up while the child program waits for Java to read.

## 6. Avoiding Deadlocks Caused by stdout and stderr

Process standard I/O is typically connected by pipes with finite capacity. If the child program fills up the stdout or stderr pipe, its write operation blocks until the parent process reads the data. If Java is waiting for the process to exit without reading the pipe, both sides can wait on each other indefinitely.

Appropriate ways to handle this:

- Use `redirectErrorStream(true)` when you do not need to distinguish stdout and stderr; read a single pipe.
- Use `redirectOutput(file)` and `redirectError(file)` or `Redirect.appendTo(file)` so the OS writes to files instead of in-memory pipes.
- If you must read the two streams separately, run two concurrent reading tasks; call `waitFor()` only after draining is properly arranged.
- Do not retain unbounded output in a `List<String>` or `StringBuilder`; bound the size or stream directly to storage.
- If the process needs input, send data and close stdin at the right time; do not leave the child program waiting for EOF while Java waits for stdout.

Example of redirecting output and error to files:

```java
import java.io.File;
import java.util.List;

ProcessBuilder builder = new ProcessBuilder(List.of("tool", "--run"));
builder.redirectOutput(new File("tool-output.log"));
builder.redirectError(new File("tool-error.log"));

try (Process process = builder.start()) {
    process.getOutputStream().close(); // No input from Java.
    int exitCode = process.waitFor();
    System.out.println("Exit code: " + exitCode);
}
```

When stdout/stderr is redirected, the corresponding `getInputStream()` or `getErrorStream()` returns a null input stream; reading from it immediately receives EOF. Do not attempt to read the same channel through both `getInputStream()` and `inputReader()` on the same process, because the reader maintains its own buffer and the two read paths will compete for data.

## 7. Setting a Timeout and Terminating Processes in a Controlled Manner

`Process.waitFor(Duration)` has been available since Java 24 and remains usable in Java 26. The method returns `true` if the process terminated within the deadline, and `false` if the time elapsed. This is the tool to decide when termination is needed; `Process.close()` itself does not accept a timeout.

The example below redirects output to a file to avoid full pipes, closes stdin because no data needs to be sent, waits for a deadline, and then attempts normal termination before resorting to forcible termination:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

static int runWithTimeout(List<String> command, Path logFile)
        throws IOException, InterruptedException {

    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectErrorStream(true)
            .redirectOutput(logFile.toFile());

    try (Process process = builder.start()) {
        process.getOutputStream().close();

        if (!process.waitFor(Duration.ofSeconds(30))) {
            process.destroy();

            if (!process.waitFor(Duration.ofSeconds(2))) {
                process.destroyForcibly();
                process.waitFor();
            }

            throw new IOException("Process timed out: " + process.pid());
        }

        return process.exitValue();
    }
}
```

This workflow consists of the following steps:

1. Wait up to 30 seconds.
2. If the process is still alive, call `destroy()` to request that the operating system terminate it normally if the platform supports it.
3. Wait an additional 2 seconds.
4. If it is still alive, call `destroyForcibly()` and wait for the process to terminate.
5. When exiting the block, `Process.close()` closes the streams and confirms the process has terminated.

`destroy()` has platform-dependent behavior; check `supportsNormalTermination()` if your logic needs to know whether the implementation supports normal termination. `destroyForcibly()` also does not guarantee the process disappears immediately; if the exit status is needed, wait with `waitFor()` before calling `exitValue()`.

The snippet above uses `IOException` to report a timeout for brevity. In an application, you can define a dedicated `ProcessTimeoutException` to distinguish timeouts from read/write errors. If the thread is interrupted during `waitFor`, propagate `InterruptedException` or handle it according to application policy. When the block exits via an exception, `Process.close()` is still called; if `close` is waiting when the thread is interrupted, it will forcibly destroy the process, continue waiting, and then restore the interrupt status.

## 8. Resource Closing Order and Suppressed Exceptions

`try-with-resources` closes resources in the reverse order of declaration. For example:

```java
try (Process process = builder.start();
     BufferedReader output = process.inputReader(StandardCharsets.UTF_8);
     BufferedReader error = process.errorReader(StandardCharsets.UTF_8)) {
    // Use the resources.
}
```

The closing order is `error`, `output`, then `process`. When `Process.close()` runs, it closes all remaining readers/writers attached to the process and waits for the process to terminate. If a reader is already closed, the process no longer needs to use it. When an exception occurs in the `try` body and closing a resource also throws an exception, the closing exception is retained as a suppressed exception on the primary exception.

`Process.close()` throws `IOException`, so the calling method needs to declare or handle the exception. Do not ignore close errors if the application needs to ensure that the process and operating system handles have been released.

If the exit code is needed, call `waitFor()` before closing the process. If `close()` is called first, unread data may be discarded and `close()` does not return the exit code. After the process has terminated, `exitValue()` can be called; if called while the process is still running, the method throws `IllegalThreadStateException`.

## 9. Process.close() Does Not Automatically Manage the Entire Process Tree

`Process` represents a single process. A child program may spawn additional child or grandchild processes. Closing the `Process` object should not be assumed to automatically clean up all descendants across all platforms.

If an application needs to manage a process tree:

- Use `process.toHandle()` to obtain a `ProcessHandle`.
- Use `children()` or `descendants()` to obtain a snapshot of child/descendant processes.
- Apply an appropriate termination policy to the handles that need to be managed, then wait for them to terminate.
- Consider platform characteristics, user permissions, and the possibility that the process spawns additional descendants while the snapshot is being collected.

`ProcessHandle.descendants()` returns a snapshot, not a process group whose lifecycle is bound like structured concurrency. If the child program spawns a descendant after the snapshot timestamp, the new descendant might not be in the retrieved list. Applications running long-lived tools need their own process-tree policy or should rely on OS/container process management mechanisms.

## 10. Comparison with JDK Versions Prior to Java 26

| Capability | JDK 25 and earlier | Java 26 and later |
|---|---|---|
| `ProcessBuilder.start()` | Yes | Yes |
| `waitFor()` and `waitFor(Duration)` | Yes; `Duration` since JDK 24 | Yes |
| `inputReader`, `errorReader`, `outputWriter` | Since JDK 17 | Yes |
| `Process` implements `Closeable`/`AutoCloseable` | No | Since JDK 26 |
| Using `try (Process p = builder.start())` | Does not compile because `Process` is not `AutoCloseable` | Compiles |
| `Process.close()` | Not available | Since JDK 26; closes streams and waits for the process to terminate |

If an application still needs to compile with `--release 25` or run on JDK 25, `Process` cannot be used directly as a resource. In that case, you must explicitly close stdin/stdout/stderr, wait for the process, and have a separate timeout/termination branch. `ProcessBuilder`, `waitFor`, `destroy`, and the I/O APIs are still usable; the new part in Java 26 mainly simplifies consolidating closing responsibilities into `try-with-resources`.

Do not enable `--enable-preview` for this feature. If the compiler reports that `close()` cannot be found or does not allow `Process` in try-with-resources, check `javac --version`, `--release`, and the JDK actually being used for compilation.

## 11. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `try (Process p = ...)` does not compile | Compiling with a JDK prior to 26 or `--release` lower than 26 | Compile with JDK 26+ or use manual management if targeting an older release |
| Application hangs while reading output | Process does not terminate or child program is waiting for more input | Close stdin after sending input; use timeouts and check the child protocol |
| Process hangs even though Java called `waitFor()` | stdout/stderr pipe is full because Java has not read from it | Drain both streams concurrently or redirect to files |
| `close()` does not return | Process has not terminated after streams were closed | Use `waitFor(Duration)` beforehand; if timed out, destroy and wait for termination |
| Output is missing after calling `close()` | Unread data remained | Read stdout/stderr until EOF before closing |
| Unable to retrieve exit code | Called `exitValue()` while process was running or called close before waiting | Call `waitFor()` first, then retrieve the exit code |
| Only stdout has data, stderr is lost | Only read one stream or a redirect changed the other stream | Check `redirectErrorStream`, read both streams concurrently, or redirect separately |
| Child process exited but grandchild process is still running | Only managed the direct process | Check `ProcessHandle.descendants()` and manage the process tree separately |

## 12. Checklist When Managing Process

- [ ] Use `ProcessBuilder` and pass the command/arguments separately.
- [ ] Clearly determine whether stdin needs data; close the writer to signal EOF when done sending.
- [ ] Choose how to handle stdout/stderr: merge, drain concurrently, or redirect to files.
- [ ] Do not let pipe buffers fill up while Java is waiting for the process to terminate.
- [ ] Read all data you want to keep before calling `Process.close()`.
- [ ] Call `waitFor()` or `waitFor(Duration)` before needing the exit code.
- [ ] Have a timeout and `destroy()`/`destroyForcibly()` policy for processes that may hang.
- [ ] Use `try-with-resources` on Java 26+ so the process and streams are closed.
- [ ] Do not assume the process is killed just because Java loses its reference to the `Process` object.
- [ ] Manage descendants separately if the child tool can spawn other processes.

## 13. Practical Exercise

Write a Java utility that runs an external program, sends one line of input, collects output, and returns the exit code. Then extend it to support a timeout.

**Requirements:**

1. Create a `ProcessBuilder` from a list of command and arguments.
2. Use `try-with-resources` to manage `Process` on JDK 26.
3. Send input via `outputWriter(StandardCharsets.UTF_8)` and close the writer to signal EOF.
4. Use `redirectErrorStream(true)` or design two concurrent readers.
5. Read output before closing the process; check the exit code with `waitFor()`.
6. Add `waitFor(Duration)` to limit execution time.
7. Upon expiration, call `destroy()`, wait a grace period, and then use `destroyForcibly()` if necessary.
8. Create a child process that produces large output to test deadlock avoidance.
9. Try compiling the same source with `--release 25` and `--release 26`; explain the difference when `Process` participates in try-with-resources.

**Expected outcomes:**

- Java closes the streams and process automatically when exiting the `try` block.
- The application reads the data before `close()` can discard unread data.
- The exit code is retrieved before closing the process.
- The timeout does not rely on `close()`; the application actively destroys and waits for the process to terminate.
- The learner can explain why stdout/stderr must be drained and why losing a reference does not cause the process to terminate automatically.
- Source code using `Process` as a resource requires JDK 26 or later and does not need a preview flag.

## References

- [Process — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): contract for `Process.close()`, I/O streams, wait, destroy, and resource lifecycle.
- [ProcessBuilder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): creating processes, environment, working directory, and standard I/O redirection.
- [JDK 26 Release Notes — Process Implements AutoCloseable and Closeable](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms `Process.close()` was added in JDK 26.
- [Closeable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Closeable.html): inheritance relationship with `AutoCloseable` and resource closing contract.
- [AutoCloseable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): how `try-with-resources` calls `close()` and handles exceptions.
- [ProcessHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): monitoring processes, children, and descendants.
