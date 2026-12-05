# destroy and Subprocess Lifecycle Management

## 1. Lifecycle of a Process Launched by Java

`ProcessBuilder.start()` creates a new operating system process and returns a `Process` object for the application to monitor, exchange data with, and request termination. Calling `start()` only confirms that the launch operation succeeded; it does not mean the subprocess has finished.

A typical lifecycle consists of the following steps:

1. Prepare executable, arguments, working directory, and environment.
2. Call `start()` to create the process.
3. Send data to stdin if the subprocess needs input.
4. Read or redirect stdout and stderr so the process does not stall from full pipes.
5. Wait for completion using `waitFor()` or monitor asynchronously.
6. Check the exit code and process the result.
7. If the deadline expires or the application cancels the task, request the process to terminate with `destroy()`; if necessary, use `destroyForcibly()`.
8. Close streams and release resources.

`Process` should not be treated like a synchronous function call. The subprocess has its own execution thread, operating system resources, exit status, and may spawn additional child processes.

## 2. Process.destroy() and destroyForcibly()

Java provides two ways to request process termination:

| API | Meaning | Characteristics |
| --- | --- | --- |
| `destroy()` | Requests terminating the process | Whether termination is normal or forcible depends on implementation and OS |
| `destroyForcibly()` | Requests forcibly terminating the process | The process may not have stopped immediately when the method returns |

Example:

```java
Process process = new ProcessBuilder("long-running-tool").start();

// Khi ứng dụng quyết định hủy tác vụ:
process.destroy();
```

`destroy()` is not a guarantee that the process will perform cleanup, flush data, or run shutdown handlers. Java does not standardize a cross-platform graceful shutdown mechanism for every subprocess. Exact behavior depends on the operating system and how the subprocess handles termination signals.

If the process does not exit after the first request, the application can escalate to `destroyForcibly()`:

```java
process.destroy();

if (!process.waitFor(2, TimeUnit.SECONDS)) {
    process.destroyForcibly();
    process.waitFor();
}
```

The final `waitFor()` call waits until the process exits after the forcible termination request. If the waiting thread itself is interrupted, handle `InterruptedException` and maintain the application's cancellation policy properly.

Do not call `destroyForcibly()` immediately for every situation. Give the process a reasonable duration to terminate normally if the application requires preserving data or letting the subprocess clean up.

## 3. Checking Status and Retrieving Exit Code

Basic methods:

| API | Purpose |
| --- | --- |
| `isAlive()` | Checks whether the process is still running or has exited |
| `waitFor()` | Waits until the process exits and returns exit code |
| `waitFor(timeout, unit)` | Waits up to the specified time; returns `true` if the process exited |
| `exitValue()` | Gets the exit code if the process has exited |

Example:

```java
Process process = new ProcessBuilder("tool", "--check").start();

boolean finished = process.waitFor(10, TimeUnit.SECONDS);
if (finished) {
    int exitCode = process.exitValue();
    System.out.println("exitCode=" + exitCode);
} else {
    System.out.println("Process is still running");
}
```

`exitValue()` throws `IllegalThreadStateException` if the process has not yet exited. Therefore use it after `waitFor()` returns true or when `isAlive()` returns false.

The exit code is a result defined by the subprocess's convention. Zero commonly indicates success and non-zero indicates a form of failure, yet exact meanings must follow the executable's documentation. Do not equate a non-zero exit code with a launch failure: launch failures are typically reported via `IOException` from `start()`.

## 4. Managing Timeouts with a Grace Period

An externally run task should have a time limit if the application cannot wait indefinitely. Common workflow:

1. Wait for the process within the business deadline.
2. When the deadline expires, call `destroy()`.
3. Wait an additional grace period for cleanup.
4. If still running, call `destroyForcibly()`.
5. Wait for exited status and record timeout.

