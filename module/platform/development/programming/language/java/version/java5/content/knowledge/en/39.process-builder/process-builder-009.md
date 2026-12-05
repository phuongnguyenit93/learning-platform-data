# redirectErrorStream and Merging Error Output

## 1. Why Merge stdout and stderr?

A subprocess typically has two independent output streams:

- **Standard output (stdout):** main data or results produced by the program.
- **Standard error (stderr):** diagnostic messages, warnings, and errors.

In Java, `Process.getInputStream()` reads the subprocess's stdout, while `Process.getErrorStream()` reads stderr. If an application simply wants to collect all output into a single stream for display or logging, it can configure `ProcessBuilder.redirectErrorStream(true)`.

When this option is enabled, the subprocess's stderr is merged into stdout. The application reads both kinds of output via `Process.getInputStream()`; there is no longer a separate stderr stream for collecting data.

`ProcessBuilder` and `redirectErrorStream(boolean)` have existed since Java 5 and remain standard APIs in modern Java.

## 2. Two Default Streams of Process

If merging is not enabled and output is not redirected to files or console, Process provides three streams:

| Method | Data direction | Meaning |
|---|---|---|
| `getOutputStream()` | Java parent → child | Write to the subprocess's stdin |
| `getInputStream()` | Child → Java parent | Read the subprocess's stdout |
| `getErrorStream()` | Child → Java parent | Read the subprocess's stderr |

Method names are defined from the perspective of the Java process controlling Process. Thus, `getOutputStream()` is actually where the parent sends data to the child's stdin.

By default, stdout and stderr are two separate pipes. If the application does not read a pipe while the subprocess writes enough data into it, the pipe can fill up and cause the subprocess to block on write.

## 3. Enabling redirectErrorStream(true)

Merging can be enabled directly on ProcessBuilder before calling `start()`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.redirectErrorStream(true);

Process process = builder.start();
```

Once enabled, output from the child's stdout and stderr flows together into the stream returned by `process.getInputStream()`.

Calling `redirectErrorStream(true)` returns the ProcessBuilder itself so configuration calls can be chained:

```java
Process process = new ProcessBuilder("tool", "--check")
        .redirectErrorStream(true)
        .start();
```

Executable names and parameters in the example depend on programs available on PATH. Passing each argument as a separate element avoids manually building shell commands.

## 4. Reading Merged Output via getInputStream()

When merged, only one reader is needed to receive both stdout and stderr:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

Process process = new ProcessBuilder("tool", "--check")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Child không cần dữ liệu stdin.

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                Charset.defaultCharset()))) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}

int exitCode = process.waitFor();
System.out.println("exitCode=" + exitCode);
```

The example uses try-with-resources (Java 7 and later). For real programs, choose the charset according to the child tool's documentation; `Charset.defaultCharset()` is only suitable if the child's encoding matches the JVM's default charset.

Reading to EOF before calling `waitFor()` allows the subprocess to keep writing output without hitting a full pipe. This example assumes the child will terminate; if the child runs long or can hang, add a timeout and process cancellation policy.

## 5. Does getErrorStream() Still Have Data?

When `redirectErrorStream(true)` is enabled, stderr has been merged into stdout. Under the Process contract, the stream returned by `getErrorStream()` will not supply separate stderr output bytes; reading this stream yields EOF.

```java
import java.io.InputStream;

Process process = new ProcessBuilder("tool")
        .redirectErrorStream(true)
        .start();

InputStream combined = process.getInputStream();
InputStream separateError = process.getErrorStream();

// Đọc output đã hợp nhất từ combined.
// separateError không còn chứa stderr riêng.
```

Do not create two readers and wait for data from both streams after merging is enabled. A reader for separate stderr will receive no error messages; they are already in the combined stream.

If you need to distinguish main output from errors to apply different log levels, processing, or storage, do not enable merging.

## 6. Data Flow Diagram Before and After Merging

By default, two independent streams:

```text
Java parent                         Child process
-----------                         -------------
process.getInputStream()  <--------- stdout
process.getErrorStream()  <--------- stderr
process.getOutputStream() ---------> stdin
```

When `redirectErrorStream(true)` is enabled:

```text
Java parent                         Child process
-----------                         -------------
process.getInputStream()  <--------- stdout
                           <--------- stderr (merged)
process.getErrorStream()  <--------- no separate error bytes
process.getOutputStream() ---------> stdin
```

Merging only alters the output path. It does not alter stdin and does not automatically send input data to the child.

## 7. Merging Does Not Label the Source of Each Line

After merging, the application receives a single shared byte stream. Each line does not carry metadata indicating whether it came from stdout or stderr.

For example, the child might write:

```text
Starting task
WARNING: configuration is incomplete
Task completed
```

The application only reads bytes in the order they appear on the combined stream. If you need to know whether the warning line was originally written via stderr or stdout, that information is no longer represented as two separate channels.

If provenance must be preserved, keep the two streams independent and label them on the parent side when reading each stream.

## 8. Output Ordering When Merged

Merging lets the parent observe one stream instead of two pipes, yet does not guarantee the logical order in which threads inside the child intended to write.

Factors that can affect observed ordering:

- stdout and stderr may be buffered differently.
- Multiple threads inside the child may write concurrently.
- The child may accumulate data in buffers before flushing.
- A large write may be split into multiple low-level write operations.

Therefore, do not use merged line order as a synchronization protocol or exact proof of internal child event ordering. If business ordering matters, the child should write sequence numbers/timestamps or emit a structured event channel.

## 9. redirectErrorStream(true) and redirectError(...)

ProcessBuilder also has `redirectError(File)` and `redirectError(Redirect)` to send stderr to a separate destination. When `redirectErrorStream(true)` is enabled, a separate redirectError configuration is ignored because stderr is merged into stdout.

Example:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder("tool", "--run");

builder.redirectError(new File("error.log"));
builder.redirectErrorStream(true);

// stderr được nhập vào stdout; error.log không còn là đích riêng.
Process process = builder.start();
```

Do not configure a separate redirectError expecting both merging and writing stderr to that file. These two policies are mutually exclusive at the ProcessBuilder level.

If you want stdout and stderr written together into one file, merge first and then redirect stdout to the file with `redirectOutput`.

## 10. Merging and redirectOutput(file)

You can merge stderr into stdout and redirect the combined stream to a file:

```java
import java.io.File;

File logFile = new File("process.log");

ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);
builder.redirectOutput(logFile);

Process process = builder.start();
process.getOutputStream().close(); // Không gửi input cho child.
int exitCode = process.waitFor();
```

Both stdout and stderr of the child are written into `process.log`. The parent does not need to read output pipes in this case.

Once stdout is redirected to a file, `process.getInputStream()` no longer provides output data for the parent to read. Similarly, because stderr is merged, `getErrorStream()` provides no separate stderr channel.

`redirectOutput(File)` and Redirect types were added after Java 5; these are current APIs in modern Java. The example uses File to represent the redirect destination.

## 11. Merging and redirectOutput(INHERIT)

If you want child output to appear directly on the console or wherever the parent process's output goes, use `Redirect.INHERIT`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);
builder.redirectOutput(ProcessBuilder.Redirect.INHERIT);

Process process = builder.start();
process.getOutputStream().close(); // Không gửi input cho child.
int exitCode = process.waitFor();
```

Both stdout and stderr of the child go together to the inherited stdout destination. The parent does not need to read output via `getInputStream()`.

Because output has been redirected away from the parent's pipes, `getInputStream()` provides no output data for reading in the parent.

This approach is convenient for interactive commands or administrative tasks where an operator needs to watch logs directly. It reduces the parent's ability to process lines individually, filter content, or store in a custom structure.

## 12. Do Not Let Full Pipes Cause Deadlock

A common mistake is calling `waitFor()` before reading output:

```java
Process process = new ProcessBuilder("tool", "--verbose")
        .redirectErrorStream(true)
        .start();

int exitCode = process.waitFor(); // Có thể chờ mãi nếu pipe đầy.

// Chỉ đọc sau waitFor là quá muộn nếu child bị chặn khi ghi.
```

If the child writes more output than pipe capacity, the child will block waiting for the parent to read. Meanwhile, the parent is waiting for the child to exit in `waitFor()`. Both sides waiting for each other creates a deadlock.

With pipe-captured output, start reading right after `start()` and continue reading until EOF. Only after the stream finishes should you call waitFor in a simple synchronous reading model.

