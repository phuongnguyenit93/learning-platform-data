# Consuming stdout, stderr, and Avoiding Buffer Deadlocks

## Objectives

When running a child program with `ProcessBuilder`, Java provides streams for the parent program to send data to stdin and read data from stdout and stderr of the child process. If the two output streams are not consumed properly, the program can hang even while both processes are running.

The common cause is that **pipe buffers have a finite capacity**. When the child process writes more data than the buffer can hold while the parent program has not read it, the child process's write operation blocks. If the parent program is meanwhile waiting for the child process to exit, both sides wait on each other indefinitely.

The core solution is to start reading stdout and stderr concurrently immediately after the process is created, before waiting for the process to exit. If distinguishing the two streams is not required, you can merge them or redirect them directly to a file, terminal, or discard device.

## 1. The Three Streams of Process

When calling `ProcessBuilder.start()`, the `Process` object represents the child process. Stream methods are named from the parent program's perspective:

| Method | Data Accessed | Direction |
|---|---|---|
| `process.getOutputStream()` | Child process's stdin | Parent writes, child reads |
| `process.getInputStream()` | Child process's stdout | Child writes, parent reads |
| `process.getErrorStream()` | Child process's stderr | Child writes, parent reads |

The name `getInputStream()` is easy to misunderstand. It is an input stream for the parent program, yet the data comes from the child process's stdout.

With Java 17 or later, you can obtain readers with an explicit charset:

~~~java
BufferedReader stdout = process.inputReader(StandardCharsets.UTF_8);
BufferedReader stderr = process.errorReader(StandardCharsets.UTF_8);
~~~

`inputReader(Charset)` and `errorReader(Charset)` are the standard utilities available since Java 17. If you need to support Java 9 to Java 16 source levels, you can wrap the corresponding streams with `InputStreamReader` and `BufferedReader`:

~~~java
BufferedReader stdout = new BufferedReader(
        new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8)
);

BufferedReader stderr = new BufferedReader(
        new InputStreamReader(process.getErrorStream(), StandardCharsets.UTF_8)
);
~~~

Choose a charset matching the child program's protocol. Do not rely on the machine's default charset if data may contain non-ASCII characters. If stdout or stderr contains binary data, read using byte streams instead of decoding as text.

For each channel, choose one reading approach: the reader API or the byte stream. Do not read the same channel simultaneously via both `inputReader()` and `getInputStream()`, because both consume the same data source.

## 2. Why Do Pipe Buffers Cause Deadlocks?

When using `ProcessBuilder`'s default pipe mode, stdout and stderr are typically two separate pipes. Each pipe has a finite capacity managed by the operating system.

Suppose the parent program executes:

~~~java
Process process = new ProcessBuilder("some-command").start();
int exitCode = process.waitFor();

String stdout = new String(
        process.getInputStream().readAllBytes(),
        StandardCharsets.UTF_8
);
~~~

This snippet risks deadlocking. If the child process writes enough data to fill stdout or stderr, it must wait for the parent program to read some data. Meanwhile, the parent program is waiting for `waitFor()` to return; the child process cannot exit until it finishes writing.

### Deadlock When Reading Two Streams Sequentially

Another variant is reading stdout until EOF and only then reading stderr:

~~~java
String stdout = readAll(process.getInputStream());
String stderr = readAll(process.getErrorStream());
~~~

If the child process writes substantial stderr before closing stdout, the stderr pipe can fill up. The child process blocks writing stderr so it cannot proceed and close stdout; meanwhile, the parent program is waiting for stdout to finish so it never moves on to reading stderr.

### Correct Sequence

~~~text
ProcessBuilder.start()
        |
        v
Create two independent reader tasks
        |
        +------> Read stdout continuously
        |
        +------> Read stderr continuously
        |
        v
Close stdin if sending no data
        |
        v
waitFor(timeout)
        |
        v
Retrieve results of both reader tasks
        |
        v
Check exit code and process results
~~~

Both streams must be consumed concurrently. You can use two threads, two tasks in an `ExecutorService`, or an appropriate asynchronous mechanism. For a single child process, two independent reader tasks are easy to implement and test.

## 3. Reading stdout and stderr Concurrently with ExecutorService

Structure example:

~~~java
ExecutorService readers = Executors.newFixedThreadPool(2);

Future<String> stdoutFuture = readers.submit(
        () -> readAll(process.inputReader(StandardCharsets.UTF_8))
);

Future<String> stderrFuture = readers.submit(
        () -> readAll(process.errorReader(StandardCharsets.UTF_8))
);

process.getOutputStream().close();