Example using a file to receive output, avoiding full stdout/stderr pipes when the program runs long:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static int runWithTimeout(
        List<String> command,
        Path outputFile)
        throws IOException, InterruptedException, TimeoutException {

    Process process = new ProcessBuilder(command)
            .redirectErrorStream(true)
            .redirectOutput(ProcessBuilder.Redirect.to(outputFile.toFile()))
            .start();

    try {
        if (process.waitFor(30, TimeUnit.SECONDS)) {
            return process.exitValue();
        }

        process.destroy();
        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
        }

        throw new TimeoutException("External process exceeded 30 seconds");
    } catch (InterruptedException ex) {
        process.destroyForcibly();
        Thread.currentThread().interrupt();
        throw ex;
    }
}
```

The example illustrates a timeout policy: wait 30 seconds, give 2 more seconds after a normal termination request, and then request forcible termination. Timeout durations should come from configuration or actual task SLAs.

If the application needs to save output, choose a safe destination file, cap size, and control read permissions. `Redirect.to(file)` typically creates or overwrites destination file content according to API semantics; if appending is wanted, use the appropriate append redirect.

In the `InterruptedException` catch block, the thread was interrupted while waiting. The example requests forcible termination, restores the interrupt flag, and throws the exception so the caller continues handling cancellation. Depending on business requirements, the application may choose a graceful policy before forcing; the key is not swallowing the interrupt signal.

## 5. Interruption and Task Cancellation

`waitFor()` can throw `InterruptedException` when the waiting thread is interrupted. Interruption is a cooperative request to stop a Java thread's work; it does not automatically kill the operating system process the thread is monitoring.

When receiving an interrupt:

- Explicitly decide whether the subprocess must be kept or cancelled.
- If cancelling, call `destroy()` or `destroyForcibly()` per policy.
- Do not ignore `InterruptedException` and keep waiting indefinitely.
- If catching the exception without rethrowing, restore state using `Thread.currentThread().interrupt()` when appropriate.
- Close streams once no longer exchanging data.

Example helper terminating the process under a simple policy:

```java
static void stopOnInterrupt(Process process) {
    if (process.isAlive()) {
        process.destroyForcibly();
    }
}
```

This helper only sends a forcible termination request. If you need to guarantee exited status has been observed, the caller must wait and handle interruption of that wait operation itself.

Do not confuse a Java thread interrupt with an operating system signal sent to a process. The two mechanisms have different purposes and scopes.

## 6. Closing stdin and Handling stdout/stderr

A process has three associated streams:

| API on Process | Data direction | Meaning |
| --- | --- | --- |
| `getOutputStream()` | Java → process | stdin of the subprocess |
| `getInputStream()` | process → Java | stdout of the subprocess |
| `getErrorStream()` | process → Java | stderr of the subprocess |

If the subprocess reads stdin until EOF, the application needs to close the stream writing to the process after finishing sending data:

```java
Process process = new ProcessBuilder("tool", "--read-stdin").start();

try (var childStdin = process.getOutputStream()) {
    childStdin.write("input data\n".getBytes(StandardCharsets.UTF_8));
}

int exitCode = process.waitFor();
```

Closing stdin informs the subprocess there is no more input data. If not closed while the program waits for EOF, the process may wait forever and the application will never receive results.

Conversely, do not wait for the process to finish before reading stdout/stderr if the streams are still pipes and the program can write substantial data. Pipes have finite buffers; when buffers fill, the subprocess can block on write while Java is blocked in `waitFor()`. This is a common deadlock.

Solutions:

- Redirect stdout/stderr to files or appropriate devices.
- Use `redirectErrorStream(true)` to merge stderr into stdout if distinction is unnecessary.
- Read stdout and stderr concurrently using separate tasks.
- If using pipes, cap or handle output volume according to application policy.

Do not just call `close()` on streams expecting the process to exit on its own. Closing streams releases I/O channels; process lifecycle must be managed separately with wait/destroy.

## 7. Redirecting Output to Reduce Pipe Blocking Risk

If real-time output processing is unnecessary, redirecting can simplify the lifecycle:

```java
Path logFile = Path.of("logs", "worker.log");

ProcessBuilder builder = new ProcessBuilder(
        "worker-tool", "--batch");
builder.redirectOutput(logFile.toFile());
builder.redirectErrorStream(true);

Process process = builder.start();
boolean finished = process.waitFor(1, TimeUnit.MINUTES);
```

With this approach, Java does not need to read two pipes to free buffers. If stdout and stderr must be kept separate, configure separate redirects for each stream. If discarding output, use `ProcessBuilder.Redirect.DISCARD` on JDKs that support it.

File redirection does not automatically limit log size. For processes that can write large data or run long, rotation, quotas, temporary directories, or a bounded log collection mechanism are needed.

## 8. Asynchronous Monitoring with Process.onExit()

Since Java 9, `Process.onExit()` returns a `CompletableFuture<Process>` that completes when the process exits. This is useful when you do not want to block the current thread merely waiting for the process:

```java
Process process = new ProcessBuilder("worker-tool").start();

process.onExit().thenAccept(completed -> {
    System.out.println("Process ended with exit code "
            + completed.exitValue());
});