When keeping stdout/stderr separate, both streams must be read concurrently; reading one stream sequentially can cause the other pipe to fill up.

## 13. Closing stdin When the Child Needs No Input

Some subprocesses only exit after receiving EOF from stdin. If the parent sends no data yet leaves `process.getOutputStream()` open, the child may wait for input indefinitely.

Close this stream to signal EOF:

```java
Process process = new ProcessBuilder("tool", "--batch")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close();

// Tiếp tục đọc process.getInputStream() đến EOF.
// Sau đó gọi process.waitFor().
```

Only close stdin after sending all necessary data. If the child needs input, write data, flush where appropriate, and close the stream when no more data remains.

Closing stdin does not mean closing the child's stdout or stderr.

## 14. Charset of Subprocess Output

Process provides byte streams, not Readers with declared encodings. The parent must decode bytes into characters using the charset the child uses.

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

Process process = new ProcessBuilder("tool", "--help")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Ví dụ child không cần stdin.

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
```

The example assumes the child tool outputs UTF-8. `StandardCharsets` has existed since Java 7. If the tool uses encoding based on locale or custom configuration, read the tool's documentation and configure child/parent consistently.

Do not use the wrong charset and conclude data was corrupted in the child. The error may solely be in the parent's decoding step.

## 15. When Output Can Be Very Large

Reading all output into a single String or byte array can consume significant memory. For tools producing long logs, process line by line or forward chunk by chunk:

```java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {

    String line;
    while ((line = reader.readLine()) != null) {
        logLine(line);
    }
}
```

`logLine` is an application-defined function. Avoid processing each line too slowly causing the parent to fall behind the child's pace; if the log sink bottlenecks, the pipe can still fill up.

For binary output, do not use BufferedReader or readLine. Read bytes in buffers and write to the appropriate destination.

## 16. Timeouts and Process Cancellation

`Process.waitFor(timeout, unit)` has existed since Java 8 and allows waiting for a process for a specified duration. If output is still captured via pipe, synchronous reading may be blocking and never return to check the timeout.

A simple approach for commands not needing direct output processing is redirecting output to a file/inherit and then waiting with a timeout:

```java
import java.io.File;
import java.util.concurrent.TimeUnit;

ProcessBuilder builder = new ProcessBuilder("tool", "--batch");
builder.redirectErrorStream(true);
builder.redirectOutput(new File("process.log"));

Process process = builder.start();
process.getOutputStream().close();

boolean finished = process.waitFor(30, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();

    if (!process.waitFor(5, TimeUnit.SECONDS)) {
        process.destroyForcibly().waitFor();
    }
}
```

`destroyForcibly()` has existed since Java 8. If you need to capture output concurrently with a timeout, organize a dedicated stream-reading task and coordinate timeout, process destruction, stream closing, and waiting for the reader task to finish. Do not block the coordinating thread on an unbounded read operation expecting that same thread to check the timeout itself.

Cancelling a Process does not necessarily automatically terminate any child processes spawned by that child. If the tool launches additional processes, an appropriate process tree management policy matching the platform and application permissions is needed.

## 17. Reading stdout and stderr Separately When Classification Is Needed

If output needs labeling, keep `redirectErrorStream(false)` (the default) and read both streams concurrently.

Example using two independent tasks:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void copyLines(InputStream stream, String label) {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(stream, StandardCharsets.UTF_8))) {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println(label + ": " + line);
        }
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
}

Process process = new ProcessBuilder("tool", "--run").start();
process.getOutputStream().close(); // Ví dụ child không cần stdin.
ExecutorService readers = Executors.newFixedThreadPool(2);

Future<?> stdout = readers.submit(
        () -> copyLines(process.getInputStream(), "OUT"));
Future<?> stderr = readers.submit(
        () -> copyLines(process.getErrorStream(), "ERR"));

int exitCode = process.waitFor();
stdout.get();
stderr.get();
readers.shutdown();
```

This is an illustrative fragment for Java 8 and later because it uses lambdas. Production code must ensure the executor is shut down in finally or appropriate try-with-resources for the JDK version. If a reader task fails, collect the error and cancel the process per policy rather than ignoring the Future.

Do not use this pattern when `redirectErrorStream(true)` is enabled: the separate stderr stream no longer has data to read.