int exitCode = process.waitFor();

String stdout = stdoutFuture.get();
String stderr = stderrFuture.get();

readers.shutdown();
~~~

Both reader tasks are submitted before calling `waitFor()`. While the main thread waits for the child process, the reader threads continuously drain data from the pipes so the child process does not block due to full buffers.

If the child program does not need input from stdin, close `process.getOutputStream()` to send EOF. Some child programs wait until stdin closes before finishing or exiting. If you need to send data, write and flush the required data, then close stdin once finished sending.

Do not call `get()` on the stdout `Future` before starting the stderr reader task. Both tasks must be launched independently before waiting for either stream to finish.

## 4. Merging stderr into stdout When Distinction Is Unneeded

If error logs and standard logs can be handled as a single combined stream, use:

~~~java
Process process = new ProcessBuilder(command)
        .redirectErrorStream(true)
        .start();

try (BufferedReader output =
        process.inputReader(StandardCharsets.UTF_8)) {
    String line;
    while ((line = output.readLine()) != null) {
        System.out.println(line);
    }
}

int exitCode = process.waitFor();
~~~

When `redirectErrorStream(true)` is enabled, stderr is merged into the child process's stdout. The parent program only needs to consume one stream via `getInputStream()` or `inputReader(...)`; `getErrorStream()` no longer provides separate stderr.

This reduces the number of reader tasks and avoids forgetting to consume one of the two pipes. In return, the parent program can no longer tell whether a line came from stdout or stderr. Observed ordering is the order data arrives on the merged stream, not an accurately timestamped log of each write call.

## 5. Redirecting Output Instead of Reading Pipes Manually

The parent program does not always need to keep output in memory.

### Writing stdout and stderr to Separate Files

~~~java
Process process = new ProcessBuilder(command)
        .redirectOutput(stdoutFile.toFile())
        .redirectError(stderrFile.toFile())
        .start();

int exitCode = process.waitFor();
~~~

The operating system writes data directly to the specified files. The parent program does not need to read the two pipes manually; it can read the files after the process finishes.

### Discarding Unneeded Output

Since Java 9, a stream can be redirected to `ProcessBuilder.Redirect.DISCARD`:

~~~java
Process process = new ProcessBuilder(command)
        .redirectOutput(ProcessBuilder.Redirect.DISCARD)
        .redirectError(ProcessBuilder.Redirect.DISCARD)
        .start();

int exitCode = process.waitFor();
~~~

Only use `DISCARD` when you are certain the output content is not needed for diagnostics or business processing.

### Letting the Child Process Use the Parent Program's Terminal

If you want the child program to display directly on the current terminal, you can use:

~~~java
Process process = new ProcessBuilder(command)
        .inheritIO()
        .start();

int exitCode = process.waitFor();
~~~

`inheritIO()` inherits stdin, stdout, and stderr from the parent process. When streams are inherited instead of piped to the parent program for reading, no separate reader tasks are needed for those streams.

## 6. Closing stdin and Handling Input Data

Deadlocks do not involve only output. A child process may wait for data on stdin while the parent program waits for the process to exit.

If the child program needs input:

~~~java
try (OutputStream childInput = process.getOutputStream()) {
    childInput.write("hello\n".getBytes(StandardCharsets.UTF_8));
    childInput.flush();
}
~~~

Close the stream after sending all data so the child process receives EOF. If there is no input, close it immediately:

~~~java
process.getOutputStream().close();
~~~

Do not close stdin before finishing sending the data the child program needs. If the input is large, an appropriate parallel writing and reading strategy is required to avoid both sides waiting on each other.

## 7. Timeout, Exit Code, and Cleanup

Do not wait indefinitely for a child process if the command is driven by external data or might hang.

Use the timeout overload:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroyForcibly();
    process.waitFor();
}
~~~

- `waitFor(timeout, unit)` returns `true` if the process exits within the allowed time.
- If time expires, `destroyForcibly()` requests termination of the process.
- Call `waitFor()` afterward to confirm the process has exited.
- Retrieve the exit code with `exitValue()` after the process has exited.

The exit code is usually 0 when the child program reports success; exact conventions depend on the program being run. Do not ignore stderr or treat every stderr output as a failure: many tools write progress or warnings to stderr while still returning exit code 0.

In production code, always clean up executors and streams in `finally` or `try-with-resources`. If a reader task fails early, handle the error and consider terminating the child process so it does not keep writing to a pipe no longer being consumed.

## 8. Complete Example: Concurrently Reading Large Amounts of Output

