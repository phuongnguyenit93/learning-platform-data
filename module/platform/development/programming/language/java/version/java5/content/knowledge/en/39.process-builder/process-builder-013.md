# Stream Ownership and Closing Subprocess I/O Streams

## 1. ProcessBuilder Creates an I/O Boundary Between Two Processes

When Java launches a program using `ProcessBuilder`, the parent application's JVM and the subprocess are two separate processes. They exchange data through the streams provided by the `Process` object.

Three methods to remember:

- `getOutputStream()`: stream for the parent process to send bytes into the subprocess's standard input (stdin).
- `getInputStream()`: stream for the parent process to read the subprocess's standard output (stdout).
- `getErrorStream()`: stream for the parent process to read the subprocess's standard error (stderr).

Method names are viewed from the parent Java side. Therefore, `Process.getOutputStream()` is output for the parent yet input for the child; `getInputStream()` is input for the parent yet output for the child.

Understanding data direction correctly is the foundation for closing streams at the right time and avoiding deadlocks.

The code snippets focus on the I/O operations being explained. When assembling a complete class, add imports for the types used, typically `java.io.*`, `java.nio.charset.Charset`, and concurrency types if using an executor. Names like `command`, `requestBytes`, and destination represent application-provided data.

## 2. Who Owns the Streams?

When a process is launched with default pipes, the parent application receives streams representing the subprocess's three I/O channels. The parent application is responsible for reading or writing those streams and closing them when finished.

| Stream from Process | Subprocess side | What parent performs |
| --- | --- | --- |
| `getOutputStream()` | stdin | Writes requests/input to child |
| `getInputStream()` | stdout | Reads normal output of child |
| `getErrorStream()` | stderr | Reads error/diagnostic messages of child |

Closing a stream only ends the corresponding I/O channel. It does not replace waiting for or terminating the process. Closing stdin does not mean the child has exited; closing stdout in the parent does not mean the child has stopped running.

If redirect configuration causes a channel to stop using a pipe, the corresponding stream may become a null stream under the Process contract. In that case there is no data to read/write through that stream.

## 3. Typical I/O Lifecycle

A normal processing flow consists of the steps:

1. Create ProcessBuilder and configure command, working directory, environment, or redirects.
2. Call `start()` to create the subprocess.
3. Start reading stdout and stderr as soon as possible.
4. Send data to stdin if the protocol requires input.
5. Flush when needed to push data before closing stdin.
6. Close stdin when the parent finishes sending and wants the child to receive EOF.
7. Wait for the child to exit with `waitFor()`.
8. Wait for drain tasks to finish and check I/O errors.
9. Close remaining streams/sinks owned by the parent.

The key point is draining output while the child is running. You should not wait for the child to exit before starting to read output if the child can write substantial data.

## 4. Closing stdin to Signal EOF to the Subprocess

When the parent finishes writing data that the protocol requires the child to read until EOF, close `Process.getOutputStream()`. Closing the pipe tells the child the parent will send no more bytes.

~~~java
Process process = new ProcessBuilder(command).start();

OutputStream childStdin = process.getOutputStream();
try {
    childStdin.write(requestBytes);
    childStdin.flush();
} finally {
    childStdin.close();
}

int exitCode = process.waitFor();
~~~

The example is an illustrative snippet; declare data types and handle IOException/InterruptedException in the enclosing method.

The example focuses solely on the stdin lifecycle. A real program must start draining stdout/stderr before waiting for the process or performing operations that can block.

If stdin is not closed in a protocol that reads to EOF, the child may keep waiting for data and never exit. The parent calling `waitFor()` while the child waits for EOF causes both to wait on each other.

Only close stdin once all input has been sent. For multi-turn interactive protocols, keep the stream open, send each message and flush per framing/protocol; do not close after every message.

## 5. Flush and Close Have Different Meanings

`flush()` asks to push data buffered on the parent side down the stream. It does not signal that the parent has finished sending input.

`close()` ends the stream and for the child's stdin will signal EOF after written data has been delivered.

| Operation | Meaning |
| --- | --- |
| `write(...)` | Writes more bytes to the child's stdin |
| `flush()` | Pushes buffered data so the child can receive it |
| `close()` | Ends the stdin channel; child can observe EOF |