// Thread hiện tại có thể tiếp tục xử lý công việc khác.
```

The future completes when the process exits; it does not automatically read stdout/stderr, does not automatically apply a timeout, and does not automatically cancel the process when the caller no longer cares. Those responsibilities still belong to the application.

You can combine timeouts at the CompletableFuture layer, yet future timeouts do not implicitly terminate the process. If using `orTimeout()` or `completeOnTimeout()` to control waiting flow, the timeout callback must proactively call `destroy()`/`destroyForcibly()` if policy requires cancelling the process.

## 9. ProcessHandle and Modern Process Lifecycle

Since Java 9, `ProcessHandle` provides an API for monitoring operating system processes:

- `pid()` gets the process identifier.
- `isAlive()` checks whether the process still exists.
- `info()` provides available information such as command, arguments, start instant, or user.
- `onExit()` returns a CompletableFuture when the process exits.
- `destroy()` and `destroyForcibly()` send termination requests.
- `children()` and `descendants()` traverse child and descendant processes.

Getting a handle from Process:

```java
Process process = new ProcessBuilder("worker-tool").start();
ProcessHandle handle = process.toHandle();

System.out.println("pid=" + handle.pid());
System.out.println("alive=" + handle.isAlive());
System.out.println("normalTermination="
        + handle.supportsNormalTermination());
```

`supportsNormalTermination()` indicates whether the implementation supports normal termination requests for the handle. This result helps understand environment capabilities; it does not guarantee the process will definitely clean up or exit within a deadline.

Do not store a PID assuming that PID always represents the same process. After a process exits, the operating system can reuse the PID. If you need to interact with a tracked process, hold the `ProcessHandle` and check `isAlive()`.

## 10. Terminating a Process Tree

`Process.destroy()` affects the process represented by the Process object. If the subprocess has spawned additional processes, terminating the parent process does not guarantee all descendants terminate.

Java 9+ provides `ProcessHandle.descendants()` to obtain child and descendant processes at query time. You can request stopping them:

```java
import java.util.List;
import java.util.stream.Collectors;

Process process = new ProcessBuilder("parent-tool").start();
ProcessHandle root = process.toHandle();

List<ProcessHandle> descendants =
        root.descendants().collect(Collectors.toList());

for (ProcessHandle child : descendants) {
    if (child.isAlive()) {
        child.destroy();
    }
}
root.destroy();
```

This is a best-effort operation, not an atomic transaction:

- The descendants list is a snapshot and may not reflect processes just created or just exited.
- Element order in the stream is not a guaranteed parent/child ordering.
- Processes may spawn additional children after the snapshot is taken.
- Current process privileges may be insufficient to terminate some processes.
- A process may exit between checking `isAlive()` and calling `destroy()`.

If strict process tree cleanup is needed in production, consider operating system mechanisms such as process groups/sessions on Unix, Job Objects on Windows, service managers, or container runtimes. Portable Java APIs assist observation and sending requests, yet do not replace all OS process tree management features.

## 11. Graceful Shutdown and Application Protocols

If the subprocess is controlled by your own development team, designing an explicit stop protocol is usually better than relying entirely on operating system signals:

1. Java sends a shutdown request via stdin, socket, or control channel.
2. Process stops accepting new work.
3. Process completes or saves the state of running work.
4. Process closes resources and exits with an agreed exit code.
5. If the grace period expires, Java then calls `destroy()` and `destroyForcibly()` per policy.

Simple stdin protocol example:

```java
Process process = new ProcessBuilder("managed-worker").start();

try (var writer = new BufferedWriter(
        new OutputStreamWriter(
                process.getOutputStream(),
                StandardCharsets.UTF_8))) {
    writer.write("SHUTDOWN");
    writer.newLine();
    writer.flush();
}

if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

This only illustrates the protocol; the worker must be designed to read the shutdown command and respond. For third-party programs, do not assume they understand an arbitrary shutdown string.

## 12. Resource Management After Process Exit

After the process exits:

- Retrieve the exit code if needed.
- Drain any remaining data in stdout/stderr pipes if the application uses pipes.
- Close the Process's streams.
- Delete temporary files according to policy.
- Record runtime, stop reason, and outcome status.

Example closing streams when no longer needed:

```java
try {
    process.getOutputStream().close();
} catch (IOException ignored) {
    // Ghi log nếu lỗi đóng stream có ý nghĩa với ứng dụng.
}

try {
    process.getInputStream().close();
} catch (IOException ignored) {
    // Xử lý theo chính sách log.
}

try {
    process.getErrorStream().close();
} catch (IOException ignored) {
    // Xử lý theo chính sách log.
}
```

In production code, consolidate stream closing into a helper and log in a controlled manner. Do not silently ignore every IOException if output data is part of business results.

## 13. Distinguishing Exit Statuses

Applications should record termination reasons distinctly:

