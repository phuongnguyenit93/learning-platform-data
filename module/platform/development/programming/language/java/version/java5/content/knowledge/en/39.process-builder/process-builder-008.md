# Managing Process stdin, stdout, and stderr Streams

When Java launches an external program using `ProcessBuilder`, the parent process can communicate with the subprocess through three standard streams: stdin (standard input), stdout (standard output), and stderr (standard error). In the `Process` API, method names are defined from the perspective of the parent process: `getOutputStream()` sends bytes into the subprocess's stdin; `getInputStream()` reads stdout; `getErrorStream()` reads stderr.

These three streams are typically connected via pipes. If the subprocess writes a lot of data to stdout or stderr without the parent process reading fast enough, the pipe can fill up and cause the subprocess to block. If the parent calls `waitFor()` before consuming output, both sides can wait for each other and create a deadlock. Therefore, you must design how to send stdin, read stdout/stderr concurrently, close streams, and clean up the process according to its lifecycle.

This lesson belongs to the **ProcessBuilder** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations still applicable in modern Java; this lesson focuses on the `Process` stream contract, pipe management, output redirection, encoding, error handling, and safe process coordination.

## 1. Three Standard Streams of a Process

A typical process has three channels:

| Stream | Role in subprocess | Role of parent Java process |
| --- | --- | --- |
| stdin | Receives input data | Writes via `Process.getOutputStream()` |
| stdout | Writes normal results | Reads via `Process.getInputStream()` |
| stderr | Writes error/diagnostic messages | Reads via `Process.getErrorStream()` |

Method names can be confusing because `getOutputStream()` is output from the parent Java perspective, yet the data goes into the subprocess's stdin. Conversely, `getInputStream()` is input for the parent Java, yet the data comes from the subprocess's stdout.

## 2. Data Flow Diagram

```text
              Tiến trình Java cha
        +--------------------------------+
        |                                |
        |  Process.getOutputStream()     |
        |          ghi byte              |
        +-------------+------------------+
                      |
                      v
                stdin của con
        +-------------+------------------+
        |          Tiến trình con        |
        |                                |
        |  stdout              stderr   |
        +----+--------------------+------+
             |                    |
             v                    v
       getInputStream()     getErrorStream()
        cha đọc byte          cha đọc byte
```

With the default configuration, `ProcessBuilder` creates pipes for the three streams. The parent Java is responsible for sending input data if needed and consuming output if it wants to keep or process results.

## 3. ProcessBuilder and Default Pipe Configuration

Example of launching a program:

```java
ProcessBuilder builder = new ProcessBuilder("some-command", "--version");
Process process = builder.start();
```

`ProcessBuilder` accepts the command along with its arguments as separate elements. Do not concatenate the entire command into a single string assuming Java will automatically parse shell syntax. If a shell is genuinely needed, you must invoke the shell executable and pass each argument according to the operating system's rules.

With the default configuration, the subprocess's stdin, stdout, and stderr are connected to the `Process` object's streams. If the application does not need stdin interaction, it can close the outgoing stream to signal to the subprocess that there is no more input data.

`ProcessBuilder` and `redirectErrorStream(boolean)` have existed since Java 5; the stream accessors on `Process` have existed since Java 1.0. Some utilities in the examples use newer Java versions: try-with-resources, `StandardCharsets`, and file redirects are from Java 7; lambdas are from Java 8; `waitFor(timeout, unit)` overloads and `destroyForcibly()` are also from Java 8. When compiling for older runtimes, substitute corresponding syntax/utilities while preserving the same pipe management principles.

## 4. Sending Data to stdin with getOutputStream()

`Process.getOutputStream()` returns the parent process's output stream, connected to the subprocess's stdin:

```java
Process process = new ProcessBuilder("some-command").start();

try (OutputStream childStdin = process.getOutputStream()) {
    childStdin.write("hello\n".getBytes(StandardCharsets.UTF_8));
    childStdin.flush();
}
```

When the stream is closed, the subprocess receives EOF (end-of-file) after the sent bytes. Many programs read stdin until EOF before starting processing or exiting; therefore, closing the stream is part of the protocol, not just resource cleanup.

If the subprocess requires multiple rounds of interaction, keep the stream open during the exchange, write and flush each message per the protocol, and close when finished. Do not close immediately after sending partial data if the program is still waiting for further input.

## 5. Reading stdout with getInputStream()

`Process.getInputStream()` allows the parent Java to read data the subprocess writes to stdout:

```java
Process process = new ProcessBuilder("some-command").start();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
            process.getInputStream(),
            StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println("OUT: " + line);
    }
}
```

