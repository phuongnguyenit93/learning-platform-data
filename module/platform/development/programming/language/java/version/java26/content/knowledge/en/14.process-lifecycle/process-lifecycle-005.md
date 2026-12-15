# Read Data You Want to Keep Before Closing

When running a child process with `ProcessBuilder`, Java provides streams to send data to the process and read results from it. Starting in JDK 26, `Process` implements `Closeable`/`AutoCloseable`, so it can be managed with `try`-with-resources. However, `Process.close()` closes all readers/writers of the process and waits for the process to terminate. Any data not yet completely read from standard output or standard error will be discarded.

Therefore, the order of operations is crucial: **read and store the stdout/stderr you want to keep, retrieve the exit code with `waitFor()`, and only then let `close()` release the resources**. If `close()` is called too early, you can lose output or fail to retrieve the termination status as intended.

## 1. The Three I/O Streams of a Process

When `ProcessBuilder.start()` creates a child process, by default the child process's stdin, stdout, and stderr are connected to pipes accessible by the parent Java process:

| Child process side | Parent Java process API | Data direction |
|---|---|---|
| Standard input (stdin) | `process.getOutputStream()` or `process.outputWriter()` | Parent Java writes, child process reads |
| Standard output (stdout) | `process.getInputStream()` or `process.inputReader()` | Child process writes, parent Java reads |
| Standard error (stderr) | `process.getErrorStream()` or `process.errorReader()` | Child process writes, parent Java reads |

The method names are easy to confuse: `getOutputStream()` is the stream parent Java uses to write to the child process's stdin; `getInputStream()` is the stream parent Java uses to read the child process's stdout.

```mermaid
flowchart LR
    J["Java process"] -->|"getOutputStream / outputWriter"| I["stdin"]
    O["stdout"] -->|"getInputStream / inputReader"| J
    E["stderr"] -->|"getErrorStream / errorReader"| J
    subgraph Child["Subprocess"]
      I
      O
      E
    end
```

Each pipe has a finite buffer determined by the operating system platform. If the child process writes a lot of data but parent Java does not read fast enough, the buffer can fill up and the child process will block. If parent Java simultaneously waits on `waitFor()` instead of reading output, both sides can wait on each other and create a deadlock.

## 2. What Does `Process.close()` Do in JDK 26?

Starting in JDK 26, the `java.lang.Process` class implements `Closeable` and `AutoCloseable`. This is an official API, not a preview feature. You can write:

```java
try (Process process = new ProcessBuilder("some-command").start()) {
    // Work with the process and I/O streams.
}
// Process.close() is called automatically when leaving the block.
```

Contract of `Process.close()`:

1. Closes all reader and writer streams attached to the process.
2. Waits for the process to terminate.
3. If the thread waiting inside `close()` is interrupted, the process is forcibly terminated; `close()` continues waiting until the process terminates and restores the interrupt status before returning or throwing `IOException`.
4. Calling `close()` multiple times is safe under the idempotent contract; subsequent calls after closing do nothing further.
5. If closing one or more streams encounters an `IOException`, the exception is thrown after the process has terminated; subsequent stream-closing errors are added as suppressed exceptions.

The most important point in the Javadoc: if data from the process's stdin/stdout/stderr is needed, that data must be read before calling `close()`. Content of streams not yet read to completion will be discarded or ignored. If the exit value is needed, `waitFor()` must be called before `close()`.

`close()` returns neither output nor exit code. It is a resource-closing step. Collecting results remains the application's responsibility.

### `close()` Is Not Synonymous with `destroy()`

`close()` closes the streams and waits for the process to terminate. Closing stdin usually causes the child process to receive EOF and may let it terminate if it has finished reading input. However, not every program exits upon receiving EOF; the process may continue running, wait on other resources, or execute a background loop. In that case, `close()` can wait for a very long time.

`destroy()` sends a termination request in a platform-dependent manner. `destroyForcibly()` requests forcible termination, though the process may not disappear instantaneously. When a deadline is needed, wait for a bounded duration, attempt normal termination, and only then use `destroyForcibly()` and `waitFor()` to confirm termination.

You should not expect that dropping references to `Process` will automatically terminate the child process. The process can continue running asynchronously; explicitly close resources when finished.

## 3. Reading Output and Retrieving the Exit Code Before Closing

For a simple program that produces finite output on a single stream, you can read until EOF, wait for termination, and store the exit code:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;

record ProcessResult(List<String> output, int exitCode) {}