| Status | Meaning |
| --- | --- |
| Start failed | Could not create process; typically receives IOException |
| Exited normally | Process exited before timeout; check exit code |
| Exited with error | Process exited yet exit code indicates failure |
| Timed out | Wait deadline expired; application requested stop |
| Cancelled | Caller or system cancelled the task |
| Destroy requested | Destroy request sent; does not mean process is already dead |
| Force destroy requested | Forcible termination request sent; status confirmation needed |
| Cleanup incomplete | Process or descendants did not exit / streams not released as expected |

Do not lump timeouts, cancellation, and non-zero exit codes into a single generic error. These statuses require different retry, alerting, and reporting behavior.

## 14. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Calling `destroy()` and assuming process has stopped | Process may still be alive | Check `isAlive()` and wait with timeout |
| Calling `destroyForcibly()` and reading exit code immediately | Process may not have exited yet | Wait with `waitFor()` or monitor `onExit()` |
| Waiting indefinitely with no timeout | Worker may hang forever | Use timed `waitFor` and cancellation policy |
| Waiting for process without reading pipes | stdout/stderr fill buffers causing deadlock | Redirect or read both streams concurrently |
| Not closing stdin when finished sending | Child may wait for EOF | Close `getOutputStream()` after sending data |
| Thinking interrupting thread kills child process automatically | OS process may keep running | Handle `InterruptedException` and request stopping process |
| Thinking destroying parent stops all descendants | Child processes may keep running | Use ProcessHandle descendants or OS mechanisms |
| Relying on descendants stream ordering | May stop in wrong order or miss processes | Do not assume order; use process groups/jobs when guarantees needed |
| Treating CompletableFuture timeout as process timeout | Future expires while process keeps running | Timeout callback must actively cancel process |
| Treating non-zero exit code as start failure | Misclassifies root cause | Separate IOException at start from exit code after running |
| Swallowing InterruptedException | Caller loses cancellation signal | Rethrow or restore interrupt flag |
| Not closing streams/temp files | File descriptor and resource leaks | Close streams and clean up after completion |

## 15. Self-Check Exercises

### Exercise 1: destroy and destroyForcibly

How do these two methods differ?

**Answer:** `destroy()` requests termination with implementation/OS-dependent behavior; `destroyForcibly()` requests forcible termination. Neither should be assumed to mean the process is definitely dead the moment the call returns.

### Exercise 2: waitFor(timeout)

What does `waitFor(10, TimeUnit.SECONDS)` returning false mean?

**Answer:** The process did not finish within the wait limit. The application must decide whether to wait longer, request destroy, or cancel per policy.

### Exercise 3: exitValue

Why can calling `exitValue()` right after `start()` throw an exception?

**Answer:** The process may still be running. Wait for completion or check `isAlive()` before retrieving the exit code.

### Exercise 4: Pipe Deadlock

Why can calling `waitFor()` before reading stdout/stderr cause the program to hang?

**Answer:** Pipes have finite buffers. When buffers fill, the child blocks on write; meanwhile Java is waiting for the child to exit. Redirect or read streams concurrently.

### Exercise 5: Interrupt

Does interrupting a thread calling `waitFor()` automatically terminate the subprocess?

**Answer:** No. It causes the wait operation to throw `InterruptedException`; the application must decide whether to call destroy.

### Exercise 6: ProcessHandle

Does `ProcessHandle.descendants()` guarantee including processes created after the call?

**Answer:** No. The stream reflects a snapshot at query time and is not a continuously updated live list.

### Exercise 7: CompletableFuture Timeout

Does setting a timeout on `process.onExit()` automatically stop the process?

**Answer:** No. The future timeout only affects waiting on the future; the callback must actively send a destroy request if cancelling the process is desired.

### Exercise 8: Graceful Shutdown

Why have a dedicated shutdown protocol if you control the subprocess?

**Answer:** The child can stop accepting new work, finish in-flight work, save state, and close resources before Java has to use destroy or destroyForcibly.

## 16. Reference Documentation

- [Java SE 25 API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): destroy, destroyForcibly, waitFor, onExit, streams, and exit value.
- [Java SE 25 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): start, redirects, and process configuration.
- [Java SE 25 API — ProcessHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessHandle.html): PID, lifecycle, descendants, destroy, and onExit.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): asynchronous completion tracking and future timeouts.
- [Java SE 25 API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units for timed waits.

**Key Takeaway:** destroy() and destroyForcibly() are termination requests, not confirmation that the process has stopped. Use timed waitFor, grace periods, and status confirmation; handle interrupts intentionally; manage stdin/stdout/stderr to prevent deadlocks. For process trees, ProcessHandle supports best-effort operations yet does not replace process groups or Job Objects when OS-level guarantees are needed.