## 18. When to Merge, When to Keep Separate?

| Requirement | Appropriate configuration |
|---|---|
| Display all output as a single log | `redirectErrorStream(true)` |
| Write stdout and stderr into one shared file | Merge then `redirectOutput(file)` |
| Display output directly on console | Merge then redirect output INHERIT |
| Save stdout as result, stderr as separate error log | Keep two streams separate and read concurrently |
| Tag INFO/ERROR levels by source | Keep two streams separate |
| Protocol requires stdout to contain only machine-readable data | Keep stdout separate, stderr separate |
| Small tool only needing diagnostic collection | Merging is usually simpler |

There is no optimal configuration for every program. Decide based on whether the parent needs to know output provenance, handle the two channels differently, and preserve pure data stdout.

## 19. Do Not Use Shell Redirection Instead of ProcessBuilder Unnecessarily

You may see shell commands like `2>&1` to merge stderr into stdout. However, when this behavior is needed in Java, using `redirectErrorStream(true)` is clearer and independent of shell syntax.

```java
Process process = new ProcessBuilder(
        "tool", "--input", "data.txt")
        .redirectErrorStream(true)
        .start();
```

ProcessBuilder passes the command and individual arguments to the launched process; it does not automatically interpret shell pipes, wildcards, environment variables, or redirect operators.

If a shell pipeline is truly needed, invoke the appropriate shell for the operating system and pass the command according to that shell's syntax. Do not concatenate untrusted data into a shell string; prefer an argument list to prevent command injection.

## 20. ProcessBuilder Is a Mutable Configuration

`ProcessBuilder` holds command, environment, working directory, and redirect configuration before start. Configuration must be completed before launching:

```java
import java.io.File;

ProcessBuilder builder = new ProcessBuilder(
        "tool", "--report", "daily");

builder.directory(new File("work"));
builder.redirectErrorStream(true);

Process process = builder.start();
```

You should not share a ProcessBuilder being mutated across multiple threads without synchronization. Each independent run should usually create a separate builder to avoid mixing command, directory, or redirect configuration across launches.

Modifying the builder after calling start does not change the configuration of the already running Process.

## 21. Exit Code Does Not Replace Reading Output

After the process exits, `waitFor()` returns the exit code. This is a success/failure signal per the subprocess's convention; stdout/stderr content is diagnostic data or results.

```java
Process process = new ProcessBuilder("tool", "--validate")
        .redirectErrorStream(true)
        .start();

process.getOutputStream().close(); // Child chỉ tạo output.

StringBuilder output = new StringBuilder();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                process.getInputStream(),
                StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        output.append(line).append(System.lineSeparator());
    }
}

int exitCode = process.waitFor();

if (exitCode != 0) {
    throw new IllegalStateException(
            "Tool failed with exit code " + exitCode
            + ": " + output);
}
```

Do not assume every program uses exit codes 0/1 identically; read the tool's documentation. Some tools use specific codes for warnings, syntax errors, or actionable states.

If output is very large, do not accumulate all of it in a StringBuilder; log line by line or to a file.

## 22. Handling Errors During start and When Reading Process

`ProcessBuilder.start()` can throw IOException if the executable does not exist, lacks run permissions, or the process cannot be created. Reading streams can also encounter IOException. `waitFor()` can be interrupted.

The handling pattern should preserve the root cause and restore the interrupt flag where appropriate:

```java
try {
    Process process = new ProcessBuilder("tool", "--run")
            .redirectErrorStream(true)
            .start();

    // Đọc output và chờ process tại đây.
} catch (IOException e) {
    throw new IllegalStateException("Cannot start/read tool", e);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting for tool was interrupted", e);
}
```

The snippet above is a handling skeleton; real code must put readers and cleanup in try/finally so streams are closed and the process is not left running unintentionally when errors occur.

Do not swallow IOException or InterruptedException and proceed as if the process succeeded. Incomplete output status must be reported clearly.

