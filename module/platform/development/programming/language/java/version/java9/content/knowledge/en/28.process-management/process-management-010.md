# Creating Pipelines with ProcessBuilder.startPipeline

Since Java 9, `ProcessBuilder.startPipeline(List<ProcessBuilder>)` allows launching multiple operating system processes and connecting the standard output (stdout) of the preceding process to the standard input (stdin) of the next process. This forms a pipeline without having to manually create threads to copy data between each pair of processes.

A pipeline is useful when a task can be divided into independent programs: the first program produces data, middle programs filter or transform it, and the final program aggregates or stores results. Java manages the pipes connecting the processes; the application must still manage launch errors, stderr streams, exit codes, and the lifecycle of each process.

## 1. What Is a Process Pipeline?

A pipeline is a chain of processes with directional data connections:

```text
Process A stdout  ──pipe──>  Process B stdin
Process B stdout  ──pipe──>  Process C stdin
Process C stdout  ─────────>  Java application
```

Each process remains an independent program. The pipeline only connects standard streams so that the output of the previous process becomes the input data for the next process.

For example, in a shell this is often written as `producer | filter | consumer`. In Java, `ProcessBuilder.startPipeline` establishes a similar connection without running commands through a shell. Each `ProcessBuilder` describes an individual process, including its executable and arguments.

Two types of streams must be distinguished:

- `java.util.stream.Stream` is an in-JVM data processing API.
- `Process.getInputStream()`, `getOutputStream()`, and `getErrorStream()` are byte streams communicating between the JVM and a child process.

`startPipeline` belongs to the process management and OS I/O API, not the Stream API.

## 2. How to Call startPipeline

API signature:

```java
public static List<Process> startPipeline(
        List<ProcessBuilder> builders
) throws IOException
```

The `builders` list describes the processes in exact pipeline order. The method starts them and connects the stdout of each process (except the last) to the stdin of the following process.

Structure example:

```java
ProcessBuilder first = new ProcessBuilder("program-a", "--export");
ProcessBuilder second = new ProcessBuilder("program-b", "--normalize");
ProcessBuilder third = new ProcessBuilder("program-c", "--store");

List<Process> processes = ProcessBuilder.startPipeline(
        List.of(first, second, third)
);
```

The returned `List<Process>` corresponds in order to the input `List<ProcessBuilder>`. The first element is the first process in the pipeline; the last element is the final process in the pipeline. Use these `Process` objects to read the final output, monitor status, wait for completion, and stop processes when necessary.

`List.of` has been available since Java 9, the same version as `startPipeline`. If Java 8 compatibility is required, this API is unavailable; you must start processes manually and connect streams using another mechanism.

## 3. Connection Rules for stdin, stdout, and stderr

`startPipeline` sets up internal pipes automatically:

- The stdin of the first process is the input to the entire pipeline. The application can feed data to it via `processes.get(0).getOutputStream()` or configure an appropriate redirect.
- The stdout of the last process is the output of the entire pipeline. The application can read it via `processes.get(last).getInputStream()` or redirect it to a file/other destination.
- The stdout of intermediate processes is connected directly to the stdin of the next process.
- The stdin of intermediate processes is connected from the stdout of the preceding process.
- The stderr of each process is a separate stream. It does not automatically enter the stdout pipeline.

For a pipeline with more than two processes, Java manages the internal connections. The application does not read the stdout of an intermediate process as an independent output because that stdout is connected to the next process's stdin. Likewise, an intermediate process's stdin receives data from the preceding pipe.

### Valid Redirects

In a pipeline, the first process's stdin and the last process's stdout are the two outer ends. Redirects can be configured at these two ends. Internal stdin/stdout ends inside the pipeline must use internal pipes; configuring redirects that conflict with pipeline connections will be rejected with `IllegalArgumentException`.

Each process's stderr can be redirected independently, such as inheriting the JVM's stderr:

```java
ProcessBuilder builder = new ProcessBuilder(command)
        .redirectError(ProcessBuilder.Redirect.INHERIT);
```

If `redirectErrorStream(true)` is used, stderr is merged into that process's stdout. For an intermediate process in the pipeline, the merged error data will also flow into the next process's stdin. Only enable this option when the downstream program can process both normal data and error messages.