With an interactive child, the parent may need to flush after each request so the child responds before the parent sends the next one. Flushing only works if the child also reads and processes data per protocol, and flushes its own stdout when sending responses.

Do not use close in place of flush when more requests still need to be sent.

## 6. Reading stdout and stderr to EOF

The parent's two reading streams must be consumed while the child runs. If the child writes more data than the OS pipe capacity, the pipe fills up and the child's write operation blocks until the parent reads some data.

~~~java
static void drain(InputStream input, OutputStream destination)
        throws IOException {
    byte[] buffer = new byte[8192];
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            destination.write(buffer, 0, count);
        }
        destination.flush();
    } finally {
        input.close();
    }
}
~~~

This function reads to EOF and closes the source stream. Destination is owned by the caller; the function does not close destination so the caller can manage file or sink lifecycles.

If destination is an in-memory buffer, cap its size. If destination is a file, manage disk-full errors, write permissions, and retention periods.

## 7. Why Must stdout and stderr Be Read Concurrently?

stdout and stderr are two independent pipes. If the parent only reads stdout, the child can fill up the stderr pipe and block. The child cannot proceed to close stdout, while the parent is still waiting for more stdout. This is a form of deadlock.

The same situation occurs if the parent only reads stderr without reading stdout.

Solutions:

- Drain both streams concurrently using two threads or two I/O tasks.
- Or configure merging stderr into stdout if distinguishing the two channels is unnecessary.
- Or redirect one/both streams to files or another appropriate sink.

Do not rely on "the program usually prints very little logs". A new version, unusual data, or a runtime error can produce much larger output than expected.

## 8. Launching Two Separate Drain Tasks

The following example uses two threads to read two independent pipes. It uses basic Java syntax suitable for the ProcessBuilder model from Java 5:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

final class StreamDrain implements Runnable {
    private final InputStream input;
    private final OutputStream destination;
    private IOException failure;

    StreamDrain(InputStream input, OutputStream destination) {
        this.input = input;
        this.destination = destination;
    }

    public void run() {
        try {
            drain(input, destination);
        } catch (IOException e) {
            failure = e;
        }
    }

    IOException failure() {
        return failure;
    }
}

Process process = new ProcessBuilder(command).start();

StreamDrain stdoutDrain = new StreamDrain(
        process.getInputStream(), stdoutDestination);
StreamDrain stderrDrain = new StreamDrain(
        process.getErrorStream(), stderrDestination);
Thread stdoutThread = new Thread(stdoutDrain);
Thread stderrThread = new Thread(stderrDrain);

stdoutThread.start();
stderrThread.start();

// Nếu child không cần input, đóng stdin để child nhận EOF.
process.getOutputStream().close();

int exitCode = process.waitFor();

stdoutThread.join();
stderrThread.join();
if (stdoutDrain.failure() != null) {
    throw stdoutDrain.failure();
}
if (stderrDrain.failure() != null) {
    throw stderrDrain.failure();
}
~~~

The example illustrates a simple structure; `stdoutDestination` and `stderrDestination` are opened by the caller and the caller must close them after both threads exit. After `join()`, the coordinating thread can read the failure field because join establishes a happens-before relationship with the actions of the finished thread. Real applications must also handle thread launch errors, stdin closing errors, and interruption during cleanup.

Both drain threads must be started before calling waitFor. Waiting for the process first can cause the child to block on a full pipe and never reach exited status.

## 9. Do Not Neglect One Pipe While Reading the Other

A seemingly reasonable yet dangerous approach:

~~~java
readAll(process.getInputStream());
readAll(process.getErrorStream());
int exitCode = process.waitFor();
~~~

If the child writes a lot of stderr before closing stdout, the parent waits for stdout's EOF while the child is blocked writing stderr. The parent never moves on to reading stderr.

Sequential reading is only safe when there is a strong guarantee one stream cannot fill before the other finishes. For general programs, do not make that assumption.

If stdout and stderr must be kept separate, drain concurrently. If cross-stream line ordering matters, note that two independent pipes do not provide a reliable global order.

## 10. Merging stderr into stdout When Distinction Is Unnecessary

`ProcessBuilder.redirectErrorStream(true)` requests that the child's stderr be merged into stdout. Then the parent only needs to read `getInputStream()` to receive both streams; `getErrorStream()` becomes a null input stream under the API contract.