## 23. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Enabling merge yet still reading getErrorStream | Receives no separate stderr | Read getInputStream |
| Waiting for waitFor before draining pipe | Child may block due to full pipe | Read output immediately or redirect to file |
| Reading only stdout when two streams are separate | stderr fills up and child blocks | Read both concurrently |
| Thinking merging preserves source labels | Cannot distinguish stdout/stderr | Keep two streams if provenance is needed |
| Enabling redirectErrorStream then redirectError(file) | Separate stderr redirect is ignored | Merge then redirectOutput(file), or keep separate |
| Assuming line order matches logical order in child | Buffering/threads can alter expected order | Use sequence/timestamps in protocol |
| Decoding with wrong charset | Corrupted characters in logs | Agree on charset with child |
| Not closing stdin when child waits for EOF | Child may wait indefinitely for input | Close getOutputStream after sending |
| Capturing unbounded output into memory | Possible OutOfMemoryError | Stream to file or process chunk by chunk |
| Waiting on unbounded read before checking timeout | Coordinating thread cannot check timeout | Separate reader task or file redirect |
| Thinking ProcessBuilder automatically runs a shell | Shell pipes/redirects do not work as expected | Use redirect APIs or invoke shell explicitly |
| Ignoring exit code and read errors | Reports success even though tool failed | Check exit code, IOException, and reader status |

## 24. Hands-on Exercises

**Scenario:** A Java application invokes a configuration validation tool. The tool writes results to stdout, warnings to stderr, and returns a non-zero exit code when detecting errors.

### Exercise A — Observing the Two Default Streams

1. Run a command that produces output on both stdout and stderr.
2. Read `getInputStream()` and `getErrorStream()` with two readers.
3. Label each line with OUT and ERR.
4. Read both streams concurrently to avoid full pipes.
5. Check the exit code after the child finishes.

### Exercise B — Merging with redirectErrorStream

1. Enable `redirectErrorStream(true)` before start.
2. Read only `getInputStream()`.
3. Verify both stdout and stderr appear.
4. Verify `getErrorStream()` has no separate data left.
5. Explain why provenance cannot be reclassified after merging.

### Exercise C — Writing Merged Output to a File

1. Enable redirectErrorStream.
2. Configure redirectOutput to a log file.
3. Run a tool with both stdout and stderr.
4. Wait for the process and check the exit code.
5. Verify the file contains both output types and the parent does not need to drain the input pipe.

### Exercise D — Handling Timeouts and Large Output

1. Create a child producing large output.
2. Try waiting with waitFor before reading to observe the deadlock risk.
3. Write a reader consuming output line by line or chunk by chunk.
4. Add a timeout and cancel the process on expiration.
5. Verify cleanup of streams, reader tasks, and process.

### Exercise E — Choosing Configuration by Contract

1. Design a command where stdout is JSON and stderr is diagnostic.
2. Choose keeping the two streams separate.
3. Design a command that only produces human-readable text logs.
4. Choose merging and redirectOutput(file).
5. Document charset, exit codes, and versioning rules of the output contract.

**Completion Criteria:** accurately explain the effect of redirectErrorStream, read the right stream after merging, avoid pipe deadlock, choose the right redirectOutput, handle charset/timeout/exit code, and know when stdout/stderr must be kept separate.

## 25. Key Takeaways

- `ProcessBuilder.redirectErrorStream(true)` merges the child's stderr into stdout.
- When merged, read both output types via `Process.getInputStream()`; `getErrorStream()` no longer holds separate stderr data.
- `Process`'s `getOutputStream()` is the child's stdin, unaffected by redirectErrorStream.
- Merging does not label provenance and does not guarantee logical ordering across writing threads in the child.
- You can merge and then redirectOutput to a file or INHERIT so the parent does not have to drain pipes.
- When capturing via pipes, read output immediately; do not call waitFor first and drain later.
- If keeping the two streams separate, stdout and stderr must be consumed concurrently.
- Close stdin when the child needs no more input to send EOF.
- Choose charset per the child's output contract; Process provides byte streams.
- Use timeouts and process cancellation coordinated with reader tasks; avoid blocking unboundedly in the coordinating thread.
- Check exit codes and I/O errors; output does not replace the process exit status.
- ProcessBuilder and redirectErrorStream are from Java 5; Redirect, try-with-resources, StandardCharsets, timeouts, and destroyForcibly were added in later Java versions yet remain current APIs.

### Standard References

- [Java SE API — ProcessBuilder.redirectErrorStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html#redirectErrorStream())
- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html)
- [Java SE API — ProcessBuilder.Redirect](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html)
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