If you need to keep stderr separate for logging, redirect stderr to a file or leave it as a pipe and read `getErrorStream()` of each process. When leaving stderr in pipe mode, it must be read frequently enough; if the buffer fills up, the child process may block when writing errors.

## 4. Runnable Java Example: Producer Connected to Consumer

The following example launches two child JVMs. The `producer` process writes three UTF-8 lines to stdout. The `consumer` process reads its stdin, counts lines starting with `ERROR`, and writes the result to stdout. `startPipeline` connects the two processes without the application manually copying bytes between them.

The code uses the `Main` class itself as the child program with two run modes. Thus, only one file needs to be compiled.

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

public class Main {
    private static void writeLine(String value) throws IOException {
        System.out.write((value + "\n").getBytes(StandardCharsets.UTF_8));
        System.out.flush();
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("producer")) {
            writeLine("INFO starting");
            writeLine("ERROR disk unavailable");
            writeLine("INFO finished");
            return;
        }

        if (args.length == 1 && args[0].equals("consumer")) {
            long errors;
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
                errors = reader.lines()
                        .filter(line -> line.startsWith("ERROR"))
                        .count();
            }
            writeLine("Error lines: " + errors);
            return;
        }

        String java = Path.of(
                System.getProperty("java.home"),
                "bin",
                System.getProperty("os.name").toLowerCase().contains("win")
                        ? "java.exe" : "java"
        ).toString();

        String classPath = System.getProperty("java.class.path");

        ProcessBuilder producer = new ProcessBuilder(
                java, "-cp", classPath, Main.class.getName(), "producer"
        ).redirectError(ProcessBuilder.Redirect.INHERIT);

        ProcessBuilder consumer = new ProcessBuilder(
                java, "-cp", classPath, Main.class.getName(), "consumer"
        ).redirectError(ProcessBuilder.Redirect.INHERIT);

        List<Process> processes = ProcessBuilder.startPipeline(
                List.of(producer, consumer)
        );

        try {
            Process last = processes.get(processes.size() - 1);
            String output;
            try (InputStream stream = last.getInputStream()) {
                output = new String(stream.readAllBytes(), StandardCharsets.UTF_8);
            }

            for (int i = 0; i < processes.size(); i++) {
                Process process = processes.get(i);
                if (!process.waitFor(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Process " + i + " timed out");
                }
                if (process.exitValue() != 0) {
                    throw new IllegalStateException(
                            "Process " + i + " exited with " + process.exitValue()
                    );
                }
            }

            writeLine("Pipeline output: " + output.strip());
            writeLine("Processes completed: " + processes.size());
        } catch (IOException | InterruptedException | RuntimeException exception) {
            processes.forEach(Process::destroyForcibly);
            if (exception instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw exception;
        }
    }
}
```

Save the code as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 Main.java
java Main
```

Stdout output:

```text
Pipeline output: Error lines: 1
Processes completed: 2
```

Explanation:

1. When the JVM runs `Main` with the `producer` argument, the program simply writes data to stdout and exits. This process's stdout is connected to `consumer`'s stdin.
2. `consumer` mode reads stdin until EOF. When the producer exits and closes the write end of the pipe, the consumer receives EOF and finishes counting.
3. The parent JVM only reads stdout of the last process in the `processes` list. Intermediate output has been transferred directly through the pipe.
4. The example redirects both processes' stderr to the parent JVM's stderr, so error logs do not mix into the data the consumer is filtering.
5. The program checks the exit code of every process. The pipeline is considered successful only when every process exits with code 0.
6. If reading output, waiting for processes, or processing results fails, the `catch` block requests stopping the remaining processes. When interrupted, the program restores the interrupt flag before propagating the error upward.

This example intentionally uses the current Java executable and separate arguments so it runs on Windows, Linux, or macOS without depending on shell commands like `grep`, `findstr`, or terminal pipe syntax.

## 5. Building ProcessBuilder Safely

Each `ProcessBuilder` describes an independent command. Pass the executable and each argument as separate elements:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/tool",
        "--input",
        inputFile.toString(),
        "--mode",
        "strict"
);
```

Do not concatenate the entire command into a single string and assume Java will parse spaces, quotes, or pipe characters automatically. `ProcessBuilder` does not run a shell automatically; a shell is only run if you explicitly choose a shell as the executable and pass a script to it.

Useful properties:

- `directory(File)` sets the child process's working directory. If unconfigured, the process normally inherits the JVM's current working directory.
- `environment()` returns an environment map editable before starting. Set only necessary environment variables and avoid unintentionally overriding system configuration.
- `redirectInput`, `redirectOutput`, and `redirectError` choose the source/destination for standard streams where redirects are permitted.
- `redirectErrorStream(true)` merges stderr into the same process's stdout.
- `command()` allows viewing or modifying the executable and argument list before launching.

Example of setting working directory and environment variables:

```java
ProcessBuilder builder = new ProcessBuilder(
        executable,
        "--config",
        "app.conf"
);