~~~java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectErrorStream(true);

Process process = builder.start();

drain(process.getInputStream(), combinedDestination);
int exitCode = process.waitFor();
~~~

The `redirectErrorStream(boolean)` API has existed since Java 5. Use it when one unified log channel suffices, such as writing a CLI tool's output to a single file.

Do not merge if the application needs to classify stdout as machine-readable data and stderr as diagnostics. When merged, the boundary between the two output types is no longer preserved separately; observed ordering also depends on how the child writes and buffers.

## 11. Redirecting Streams to Files or Inheriting the Console

Since Java 7, `ProcessBuilder` supports configuring input/output/error redirects via `ProcessBuilder.Redirect`. Example redirecting output and error to files:

~~~java
ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectOutput(new File("child.out"));
builder.redirectError(new File("child.err"));

Process process = builder.start();
int exitCode = process.waitFor();
~~~

You can use `Redirect.INHERIT` for the child to inherit the corresponding channel of the parent process. When redirected, the parent does not need to manually drain pipes for the redirected channel; the corresponding stream accessor no longer provides pipe data like the default configuration.

Redirecting to files avoids keeping all output in the heap. In exchange, you must manage file size, access permissions, paths, retention, and sensitive information the child may write out.

## 12. Redirect DISCARD and Version Limits

Since Java 9, `ProcessBuilder.Redirect.DISCARD` allows discarding output directly instead of writing to a pipe or file:

~~~java
ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
builder.redirectError(ProcessBuilder.Redirect.DISCARD);

Process process = builder.start();
int exitCode = process.waitFor();
~~~

Use only when output is genuinely unnecessary for diagnostics, auditing, or business processing. Discarding stderr can lose information needed to investigate failures.

Related version milestones:

| API | Version |
| --- | --- |
| `ProcessBuilder`, `redirectErrorStream` | Java 5 |
| `ProcessBuilder.Redirect`, file redirects, and `INHERIT` | Java 7 |
| `Redirect.DISCARD` | Java 9 |

If running on Java 5 is required, do not use `Redirect` or `DISCARD`; use pipes and drain manually, or design output transfer suitable for the runtime baseline.

## 13. Stream Accessors When Redirected

If a channel is redirected to a file, inherited, or discarded, the parent no longer reads that channel via a default pipe. Under the Process contract, the corresponding accessor returns a null stream: input streams are always at EOF or output streams discard written bytes.

This allows code to close streams without null-reference checks in standard redirect cases. However, do not rely on reading the accessor to recover data redirected to a file.

Configure redirects before calling `start()`. Modifying ProcessBuilder after the process is already running does not change the current process's I/O configuration.

## 14. Streams Are Byte Streams; Charset Belongs to the Application Contract

Process streams are byte streams. They do not automatically know whether data is UTF-8, UTF-16, or another charset.

If the child emits text, both sides must agree on encoding. Example reading UTF-8 with InputStreamReader:

~~~java
InputStreamReader reader = new InputStreamReader(
        process.getInputStream(), Charset.forName("UTF-8"));

BufferedReader text = new BufferedReader(reader);
String line;

while ((line = text.readLine()) != null) {
    handleLine(line);
}
~~~

`Charset.forName` has existed since Java 5. `StandardCharsets.UTF_8` has existed since Java 7; that constant can be used in code with an appropriate baseline.

Do not rely on the machine's default charset if child and parent communicate via a text protocol. If output is binary, do not pass it through a Reader; keep the byte stream to avoid data corruption.

## 15. readLine Can Wait for Newline or EOF

`BufferedReader.readLine()` returns a line when encountering a line terminator or EOF. If the child writes a partial response without sending a newline and keeps stdout open, the parent can keep waiting.

For interactive protocols, define explicit framing:

- Each message ends with a newline.
- Or has a length prefix.
- Or a delimiter escaped according to rules.
- Or the exact number of bytes to read is known.

Do not use readLine for binary streams or protocols without newline framing. Nor should you close stdin to force stdout flushing; the two stream directions are independent and EOF only has meaning according to the child's protocol.

## 16. Capping Output and Avoiding Keeping Everything in Heap

You should not by default read all output into `ByteArrayOutputStream` or a String if the child can produce large data. A buggy process or unusual input can generate unbounded output, causing heap growth and OutOfMemoryError.