The snippet above is suitable when output is line-based text and the subprocess uses UTF-8. If output is binary, do not use `Reader` or `readLine()`; read bytes directly from `InputStream`.

## 6. Reading stderr with getErrorStream()

`Process.getErrorStream()` reads data the subprocess writes to stderr:

```java
Process process = new ProcessBuilder("some-command").start();

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
            process.getErrorStream(),
            StandardCharsets.UTF_8))) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.err.println("ERR: " + line);
    }
}
```

stderr is typically used for warnings, errors, and diagnostic information. However, do not assume every program only writes errors to stderr or that all stdout is clean data; the output contract depends on the subprocess.

## 7. Why Must stdout and stderr Be Read Concurrently?

Pipes have finite capacity. If the subprocess writes continuously to stderr while the parent Java only reads stdout, the stderr pipe can fill up. Then the subprocess blocks on its stderr write call. Meanwhile, the parent Java may be waiting on stdout or waiting for the process to exit, preventing both sides from making progress.

Dangerous scenario:

```text
Java cha: đọc stdout --------------------> chờ thêm output
Tiến trình con: ghi stderr -> pipe đầy -> bị block
Tiến trình con không thể tiếp tục xử lý để tạo stdout
Java cha không đọc stderr nên không giải phóng pipe
```

Calling `waitFor()` must not be assumed sufficient for the process to terminate on its own. The parent must consume connected pipes before or while waiting for the process.

## 8. Deadlock When Calling waitFor() Before Reading Output

The following pattern can deadlock if the subprocess writes substantial output:

```java
Process process = new ProcessBuilder("some-command").start();

int exitCode = process.waitFor();
String output = readText(process.getInputStream());
```

The parent waits for the process to finish before reading stdout. If the stdout pipe fills up, the subprocess blocks on write and cannot finish. Both parent and child wait. `readText()` is the stream-reading helper presented in section 10; used here to focus on operation ordering.

Read output while the process is running; only call `waitFor()` in coordination with draining stdout and stderr.

## 9. Reading Both Streams with Two Concurrent Tasks

A common approach is using two tasks dedicated to reading stdout and stderr. The example below uses an executor so both pipes are consumed in parallel:

```java
ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder("some-command").start();

Future<String> stdout = readers.submit(
    () -> readText(process.getInputStream())
);
Future<String> stderr = readers.submit(
    () -> readText(process.getErrorStream())
);

try (OutputStream childStdin = process.getOutputStream()) {
    // Không có input cần gửi; đóng để phát EOF.
}

int exitCode = process.waitFor();
String out = stdout.get();
String err = stderr.get();
readers.shutdown();
```

The `readText()` function must read to EOF and handle encoding properly. In a real application, ensure the executor is shut down in `finally` or use an appropriate resource management mechanism; this example focuses on illustrating two concurrent reader threads.

If the subprocess needs stdin, send sufficient data and flush before closing the stream. Both readers must still run while the child can write output.

If `waitFor()` or `Future.get()` is interrupted, cancel/stop the process per policy, restore the interrupt flag, and close owned resources. If a reader task fails, do not leave the process continuing to write into a pipe with no consumer.

## 10. UTF-8 Text Reading Function

A simple helper:

```java
static String readText(InputStream input) throws IOException {
    StringBuilder result = new StringBuilder();
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8))) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
    }
    return result.toString();
}
```

This helper reads to EOF and closes the passed stream. It holds the entire content in memory, so only use it when output size is bounded or known. For large/unbounded output, stream chunk by chunk to a file, parser, or consumer rather than accumulating everything in a `StringBuilder`.

## 11. Merging stderr into stdout with redirectErrorStream()

If distinguishing the two channels is unnecessary, you can instruct ProcessBuilder to merge stderr into stdout:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectErrorStream(true);

Process process = builder.start();
try (InputStream combined = process.getInputStream()) {
    // Đọc cả stdout và stderr từ cùng một stream.
}
```

When `redirectErrorStream(true)` is enabled, stderr data is merged into the stdout stream. The parent only needs to consume `getInputStream()`; no separate reader is needed for stderr. This reduces the risk of forgetting a pipe, but loses source metadata per line: the parent no longer knows whether a byte came from stdout or stderr.

## 12. Redirecting stdout and stderr to Files

If output only needs to be saved, you can redirect directly from the subprocess to files:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectOutput(new File("command.out"));
builder.redirectError(new File("command.err"));

Process process = builder.start();
process.getOutputStream().close(); // Không gửi stdin; phát EOF cho tiến trình con.
int exitCode = process.waitFor();
```

File redirect APIs were added in Java 7 and are still used in modern Java. Once redirected to files, the parent Java does not read that content via the default `getInputStream()` or `getErrorStream()` pipes. Read the files after the process completes if results need analysis.