builder.directory(workingDirectory.toFile());
builder.environment().put("APP_MODE", "batch");
```

Verify that the executable exists and has execution permission in the deployment environment. Absolute paths reduce dependence on `PATH`; if using short executable names, lookup results depend on the operating system environment.

## 6. Tracking Processes and Exit Codes

`startPipeline` returns one `Process` per builder. There is no composite exit code representing the entire pipeline. Each process can succeed or fail independently.

Commonly used methods:

| API | Role |
|---|---|
| `waitFor()` | Waits for the process to exit and returns the exit code |
| `waitFor(timeout, unit)` | Waits up to the specified time; returns `false` if time expires before the process exits |
| `exitValue()` | Gets the exit code if the process has exited; otherwise throws `IllegalThreadStateException` |
| `isAlive()` | Checks whether the process is still running |
| `destroy()` | Requests process termination |
| `destroyForcibly()` | Requests forcible termination |
| `onExit()` | Returns `CompletableFuture<Process>` that completes when the process exits |

Always check every process, not only the last process. The consumer can return code 0 even if the producer failed after sending partial data; or the producer can succeed while the consumer fails when saving results.

A commonly used business rule is:

```java
boolean success = processes.stream()
        .allMatch(process -> !process.isAlive() && process.exitValue() == 0);
```

This snippet checks status only after waiting for all processes to finish. Do not call `exitValue()` on a process that is still running.

## 7. Avoiding Deadlocks When Reading Output and Error

Each pipe has a finite buffer. If a child process writes more data than the buffer while the parent JVM does not read, the child process can block on write. If that process blocks the downstream pipeline, the entire pipeline can stall.

Some principles:

- Read stdout of the final process while the pipeline is running, or redirect it to a file if the output is large.
- If stderr is a pipe, read each process's stderr in parallel with reading stdout. Do not wait for the pipeline to finish before reading a stderr stream whose buffer may already be full.
- If stderr analysis is not needed, redirect it to a file or `Redirect.INHERIT`.
- Do not merge stderr into stdout unless the next process can accept log data as input data.
- Avoid calling `waitFor()` on every process before reading outputs that can fill buffers.

The example above uses inherited stderr and the final output is only one line, so `readAllBytes()` is appropriate. For large or unbounded output, process via streaming buffers in a thread/virtual thread or redirect to a file instead of keeping all content in heap memory.

## 8. EOF, Closing Pipes, and Data Streams

A process reading stdin usually keeps waiting until it receives EOF or encounters an error. EOF on a pipe occurs when all corresponding writers have closed. When the preceding process exits normally, the operating system closes its stdout and the following process can read through to EOF.

If the parent JVM writes data to the first process's stdin via `processes.get(0).getOutputStream()`, close that stream once all data has been sent so the first process receives EOF:

```java
try (OutputStream input = processes.get(0).getOutputStream()) {
    input.write(payload);
}
// close() signals that the parent JVM is sending no more data to the first process's stdin.
```

Do not accidentally close intermediate streams: stdout/stdin connections between processes are managed by `startPipeline`. Closing the first process's input or the last process's output is the application's decision; internal connectors belong to the pipeline.

If the downstream program needs to process data line by line, both sides' protocol must agree on encoding, delimiters, framing, and termination rules. A pipe transmits bytes; it does not inherently understand UTF-8 strings, text lines, or JSON structures.

## 9. Errors at Launch and Errors While the Pipeline Is Running

There are two distinct error phases.

**Errors at launch**

`startPipeline` can throw `IOException` if a process cannot be created, for example if an executable does not exist or the operating system refuses to launch it. If an error occurs after some processes have already started, the already-created processes are forcibly destroyed to avoid leaving a partial pipeline running in the background.

Invalid redirect configurations can result in `IllegalArgumentException`; a null list or null element can result in `NullPointerException`. Validate builder configurations before starting so errors are easy to diagnose.

**Errors after the pipeline is running**

Once the method has returned the `List<Process>`, runtime errors in a program are typically indicated through a non-zero exit code, stderr, or the pipe closing. `startPipeline` does not automatically convert non-zero exit codes into Java exceptions, nor does it automatically roll back data already processed by the programs.

The application needs to:

1. Read stderr or logs of each process for diagnostic information.
2. Wait for and check the exit code of every process.
3. When one step fails, decide whether to stop the remaining processes or let them finish naturally.
4. Close streams owned by the application.
5. Determine whether the output is complete data before publishing it to the next business step.

Do not assume that the last process returning code 0 means all preceding processes succeeded. Also do not assume no data was transferred just because a process returned an error code; the process may have written partial output before failing.

## 10. Timeouts and Stopping a Pipeline

A process can hang due to waiting for input, internal deadlock, or an unresponsive child program. Use `waitFor(timeout, unit)` to set a waiting limit:

```java
if (!process.waitFor(30, TimeUnit.SECONDS)) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