Options:

- Write streams to files with quotas/retention.
- Process chunk by chunk and discard parts not needed for storage.
- Keep a bounded prefix or tail for diagnostics.
- Count bytes and stop/terminate the process if policy limits are exceeded.
- Use a bounded queue when passing chunks to another worker.

If only capping the stored portion, continue reading and discarding excess bytes until EOF to free the pipe. Stopping reading as soon as quota is reached can cause the child to block on its next write.

## 17. Draining While Storing Only a Bounded Amount of Data

The following example saves at most `limit` bytes to destination while still reading the entire stream. The caller owns destination and must close it:

~~~java
static long drainLimited(InputStream input,
                         OutputStream destination,
                         long limit) throws IOException {
    byte[] buffer = new byte[8192];
    long stored = 0;
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            int keep = (int) Math.min((long) count, limit - stored);
            if (keep > 0) {
                destination.write(buffer, 0, keep);
                stored += keep;
            }
            // Các byte vượt limit vẫn được đọc để pipe không bị đầy.
        }
        destination.flush();
        return stored;
    } finally {
        input.close();
    }
}
~~~

In real applications, validate `limit` is non-negative before reading and define the policy when exceeded: only truncate stored data, write a marker, or terminate the process. This example illustrates truncating stored data while still draining; it does not automatically cap execution time or total CPU of the child.

If destination is slow, the drain thread also slows down. Design backpressure, bounded queues, or appropriate file sinks rather than pushing output into an unbounded queue.

## 18. I/O Errors and Exit Codes Are Two Separate Signals

The exit code indicates the exit status reported by the child. An IOException in a drain thread indicates the parent encountered an error reading or writing the sink. These two signals must be checked independently.

Examples:

- Child exits with code 0 yet parent fails to write logs due to disk full.
- Child exits with non-zero code yet stdout/stderr are still read successfully.
- Parent encounters a pipe read error because the process was terminated.
- Sink was closed prematurely while the drain thread was still writing.

Do not ignore exceptions in drain threads. Store exceptions in a Future, AtomicReference, or thread-safe result object, and inspect them after tasks finish.

Do not treat exit code 0 as proof that all output was saved successfully.

## 19. Closing Streams on Success, Failure, or Timeout

Cleanup is required for every path:

- Success: finish sending stdin, drain stdout/stderr, waitFor, join pumps, and close sinks.
- stdin write error: close stdin, stop/reclaim process per policy, and still handle remaining output.
- Output read error: record error; consider terminating the process because the pipe may no longer be drained.
- Timeout: request child to stop, wait within limit, then forcibly stop if supported by runtime.
- Thread interrupted: restore interrupt status after cleanup.

`Process.destroy()` has existed since Java 5. `destroyForcibly()` and `waitFor(timeout, TimeUnit)` have existed since Java 8. With older baselines, applications need their own compatible timeout strategy; do not assume an unbounded waitFor call will exit on its own.

Closing streams does not replace terminating the child. Conversely, terminating the child also does not replace closing streams and joining drain threads.

## 20. Coordination and Cleanup Pattern

A coordination structure should separate three tasks: sending input, draining both outputs, and managing the process. The following pseudocode shows ordering, not a complete utility class:

~~~text
start process
start stdout drain
start stderr drain

try:
    write request to child stdin
    flush if protocol needs immediate delivery
    close child stdin when input is complete

    wait for process completion
    wait for both drain tasks
    inspect exit code and I/O failures
finally:
    close child stdin if still open
    if process is still running:
        destroy according to timeout/failure policy
    close remaining process streams
    close parent-owned output sinks
    join or cancel drain tasks
~~~

In real implementations, do not close stdout/stderr before drain tasks finish normally. If cancellation is needed, closing streams can help unblock readers yet must coordinate with terminating the process and handling IOExceptions caused by cancellation.

Use a process manager class to centralize ownership and cleanup, rather than letting multiple code layers close the same stream without knowing who is responsible.

## 21. Do Not Confuse Closing Streams with Closing the Process

The following actions have distinct effects:

| Action | Effect |
| --- | --- |
| Close child stdin | Signals parent finished sending data; child receives EOF |
| Read stdout to EOF | Consumes all normal output of child |
| Read stderr to EOF | Consumes all diagnostic output of child |
| `waitFor()` | Waits for process to exit and gets exit code |
| `destroy()` | Requests process to exit |
| Close parent's sink/files | Releases resources opened by parent |

Do not use `waitFor()` as a way to drain output. Do not use `close()` as a way to wait for the child to finish. A proper workflow coordinates both I/O and lifecycle.

## 22. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Confusing getOutputStream as child's stdout | Writing/reading in wrong direction | Remember this is the child's stdin |
| Not closing stdin after finishing sending | Child reading to EOF may wait indefinitely | Close when protocol expects EOF |
| Calling waitFor before draining output | Child may block due to full pipe | Drain stdout/stderr as soon as process runs |
| Reading stdout completely before reading stderr | Other pipe may fill up and deadlock | Drain concurrently or merge/redirect |
| Reading only stdout, ignoring stderr | Child may block when writing error logs | Drain stderr or redirect |
| Closing stdout/stderr too early | Lost output or write failures on child side | Only close after drain finishes, unless intentionally cancelling |
| Keeping entire output in heap | Possible OOM with large output | Streaming, quotas, and bounded storage |
| Using readLine with non-newline protocol | Reader may wait forever | Define framing by bytes/length/delimiter |
| Using default charset | Text may corrupt across environments | Choose charset in process contract |
| Ignoring drain thread exceptions | Lost logs while reporting success | Collect and verify I/O errors |
| Thinking exit code 0 means I/O succeeded | Misses sink or log errors | Check exit code and I/O errors separately |
| Using Redirect.DISCARD on old Java | Does not compile | Check Java 9 milestone |
| Closing streams and assuming child stopped | Process may still be running | Manage waitFor/destroy separately |

## 23. Hands-on Exercises

**Exercise 1 — Identifying stream direction.** Write a parent program sending a line to the child's stdin. The child reads the line and writes the result to stdout. Indicate which streams belong to parent and child.

**Exercise 2 — EOF.** Write a child reading until EOF. Test running when parent closes stdin and when parent leaves stdin open; explain the difference.

**Exercise 3 — Two-pipe deadlock.** Create a child writing large data simultaneously to stdout and stderr. Write a parent reading sequentially to reproduce the blocking risk, then fix it using two drain threads.

**Exercise 4 — Merging stderr.** Use redirectErrorStream(true), verify output is read via getInputStream and no separate stderr pipe remains.

**Exercise 5 — File redirect.** On JDK 7+, redirect stdout/stderr to two files. Compare with pipes and identify who is responsible for closing the files.

**Exercise 6 — Capping output.** Write drainLimited to keep only a bounded prefix while still reading to EOF. Verify the child does not block after exceeding the storage quota.

**Exercise 7 — Charset and framing.** Create a child writing UTF-8 with non-ASCII characters. Read using an explicit charset; test readLine when the child sends no newline and design alternative framing.

**Exercise 8 — Errors and timeouts.** Simulate an unwritable sink, a non-exiting child, and an interrupted drain thread. Design cleanup ensuring resources are closed and no errors are missed.

**Exercise 9 — Redirect DISCARD.** On JDK 9+, discard unnecessary output. Determine which logs must still be kept to support operations and auditing.

## 24. Key Takeaways

- `Process.getOutputStream()` is the child's stdin; `getInputStream()` is stdout; `getErrorStream()` is stderr.
- The parent is responsible for sending/reading and closing the streams it owns.
- Close stdin after finishing sending so the child receives EOF if the protocol reads to EOF; flush only pushes data and does not end the stream.
- Drain stdout and stderr concurrently while the child runs to avoid full pipes and deadlocks.
- Use `redirectErrorStream(true)` when distinguishing the two channels is unnecessary; use file/inherit/discard redirects when suitable for the JDK baseline.
- Process streams are byte streams; agree on charset and framing with the child.
- Cap stored output while still draining the excess if the child should keep running normally.
- Check drain/sink I/O errors separately from the process's exit code.
- `waitFor`, `destroy`, and closing streams are distinct operations; cleanup is required across success, failure, timeout, and interruption.
- Note API versions: ProcessBuilder and redirectErrorStream are from Java 5; Redirect from Java 7; DISCARD from Java 9; waitFor timeout and destroyForcibly from Java 8.