The example also redirects stderr so no default error pipe is left neglected while the parent calls `waitFor()`.

## 13. Using inheritIO() to Inherit the Parent's Console

`inheritIO()` connects the subprocess's stdin, stdout, and stderr to the corresponding streams of the current Java process:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.inheritIO();

Process process = builder.start();
int exitCode = process.waitFor();
```

This approach is useful for command-line tools or tasks where the operator needs to see output directly on the console. When using `inheritIO()`, the application does not collect those streams via `Process` in the default pipe manner.

## 14. Redirecting stdin from a File

If the subprocess needs to read data from a file, you can redirect input:

```java
ProcessBuilder builder = new ProcessBuilder("some-command");
builder.redirectInput(new File("input.txt"));
builder.redirectOutput(new File("output.txt"));
builder.redirectError(new File("error.txt"));

Process process = builder.start();
int exitCode = process.waitFor();
```

Java does not need to manually copy bytes into `getOutputStream()`; the operating system feeds file contents into the process's stdin. Choose this approach when input is already in a file and the subprocess supports that format.

## 15. Choosing Between Pipe, Merge, File, and inheritIO

| Configuration | Suitable when | Points to note |
| --- | --- | --- |
| Default pipes | Direct input/output exchange with Java is needed | Must read pipes promptly |
| `redirectErrorStream(true)` | No need to distinguish stdout and stderr | Two channels are merged |
| `redirectOutput(file)` / `redirectError(file)` | Output needs saving for later processing | Manage files, disk size, and access permissions |
| `redirectInput(file)` | Input is already in a file | No need to write via stream |
| `inheritIO()` | Child should use parent's console | Java does not capture streams as separate pipes |

Choose based on interaction requirements, capacity control, and error observability. Do not open pipes without a plan to consume the data.

## 16. Encoding: Streams Are Bytes, Not Strings

`Process` methods return byte streams. They do not automatically know whether the subprocess's output is UTF-8, Windows-1252, or another encoding.

When converting bytes to text, both sides must agree on a charset:

```java
BufferedReader reader = new BufferedReader(
    new InputStreamReader(
        process.getInputStream(),
        StandardCharsets.UTF_8
    )
);
```

If the subprocess uses encoding based on locale or environment configuration, configure encoding explicitly for that program or read bytes and decode according to the actual protocol. Do not use the JVM's default charset as an inter-process communication assumption.

## 17. Flush, EOF, and stdin Protocol

`flush()` pushes buffered data down the stream so the subprocess can receive it sooner. `close()` closes the subprocess's stdin and signals EOF:

```java
try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(
            process.getOutputStream(),
            StandardCharsets.UTF_8))) {
    writer.write("first request");
    writer.newLine();
    writer.flush();

    writer.write("second request");
    writer.newLine();
}
// close() phát EOF sau request cuối.
```

If the protocol requires multiple requests over the same process, do not close the stream after each request. Define clear delimiters, framing, responses, and termination conditions.

## 18. Checking Exit Code and Handling InterruptedException

After the process finishes, `waitFor()` returns the exit code. Typically 0 indicates success per program convention; specific meanings remain defined by the subprocess.

The exit code check below assumes stdout/stderr have already been drained concurrently or redirected away from pipes. Do not use `waitFor()` alone when the subprocess can still write substantial data into unread pipes.

```java
int exitCode = process.waitFor();
if (exitCode != 0) {
    throw new IOException("Child process failed: " + exitCode);
}
```

`waitFor()` can throw `InterruptedException`. If the current method cannot propagate the exception upward, restore the interrupt flag before handling or returning:

```java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for process", e);
}
```

Do not swallow interrupts silently. This is a cancellation or thread coordination signal from the calling layer.

## 19. Timeouts and Stopping a Process

In modern Java, you can wait with a timeout:

```java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

Timeout overloads and `destroyForcibly()` have existed since Java 8. If the application requires Java 5 compatibility, design timeouts using a custom mechanism; in modern applications, prefer standard timeout APIs.

Stopping the parent process does not necessarily stop all descendant processes it created. If a command creates a process tree, you need a process tree management policy appropriate for the operating system and Java version.

## 20. Limiting Memory When Collecting Output

Reading stdout/stderr into a `StringBuilder` is convenient for small output, yet can grow the heap unboundedly if the subprocess generates large logs or hits an infinite loop bug.

Safer options:

- Redirect to files with size limits and rotation policies.
- Read chunk by chunk and process or forward to a sink.
- Cap the number of bytes/characters kept in memory.
- Keep only the head/tail needed for diagnostics while recording that output was truncated.
- Set timeouts and resource limits for the subprocess.