With a pipeline, a timeout policy must apply across the entire group of processes. When one process fails or times out, the remaining processes may be waiting for data from it. Stop them in an appropriate order and policy; then wait for them to exit to reclaim resources.

If a thread waiting in `waitFor()` is interrupted, `InterruptedException` is thrown. Restore the interrupt flag when propagating the error to the caller and perform cleanup of processes owned by the application.

`destroy()` is a normal termination request; the process may not stop immediately. `destroyForcibly()` requests forcible termination, yet it does not roll back files or data already written beforehand.

## 11. When Should You Use startPipeline?

Use `startPipeline` when:

- Multiple independent executables are already designed to exchange data via stdin/stdout.
- Data can flow sequentially through pipes without the application needing to hold all intermediate results in memory.
- Operating system tools need to be combined with a Java application.
- Each step can be monitored individually via `Process`, stderr, and exit code.

Consider alternatives when:

- The steps are purely in-JVM data processing: Java collections, the Stream API, or an internal processing pipeline is usually simpler.
- Complex bidirectional exchange protocols between multiple processes are needed: sockets or dedicated IPC may be easier to control.
- Checkpointing, per-record retries, or exactly-once guarantees are required: plain pipes do not provide those guarantees.
- Processes need to transfer structured binary data: define explicit framing, length prefixes, versioning, and encoding.

## 12. Common Mistakes

- **Assuming `startPipeline` runs shell commands:** the method launches an executable per builder; the `|` character does not create a pipe without a shell.
- **Checking only the last process:** you must check the exit code of every process in the pipeline.
- **Not reading the final stdout or stderr:** full buffers can cause child processes to block.
- **Merging stderr into stdout indiscriminately:** error logs can be passed as input data to the next process.
- **Redirecting stdin/stdout on intermediate processes:** intermediate pipeline connectors must be reserved for internal pipes.
- **Waiting on processes before reading large outputs:** can deadlock when pipe buffers fill up.
- **Not closing the first process's stdin:** a process reading stdin may wait for EOF indefinitely.
- **Retrying the entire pipeline after an error:** partial data may already have been processed; design idempotency or checkpointing at the application layer.
- **Ignoring timeouts and cleanup:** live processes can retain resources or continue mutating data after the parent JVM has reported an error.

## 13. Pre-Run Pipeline Checklist

- Is the builder list in the correct producer → transformer → consumer order?
- Are each executable, its arguments, working directory, and environment variables clearly specified?
- Are stdin/stdout redirects placed only at the outer ends of the pipeline?
- Is stderr separated, inherited, or merged into stdout as needed?
- Does the parent JVM read output and error fast enough to prevent pipe buffers from filling?
- Are the exit codes of all processes checked?
- Is there a timeout and a stop/cleanup strategy when a step fails?
- Does the data protocol specify encoding, framing, EOF, and partial-data handling?
- Is there a mechanism to avoid duplicate processing when retrying after an error?

`ProcessBuilder.startPipeline` from Java 9 helps connect multiple processes via stdin/stdout using pipes established by Java. The API returns each `Process` so the application controls the lifecycle and outcome of every step. A reliable pipeline must manage stdout, stderr, EOF, timeouts, exit codes, and partially transferred data; pipe connection itself does not replace application-level error policies and data integrity.