File `ProcessOutputDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class ProcessOutputDemo {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && "--child".equals(args[0])) {
            runChild();
            return;
        }

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        String javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java"
        ).toString();

        Process process = new ProcessBuilder(
                javaExecutable,
                "-cp",
                System.getProperty("java.class.path"),
                ProcessOutputDemo.class.getName(),
                "--child"
        ).start();

        ExecutorService readers = Executors.newFixedThreadPool(2);
        try {
            Future<String> stdoutFuture = readers.submit(
                    () -> readAll(process.inputReader(StandardCharsets.UTF_8))
            );
            Future<String> stderrFuture = readers.submit(
                    () -> readAll(process.errorReader(StandardCharsets.UTF_8))
            );

            // Child needs no input; send EOF so it does not wait on stdin.
            process.getOutputStream().close();

            if (!process.waitFor(30, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
                throw new IllegalStateException("Child process timed out");
            }

            int exitCode = process.exitValue();
            String stdout = stdoutFuture.get(10, TimeUnit.SECONDS);
            String stderr = stderrFuture.get(10, TimeUnit.SECONDS);

            System.out.println("exit code: " + exitCode);
            System.out.println("stdout lines: " + stdout.lines().count());
            System.out.println("stderr lines: " + stderr.lines().count());
            System.out.println("stdout last: "
                    + stdout.substring(stdout.lastIndexOf('\n') + 1));
            System.out.println("stderr last: "
                    + stderr.substring(stderr.lastIndexOf('\n') + 1));

            if (exitCode != 0) {
                throw new IllegalStateException("Child exited with " + exitCode);
            }
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
            }
            readers.shutdownNow();
        }
    }

    private static String readAll(BufferedReader reader) throws IOException {
        try (reader) {
            return reader.lines().collect(Collectors.joining("\n"));
        }
    }

    private static void runChild() {
        for (int i = 0; i < 20_000; i++) {
            System.out.println("out-" + i);
            System.err.println("err-" + i);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all ProcessOutputDemo.java
java ProcessOutputDemo
~~~

Standard output:

~~~text
exit code: 0
stdout lines: 20000
stderr lines: 20000
stdout last: out-19999
stderr last: err-19999
~~~

The child process writes 20,000 lines to each pipe. The parent program launches two parallel reader tasks before waiting for the process to exit, so both pipes are continuously consumed and the child process never blocks due to full buffers.

The example collects all output into `String`s for easy verification. For unbounded or very large output, do not keep everything in memory; process line by line, write to a file, or stream bytes directly to an appropriate destination.

## 9. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Calling `waitFor()` before reading output | Pipe can fill up; child process cannot exit | Start draining stdout and stderr before waiting |
| Reading all of stdout before reading stderr | stderr pipe can fill while parent waits for stdout EOF | Read both streams concurrently or merge them |
| Reading only stdout and ignoring stderr | stderr can still fill up and block the child process | Consume both or redirect stderr |
| Calling `Future.get()` sequentially before launching the other reader | One pipe may go unconsumed | Submit both tasks before waiting |
| Not closing stdin when sending no input | Child program may wait for EOF forever | Close `process.getOutputStream()` |
| Using the default charset | Vietnamese text or multi-byte characters may be decoded incorrectly | Specify the charset explicitly |
| Reading unbounded output entirely into a `String` | Can cause memory pressure or `OutOfMemoryError` | Process via streaming or redirect to a file |
| Using `redirectErrorStream(true)` while still waiting on separate stderr | The two streams have been merged | Read the single input stream |
| Waiting indefinitely on an untrusted process | Command may hang or wait for input | Use a timeout and process termination policy |
| Treating every stderr line as a failure | Many programs use stderr for warnings or progress | Evaluate both exit code and command contract |

## 10. Checklist When Running Child Processes

- Clearly determine whether the child program needs stdin.
- Start reading stdout and stderr right after start if keeping two separate pipes.
- Do not call `waitFor` before output-draining tasks are running.
- Close stdin after sending all data, or immediately if no input is needed.
- Choose among separate reading, merging stderr, redirecting to files, `DISCARD`, or `inheritIO` according to requirements.
- Specify a charset when handling text output.
- Use byte streams for binary output.
- Set a timeout for processes that may hang.
- Check the exit code and collect stderr for diagnostics.
- Clean up readers, executors, and the process along all execution paths.
- For large output, process incrementally instead of accumulating everything in memory.

To avoid deadlocks when using `Process`, the parent program must keep consuming every pipe to which the child process can write. Reading stdout and stderr concurrently, closing stdin at the right time, and setting wait time limits help child process execution remain stable across different environments.