Do not stop reading the pipe just because the capture buffer is full if the subprocess continues writing. When no more data needs to be kept, continue draining and discarding the excess or switch to another sink; stopping reads can fill the pipe and block the process.

## 21. Closing Streams and Lifecycle Management

Each pipe needs a clear owner. With default pipes:

- Close `getOutputStream()` once the parent finishes sending stdin.
- Read `getInputStream()` to EOF or actively cancel reading according to policy.
- Read `getErrorStream()` to EOF or merge/redirect it.
- Wait for the process to exit and check the exit code.
- Clean up executors, readers, files, and the process on error or timeout.

If using asynchronous reading tasks, do not close streams arbitrarily from another thread while a reader is active, unless that is a designed cancellation mechanism. Clearly establish who owns closing each stream to avoid partial reads, hung tasks, or resource leaks.

## 22. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Confusing direction of `getOutputStream()` | Writing data to wrong stream | This is the subprocess's stdin |
| Reading only stdout, ignoring stderr | stderr pipe fills and subprocess blocks | Drain concurrently or merge/redirect |
| Calling waitFor before reading pipes | Deadlock when output exceeds pipe capacity | Read output while process runs |
| Not closing stdin when child expects EOF | Subprocess waits forever for input | Flush data and close when done |
| Decoding with default charset | Garbled text or corrupted data | Agree on explicit charset |
| Capturing all output into StringBuilder | Heap can grow unboundedly | Cap capture or stream to sink |
| Merging stderr yet waiting for separate stderr reader data | Separate stderr stream has no output | Read merged stream from getInputStream |
| Swallowing InterruptedException | Thread loses cancellation signal | Restore interrupt flag or propagate exception |
| Retrying every non-zero exit code | Unsafe task repetition | Inspect exit code and command idempotency |
| Thinking destroy() always stops entire process tree | Descendant processes may keep running | Manage process tree per environment |

## 23. Hands-on Exercises

### Exercise 1: Identifying Stream Direction

**Question:** When parent Java writes to `process.getOutputStream()`, where do the bytes go?

**Answer:** The bytes go into the subprocess's stdin.

### Exercise 2: Avoiding Deadlock

A subprocess writes 10 MB to stdout and 10 MB to stderr. Parent Java only reads stdout and then calls waitFor.

**Question:** Why can the process hang?

**Answer:** The stderr pipe can fill up. The subprocess blocks when writing stderr and never exits; the parent waits for the process instead of reading stderr.

### Exercise 3: Sending EOF

A subprocess reads stdin until EOF before processing.

**Question:** After finishing sending input, what must parent Java do?

**Answer:** Flush buffered data and close `process.getOutputStream()` to signal EOF.

### Exercise 4: Merging Output

**Question:** When `redirectErrorStream(true)` is enabled, from which stream does parent Java read output?

**Answer:** Read stdout via `getInputStream()`; stderr has been merged into it.

### Exercise 5: Encoding

**Question:** Why can `new String(bytes)` decode subprocess output incorrectly?

**Answer:** That constructor uses the default charset. You must know the protocol's charset and specify it explicitly when decoding.

### Exercise 6: Large Output

**Question:** If only saving the first 1 MB of output, can you stop reading the pipe as soon as 1 MB is reached?

**Answer:** No, if the subprocess is still writing. Continue draining and discarding excess or switch to another sink to avoid filling the pipe.

## 24. Rules to Apply in Modern Java

1. Understand data direction properly: `getOutputStream()` sends to stdin; `getInputStream()` reads stdout; `getErrorStream()` reads stderr.
2. With default pipes, always have a plan to consume both stdout and stderr.
3. Read both streams concurrently if keeping them separate.
4. Use `redirectErrorStream(true)` when distinguishing the two channels is unnecessary.
5. Close stdin after finishing sending so the subprocess receives EOF.
6. Agree on charset and distinguish text from binary.
7. Do not call `waitFor()` before ensuring output pipes are drained.
8. Limit memory when capturing output; continue draining even after stopping saving.
9. Check exit codes, handle interrupts, and apply timeouts per application lifecycle.
10. Clean up streams, executors, and processes even on errors or cancellation.
11. Use separate command arguments and avoid concatenating commands into uncontrolled shell strings.
12. Choose pipes, file redirects, or inheritIO based on observability and interaction needs.

The three standard streams are the fundamental communication protocol between parent and child processes. By understanding stream directions, EOF, encoding, pipe capacity, and concurrent reading, Java applications can launch external tools without hanging, losing output, or consuming unbounded memory.

## API Reference Documentation

- [Process — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html)
- [ProcessBuilder — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html)
- [ProcessBuilder.Redirect — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html)
