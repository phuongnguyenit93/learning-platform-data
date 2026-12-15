# Process.close Closes Streams and Waits for Process Termination

## Objectives

After this lesson, you will be able to:

- Explain the new role of `Process.close()` in JDK 26.
- Distinguish between closing process streams, waiting for the process to terminate, and requesting the operating system to terminate the process.
- Use `Process` with try-with-resources to release streams and native resources.
- Read stdout/stderr before closing to avoid losing needed data.
- Avoid deadlocks caused by full pipes or a child process waiting on stdin.
- Choose between `close()`, `waitFor()`, `destroy()`, and `destroyForcibly()`.
- Handle timeouts, interruption, and I/O errors in the process lifecycle.

## 1. Process.close() in JDK 26

Java creates operating system processes using `ProcessBuilder.start()`. The method returns a `Process` object for the application to communicate with the child process, read results, send data, wait for termination, or request cancellation.

Starting in JDK 26, `Process` has the method:

~~~java
public void close() throws IOException
~~~

`Process.close()` closes the reader and writer streams associated with the process, then waits for the process to terminate. The method is idempotent: calling it again on an already-closed `Process` performs no further action.

This is a Java SE API added in JDK 26, not a preview or incubator feature. No `--enable-preview` flag is needed to use it.

An important point is that `close()` does not return an exit code and is not equivalent to `destroy()`. Closing the pipes may cause the child program to receive EOF or a write error and terminate on its own, but `close()` does not send a normal termination request like `destroy()`. If the process continues running after the streams close, `close()` continues waiting. If the calling thread is interrupted while waiting, the method forcibly destroys the process and then continues waiting until the process terminates.

## 2. Which Streams Does Process Manage?

The streams of `Process` are named from the perspective of the parent Java process:

| API | Data direction | Meaning |
|---|---|---|
| `getOutputStream()` / `outputWriter()` | Parent Java → child process stdin | Send data or commands to the child program |
| `getInputStream()` / `inputReader()` | Child process stdout → parent Java | Read normal output |
| `getErrorStream()` / `errorReader()` | Child process stderr → parent Java | Read error messages and diagnostics |

The name `getOutputStream()` is easy to confuse: this is the stream parent Java writes to, while the data goes into the child process's standard input.

Convenience reader/writer methods such as `inputReader()`, `errorReader()`, and `outputWriter()` have been available since JDK 17. You can select a charset explicitly using the overloads that accept `Charset`.

You should not mix `getInputStream()` with `inputReader()` on the same process. The reader may read ahead and buffer bytes; if you read the raw stream at the same time, data will be split nondeterministically between the two consumers. Choose a single reading approach for each stream.

## 3. In What Order Does close() Execute?

The JDK 26 API contract specifies the sequence:

1. Close the process's reader and writer streams.
2. Wait for the process to terminate.
3. If closing a stream produces an `IOException`, still wait for the process to terminate before throwing the error.
4. If multiple streams throw `IOException`, subsequent errors are added to the first error as suppressed exceptions.

If the waiting thread is interrupted, `close()` forcibly destroys the process and still continues waiting until the process terminates. Before returning or throwing `IOException`, the method restores the thread's interrupt status.

This enables try-with-resources to release streams and wait for the process along both the normal execution path and the exception exit path.

However, `close()` has no timeout parameter. If the process does not terminate after the streams are closed, the call can wait for a long time or indefinitely. For processes requiring a time limit, design a dedicated timeout and termination policy using `waitFor(Duration)` together with `destroyForcibly()`.

## 4. Using try-with-resources to Automatically Close Process

Example of running a short program, reading all output, and checking the exit code:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class ProcessCapture {
    static List<String> captureVersion() throws IOException, InterruptedException {
        ProcessBuilder builder = new ProcessBuilder("java", "-version")
            .redirectErrorStream(true);

        try (Process process = builder.start()) {
            List<String> lines;

            try (BufferedReader output =
                     process.inputReader(StandardCharsets.UTF_8)) {
                lines = output.readAllLines();
            }

            int exitCode = process.waitFor();

            if (exitCode != 0) {
                throw new IOException("java -version exited with " + exitCode);
            }

            return lines;
        }
    }
}
~~~

In the example:

- `redirectErrorStream(true)` merges stderr into stdout so only one pipe needs to be read.
- `readAllLines()` reads until EOF. The example assumes the program exits after printing the version.
- `waitFor()` retrieves the exit status before closing the process.
- When exiting the try block, `Process.close()` closes the remaining streams and waits for the process to terminate. Because the process has already exited, the wait step usually returns immediately.

The example uses UTF-8 because it assumes the child program outputs UTF-8 data. For programs using a different encoding, choose the appropriate charset or use a raw byte stream.

`readAllLines()` holds the entire output in memory. For large outputs, read line by line or chunk by chunk and process incrementally instead of loading everything into a collection.

## 5. Read Output Before Calling close()