static ProcessResult capture(List<String> command)
        throws IOException, InterruptedException {
    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectErrorStream(true);

    try (Process process = builder.start();
         BufferedReader output =
                 process.inputReader(StandardCharsets.UTF_8)) {

        // Only use this sequential read when the process does not need stdin
        // and stdout/stderr have been merged into one pipe.
        process.getOutputStream().close();

        List<String> lines = output.readAllLines();
        int exitCode = process.waitFor();

        return new ProcessResult(lines, exitCode);
    }
}
```

`redirectErrorStream(true)` merges stderr into stdout, so only one reader needs to be read. Closing `getOutputStream()` sends EOF to stdin; this operation is appropriate when the process does not need additional input. If the program needs input data, write and flush the data first, then close the writer once finished sending to signal that no more input remains.

At the end of the `try` block, `output` is closed first, then `process.close()` is called. At that point, output has already been read to EOF and the exit code has been saved. Therefore, closing the resources does not lose collected data.

If you need to keep stdout and stderr separate, do not read all of stdout before reading stderr sequentially when the process might write large amounts of data to both streams. Read both streams concurrently.

## 4. Reading stdout and stderr Concurrently to Avoid Deadlocks

The following example uses virtual threads to drain both pipes in parallel. Virtual threads have been an official feature since JDK 21; no preview flag is needed on JDK 26.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

record CapturedProcess(
        List<String> stdout,
        List<String> stderr,
        int exitCode) {}

static CapturedProcess captureBoth(List<String> command)
        throws IOException, InterruptedException, ExecutionException {

    try (Process process = new ProcessBuilder(command).start();
         BufferedReader stdout =
                 process.inputReader(StandardCharsets.UTF_8);
         BufferedReader stderr =
                 process.errorReader(StandardCharsets.UTF_8);
         ExecutorService readers =
                 Executors.newVirtualThreadPerTaskExecutor()) {

        // This example runs a command that does not need stdin.
        process.getOutputStream().close();

        Future<List<String>> stdoutResult =
                readers.submit(stdout::readAllLines);
        Future<List<String>> stderrResult =
                readers.submit(stderr::readAllLines);

        int exitCode;
        try {
            // Both readers are draining pipes while the process runs.
            exitCode = process.waitFor();
        } catch (InterruptedException e) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw e;
        }

        List<String> out = stdoutResult.get();
        List<String> err = stderrResult.get();
        return new CapturedProcess(out, err, exitCode);
    }
}
```

Both read tasks start before `waitFor()`, so the child process can continue writing without getting stuck on a full pipe. When the process terminates, the readers finish reading up to EOF; `Future.get()` retrieves the collected data. When exiting the block, the executor, readers, and finally `Process` are closed in reverse order of resource declaration.

The example uses `readAllLines()` for readability, so all output is held on the heap. For large or unbounded output, process line by line in the reader task, write to a file/consumer, or use `ProcessBuilder.redirectOutput(...)` and `redirectError(...)` so all data is not held in memory.

## 5. Sending stdin and Signaling EOF at the Right Time

Some processes return results only after reading all of stdin. If parent Java writes data but does not close the writer, the child process may keep waiting for more input. Write, flush if necessary, and close the writer once finished sending:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.util.List;

static List<String> askProcess(List<String> command, String request)
        throws Exception {
    try (Process process = new ProcessBuilder(command).start();
         BufferedWriter input =
                 process.outputWriter(StandardCharsets.UTF_8);
         BufferedReader output =
                 process.inputReader(StandardCharsets.UTF_8)) {

        input.write(request);
        input.newLine();
        input.close(); // Sends EOF; do not write more data after this point.

        List<String> response = output.readAllLines();
        int exitCode = process.waitFor();
        if (exitCode != 0) {
            throw new IllegalStateException(
                    "Subprocess failed with exit code " + exitCode);
        }
        return response;
    }
}
```

In this example, `input.close()` is called early so the child process knows input is complete. When the `try` block ends, the writer is closed again by the try-with-resources mechanism; re-closing a stream generally has no side effects, though the exact behavior of the specific stream applies.

If using both `outputWriter()` and `getOutputStream()` on the same process, call `flush()` on the writer before writing directly to the byte stream. It is better to pick a single write API to avoid buffered data and unpredictable write ordering.

## 6. Choosing Reader, Stream, and Charset

Java provides two reading/writing approaches for each stream:

| Data | Byte API | Character API |
|---|---|---|
| stdout | `getInputStream()` | `inputReader(Charset)` |
| stderr | `getErrorStream()` | `errorReader(Charset)` |
| stdin | `getOutputStream()` | `outputWriter(Charset)` |

Use only one reading approach per stream. For example, do not use `getInputStream()` and `inputReader()` simultaneously on the same stdout. The reader has its own buffer; if two APIs consume the same stream, bytes already read by one API are no longer available to the other, and buffered contents can be unpredictable. The same rule applies to stderr.

The methods without a charset parameter use `native.encoding` if valid, otherwise the JVM default charset. For child commands with a UTF-8 output contract, specify `StandardCharsets.UTF_8` to avoid depending on the locale of the host machine. If the child program emits output in another system encoding, choose the exact charset that program uses.

A reader is created the first time with a charset; calling the same method again with a different charset on the same `Process` throws `IllegalStateException`. Standardize the charset as soon as the reader is opened.

## 7. Redirecting Output When Data Is Large or Not Needed in Java

If the goal is to save logs or artifacts, you can redirect directly to files instead of passing through pipes:

```java
import java.nio.file.Path;
import java.util.List;