If stdout or stderr data is still needed, it must be read before calling `close()`. Content of streams not yet read to EOF will be discarded or ignored when `close()` closes the streams.

Example of what not to do:

~~~java
try (Process process = new ProcessBuilder(command).start()) {
    // Do not read stdout or stderr.
}
// close() closes the streams; unread data may be lost.
~~~

If the application needs the output to determine the result, read it before closing. If output is not needed, redirect the streams directly on `ProcessBuilder` to avoid creating pipes that the application does not consume:

~~~java
ProcessBuilder builder = new ProcessBuilder(command)
    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
    .redirectError(ProcessBuilder.Redirect.DISCARD);

try (Process process = builder.start()) {
    int exitCode = process.waitFor();
    // Check exitCode before leaving the block.
}
~~~

You can use `Redirect.to(file)` to save output to a file or `Redirect.INHERIT` to let the child process use the corresponding streams of the parent process. Choose the redirection approach according to operational and security requirements.

## 6. Avoiding Deadlocks When stdout and stderr Are Both Used

Pipes between two processes have bounded buffers. If the child program writes a lot of data to stdout or stderr and parent Java does not read fast enough, the buffer can fill up. When that happens, the child program blocks on write.

A common deadlock:

~~~text
Parent Java                          Child process
-----------                          -------------
Calls waitFor()                      Writes stdout
Does not read stdout                 stdout pipe fills up
                                     Waits for parent Java to read
Parent Java waits for process exit   Process waits for parent Java to read
~~~

If the process writes to both stdout and stderr, reading only one of them can still allow the other pipe to fill up. When you need to keep both streams separate, read both concurrently, such as with two tasks on an executor or virtual threads. If separating streams is not required, `redirectErrorStream(true)` merges them into one pipe.

For large outputs, avoid using `readAllBytes()` or `readAllLines()` without limits. You can write directly to a file, process via streaming, or cap the amount of data held in memory.

`Process.close()` closes the streams when called, but it does not replace reading output while the process is running. If the child process is already blocked on a full pipe before parent Java calls `close()`, simply waiting with `waitFor()` will not resolve the deadlock either.

## 7. Sending EOF to stdin So the Child Program Can Terminate

Some programs read stdin until EOF before processing or exiting. If parent Java opens `getOutputStream()` or `outputWriter()` and does not close it after sending data, the child program may keep waiting for input.

~~~java
try (Process process = new ProcessBuilder(command).start()) {
    try (var writer = process.outputWriter(StandardCharsets.UTF_8)) {
        writer.write("request-data");
        writer.newLine();
        // Closing writer sends EOF to the child process's stdin.
    }

    // Only wait after sending EOF if the child program needs EOF to terminate.
    int exitCode = process.waitFor();
}
~~~

Closing the writer ends the input stream from the parent Java side. It does not close the child process's stdout/stderr. When exiting the outer block, `Process.close()` closes the remaining streams and waits for the process.

If the child program is a service that continuously reads stdin and is not designed to terminate upon receiving EOF, closing stdin does not guarantee it will exit. In that case, use the child application's shutdown protocol or request termination via the appropriate API.

## 8. Distinguishing close(), waitFor(), and destroy()

These operations serve different purposes:

| Method | Closes streams? | Waits for process? | Requests process termination? | Result |
|---|---:|---:|---:|---|
| `close()` | Yes, all readers/writers | Yes | Not on the normal path; forcibly destroys if interrupted while waiting | `void`, may throw `IOException` |
| `waitFor()` | No | Yes | No | Exit code |
| `waitFor(Duration)` | No | Bounded | No | `true` if terminated, `false` if timed out |
| `destroy()` | Not directly | No | Yes, termination type is platform-dependent | `void` |
| `destroyForcibly()` | Not directly | No | Yes, requests forcible termination | Returns `Process` |

If you need the exit code, call `waitFor()` before `close()`. If you only need to release streams and wait for the process to finish, `close()` is appropriate. If you need a timeout, use `waitFor(Duration)`; if time expires, decide whether to request termination.

`destroy()` does not guarantee graceful termination. Use `supportsNormalTermination()` to check whether the implementation supports normal termination. `destroyForcibly()` requests forcible termination; the process may still remain alive briefly after the call, so wait further if you need to confirm it has terminated.

## 9. Waiting with a Timeout Before Closing

`Process.close()` does not accept a timeout. If the application needs to bound the wait time, use `waitFor(Duration)` first. The example below redirects output because the application does not need to capture it:

~~~java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeoutException;

static int runWithTimeout(List<String> command, Duration timeout)
        throws IOException, InterruptedException, TimeoutException {

    ProcessBuilder builder = new ProcessBuilder(command)
        .redirectOutput(ProcessBuilder.Redirect.DISCARD)
        .redirectError(ProcessBuilder.Redirect.DISCARD);

    try (Process process = builder.start()) {
        if (!process.waitFor(timeout)) {
            process.destroyForcibly();
            process.waitFor();
            throw new TimeoutException("Process exceeded " + timeout);
        }

        return process.exitValue();
    }
}
~~~

If the timeout expires, the example requests forcible cancellation, then waits for the process to actually terminate before leaving the try block. `close()` is called automatically at the end and releases the streams.

In production code, you also need to handle the case where the thread is interrupted while waiting. If `waitFor(Duration)` throws `InterruptedException`, the interrupt status is cleared according to exception rules. Decide clearly whether to terminate the process in catch, restore the interrupt status after cleanup, and avoid letting `close()` accidentally wait on a process running indefinitely.

A common policy is: when interrupted, request `destroyForcibly()`, wait for the process to terminate, restore the interrupt status, and propagate the exception to the caller. `Process.close()` itself also has rules for handling interruption when the thread is waiting inside close: forcibly destroy the process, continue waiting, and re-assert the interrupt status.

## 10. When Can close() Wait Indefinitely?

Because `close()` closes the streams and then waits for the process, it can wait a long time if the child program does not exit when it loses its streams. For example:

- The process runs as a daemon/service and does not use EOF to terminate.
- The process received EOF but continues doing background work.
- The process is waiting on an external dependency or lock.
- The process spawned child processes and the parent process itself is waiting on them.
- The child program ignores stdout/stderr write errors and keeps running.

Closing a `Process` object does not automatically terminate the entire process tree. `close()` waits for the process represented by that object. If the application creates child processes or descendants, manage them separately with `ProcessHandle.children()`, `descendants()`, and an appropriate termination policy.

Do not rely on the garbage collector reclaiming the `Process` object to terminate the process. Even if no references remain to the `Process` object, the operating system process can continue running asynchronously. Close streams and manage the process lifecycle explicitly.

## 11. Handling IOException During Close

`close()` declares `throws IOException`. If a stream fails while closing, the method still waits for the process to terminate before throwing the error. If multiple streams fail, the first exception is thrown and the remaining exceptions are added as suppressed exceptions.

With try-with-resources, Java automatically attaches exceptions thrown while closing resources to the primary exception following suppressed-exception rules. You can inspect them using `getSuppressed()` when diagnosing issues.

Do not ignore `IOException` if the application needs to guarantee that output data was processed or resources were closed. If only performing unrecoverable cleanup, log appropriately without logging sensitive data from stdin/stdout/stderr.

## 12. Checklist for Safe Process Management

- [ ] Use `ProcessBuilder.start()` to create processes.
- [ ] Close Process using try-with-resources or an explicit `close()` call.
- [ ] Read needed stdout/stderr before calling `close()`.
- [ ] Close stdin after sending all data so the child receives EOF.
- [ ] Read stdout and stderr concurrently if keeping two separate pipes.
- [ ] Use file redirection, inherit, or discard if output capture is not needed.
- [ ] Do not call `waitFor()` before addressing the possibility of full pipes.
- [ ] Call `waitFor()` before `close()` if the exit code is needed.
- [ ] Use `waitFor(Duration)` and a termination policy when a timeout is needed.
- [ ] Distinguish `close()` from `destroy()` and `destroyForcibly()`.
- [ ] Handle interruption and restore the interrupt status.
- [ ] Manage descendants if the process spawns a process tree.
- [ ] Handle `IOException` and suppressed exceptions during cleanup.

## 13. API Status and JDK Compatibility

`Process.close()` has been available since **Java 26**. It belongs to `java.base` in Java SE, is not a preview API, and requires no incubator flags.

Applications compiled with JDK 26 that run on a JDK older than 26 cannot assume this method exists. If the project must support multiple JDKs, set an appropriate baseline or use an adapter based on runtime version. For runtimes prior to Java 26, the compatible approach is to manually close the process streams and call `waitFor()` in the proper order; timeouts, interruption, and cleanup must be handled manually.

`waitFor(Duration)` has been available since JDK 24. Process's convenience reader/writer APIs have been available since JDK 17. Distinguish the version of each method clearly so you do not mistakenly attribute the entire Process API to Java 26.

## Conclusion

Starting in JDK 26, `Process.close()` provides a way to manage the process lifecycle with try-with-resources: closing reader/writer streams and then waiting for the process to terminate. It does not return an exit code and is not a normal termination request; if the exit status is needed, call `waitFor()` first, and if a timeout is needed, use `waitFor(Duration)` with a separate cancellation policy. Read needed data before closing, handle stdout/stderr to avoid pipe deadlocks, and remember that close can wait indefinitely if the process does not terminate on its own. When a thread is interrupted while close is waiting, the JDK forcibly destroys the process, continues waiting, and restores the interrupt status.

## References

- [Java SE 26 API – Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html)
- [Java SE 26 API – ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE 26 API – ProcessHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html)
- [Java SE 26 Core Libraries Guide – Process API](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf)
- [Java SE 26 API – AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html)