static int runToFiles(List<String> command, Path stdoutFile, Path stderrFile)
        throws Exception {
    ProcessBuilder builder = new ProcessBuilder(command)
            .redirectOutput(stdoutFile.toFile())
            .redirectError(stderrFile.toFile());

    try (Process process = builder.start()) {
        int exitCode = process.waitFor();
        return exitCode;
    }
}
```

When stdout or stderr is redirected to a file, the corresponding `getInputStream()` or `getErrorStream()` returns a null input stream: reading immediately receives EOF. Data resides in the files managed by `ProcessBuilder`'s redirect. Wait for the process to terminate before reading the files to ensure the child process has finished writing.

If you need to merge both streams into the same file or pipe:

```java
ProcessBuilder builder = new ProcessBuilder(command)
        .redirectErrorStream(true)
        .redirectOutput(Path.of("process.log").toFile());
```

With `redirectErrorStream(true)`, stderr is directed into stdout; `getErrorStream()`/`errorReader()` returns an empty stream. This simplifies collection, though it is no longer possible to distinguish which lines came from stdout and which came from stderr. The observed ordering is the write order into the merged stream, not a reliable timestamped log structure.

`inheritIO()` directs stdin/stdout/stderr of the child process to the streams of the current Java process. This is an appropriate option when you want output displayed directly to the console and do not need to collect output in code.

## 8. Retrieving the Exit Code Before Closing

`waitFor()` waits for the process to terminate and returns the exit code. By convention, `0` usually indicates success; a non-zero value indicates an error status according to the child program's contract. `exitValue()` only reads an existing status; if the process is still running, it throws `IllegalThreadStateException`.

To bound wait time, use `waitFor(timeout, unit)` or the overload taking `Duration`. A result of `true` means the process terminated within the deadline; `false` means the wait timed out. When `false`, do not call `exitValue()` immediately because the process may still be running.

A common timeout handling flow:

```java
import java.util.concurrent.TimeUnit;

static int waitWithTimeout(Process process) throws InterruptedException {
    if (!process.waitFor(20, TimeUnit.SECONDS)) {
        process.destroy();
        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroyForcibly();
        }
        process.waitFor();
    }
    return process.exitValue();
}
```

The behavior of `destroy()` depends on the platform and implementation; check `supportsNormalTermination()` if application policy depends on normal termination capability. `destroyForcibly()` can also take time to complete, so still call `waitFor()` afterward. Only after the process has terminated should you read the exit code and let `Process.close()` close the remaining resources.

`onExit()` provides a `CompletableFuture<Process>` that completes when the process terminates, regardless of exit code. It can be used to attach asynchronous callbacks, then read `exitValue()` or call `waitFor()` to retrieve the exit code. Canceling the `CompletableFuture` returned from `onExit()` does not cancel the operating system process.

## 9. Safe Sequence Before Calling close

For a process whose stdin/stdout/stderr are connected via pipes, use the following sequence:

1. Launch with `ProcessBuilder.start()`.
2. If sending data is needed, write to stdin, flush when needed, and close the writer once finished sending to signal EOF.
3. Read stdout and stderr while the process runs. If keeping the two streams separate, drain concurrently; if merged, read only the unified stream.
4. If there is a deadline, wait using `waitFor(timeout, unit)`; upon expiration, apply a `destroy()`/`destroyForcibly()` policy.
5. Wait for the process to terminate and store the exit code from `waitFor()` or `exitValue()`.
6. Finish reading and store any output/error you want to keep.
7. Close the readers/writers and `Process`; `Process.close()` closes any remaining streams and waits for the process to terminate.

Do not call `process.close()` before steps 3 and 5 if output data or exit code needs to be preserved. If output is redirected to a file, read the file after the process has terminated and finished writing.

```mermaid
flowchart TD
    A["ProcessBuilder.start()"] --> B["Send stdin if needed"]
    B --> C["Close stdin to send EOF"]
    C --> D["Drain stdout/stderr"]
    D --> E["waitFor / handle timeout"]
    E --> F["Save exit code and output"]
    F --> G["Close reader/writer"]
    G --> H["Process.close()"]
```

## 10. Cases Prone to Data Loss or Hanging

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling `close()` before reading stdout/stderr | Unread output is discarded/ignored | Drain and store data first |
| Needing exit code but only calling `close()` | `close()` does not return an exit code | Call `waitFor()` before close |
| Waiting on `waitFor()` while not reading pipes | Pipes fill up, subprocess blocks; parent and child may deadlock | Drain concurrently or redirect |
| Reading all of stdout before reading stderr | Subprocess may hang because stderr buffer fills up | Use two concurrent readers or merge |
| Writing stdin without closing after finishing sending | Child process keeps waiting for EOF | Close writer after sending input |
| Calling `exitValue()` while process is still running | `IllegalThreadStateException` | Wait for `waitFor()` or `onExit()` |
| Assuming dropping reference kills the process | Process may keep running in the background | Close or destroy explicitly |
| Using `readAllLines()` for unbounded output | Heap grows continuously | Stream line by line or redirect to file |

If the child process spawns additional child processes, terminating the parent process does not mean the entire process tree has terminated. `ProcessHandle.descendants()` returns a snapshot of descendants at the time of the query; processes may appear or terminate concurrently, so an explicit process-tree management policy is needed if the application owns nested child processes.

## 11. Version Differences and Stability

| Version | Relevant capability | Status |
|---|---|---|
| JDK 9 | `ProcessHandle`, `onExit()`, `children()`, `descendants()`, `TimeUnit` timeout overload of `waitFor`, `ProcessBuilder.startPipeline()` | Official API |
| JDK 17 | `inputReader`, `errorReader`, `outputWriter` and overloads taking `Charset` | Official API |
| JDK 21 | Virtual threads, usable to drain stdout/stderr concurrently at low cost | Official API |
| JDK 24 | `waitFor(Duration)` | Official API |
| JDK 26 | `Process` implements `Closeable`/`AutoCloseable`; `Process.close()` closes streams and waits for process exit | Official API, `Since: 26` |

On JDK 26, use `try (Process process = builder.start())` directly. When compatibility with JDK 25 or earlier is required, `Process` cannot be used in try-with-resources because the `close()` API does not exist in those versions; streams and process lifecycle must be managed using the target version's APIs. Do not enable `--enable-preview` for the Process APIs discussed in this lesson because they are not preview features.

## 12. Key Takeaways

- `getOutputStream()` writes to the child process's stdin; `getInputStream()` reads stdout; `getErrorStream()` reads stderr.
- JDK 26 adds `Process.close()` and the ability to use `Process` with try-with-resources.
- `close()` closes readers/writers and waits for the process to terminate; unread data from stdout/stderr is discarded.
- If the exit code is needed, call `waitFor()` before `close()`; `exitValue()` is only usable once the process has terminated.
- Drain stdout/stderr while the process runs to avoid full pipes and deadlocks; use two concurrent readers if keeping the two streams separate.
- Close stdin once all input is sent so the child process receives EOF.
- Choose a charset explicitly; do not read the same pipe with both a stream and a reader.
- Use file redirection or streaming when output is large; do not hold unbounded output with `readAllLines()`.
- If `close()` is interrupted while waiting, the process is forcibly terminated and `close()` still waits for completion.

## References

- [Java SE 26 API: `Process` — close, streams, waitFor, exitValue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html)
- [Java SE 26 API: `ProcessBuilder` — redirects and merged output](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE 26 API: `ProcessHandle` — process tree and onExit](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html)
- [Java SE 25 API: `Process` — comparison before AutoCloseable support](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html)
- [Java SE 26 Core Libraries Developer Guide: Redirecting Output from a Process](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf)
