# ProcessBuilder and Subprocess Creation Model

## 1. ProcessBuilder Solves Running External Programs

A Java application sometimes needs to invoke an operating system program to perform a specific task: running a command-line tool, calling a compiler, converting files, executing an administrative utility, or coordinating with another process. `ProcessBuilder` provides a standard API for configuring and launching a subprocess.

`ProcessBuilder` was introduced in Java 5. It accepts a command along with its arguments, allows setting the working directory, adjusting the environment, choosing how to merge the error stream, and launching via `start()`. The result is a `Process` object for the application to communicate with the subprocess, read output, send input, wait for completion, and retrieve the exit code.

This lesson belongs to the **ProcessBuilder** chapter of the **JAVA_VERSION_JAVA5** module. The content places ProcessBuilder in the context of modern Java development, focusing on the boundary between parent and child processes, command arguments, environment, working directory, managing the three streams, deadlocks caused by not reading output, timeouts, resource cleanup, and APIs added in later Java versions.

## 2. ProcessBuilder, Process, and the Operating System

The two classes have different roles:

- `ProcessBuilder` describes how to create a process: which program, which arguments, which directory, which environment, and how to redirect streams.
- `Process` represents the running process: providing input/output streams, waiting for completion, reading the exit code, and requesting process termination.

Basic workflow:

~~~text
Ứng dụng Java (process cha)
        |
        | cấu hình ProcessBuilder
        v
    ProcessBuilder
        |
        | start()
        v
Tiến trình con của hệ điều hành
        |
        +---- stdin  <---- Process.getOutputStream()
        |
        +---- stdout ----> Process.getInputStream()
        |
        +---- stderr ----> Process.getErrorStream()
~~~

The stream names are defined from the perspective of the parent process:

| API on Process | Meaning for the subprocess |
|---|---|
| `getOutputStream()` | Parent writes to the child's stdin |
| `getInputStream()` | Parent reads the child's stdout |
| `getErrorStream()` | Parent reads the child's stderr |

This is an easy point to confuse: `Process.getOutputStream()` is the stream the parent uses to send data to the subprocess, not the child's stdout.

The subprocess runs independently according to the operating system's mechanism. Creating a process has higher overhead than a normal method call and can fail because the executable does not exist, permissions are lacking, resources are exhausted, or the environment does not meet requirements.

## 3. Creating a ProcessBuilder from a Command and Argument List

Basic creation:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);
~~~

The first element is the executable; subsequent elements are separate arguments. A list can be passed:

~~~java
List<String> command = new ArrayList<String>();
command.add("git");
command.add("status");
command.add("--short");

ProcessBuilder builder = new ProcessBuilder(command);
~~~

Or reconfigure the command:

~~~java
builder.command("git", "log", "-5", "--oneline");
~~~

Each element in the list is an argument. For example:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "tool",
    "--input",
    "report final.csv"
);
~~~

`report final.csv` is a single argument containing a space. There is no need to wrap it in quotes; quotes are only syntax for some shells and, if placed into the list, they can become literal characters of the argument.

Do not concatenate the entire command into a single string and rely on shell word-splitting rules. An argument list keeps argument boundaries clear and avoids many escaping bugs.

## 4. ProcessBuilder Does Not Automatically Run Through a Shell

`ProcessBuilder` launches the executable directly according to the platform's mechanism. It does not automatically interpret shell symbols such as:

- Pipe `|`.
- Redirect `>` or `2>`.
- Wildcard `*`.
- Environment variables in shell syntax.
- Command chaining such as `&&` or `;`.

The following example does not create a shell pipeline:

~~~java
new ProcessBuilder("tool-a", "|", "tool-b");
~~~

It asks to run the program `tool-a` with two subsequent arguments `|` and `tool-b`.

If shell features are truly needed, you must invoke the shell as a separate executable and pass the script according to that shell's syntax. This approach is operating-system dependent and requires strict control over input data. Do not concatenate user-supplied data directly into a shell script.

In most cases, invoke the required executable directly and pass each argument. If a pipeline between two processes is needed, you can connect the streams yourself or use the pipeline API in newer Java versions.

## 5. Handling Arguments with Spaces and Paths

An argument can contain spaces, slashes, or Unicode characters. Place the entire value in a separate element:

~~~java
String inputFile = "data/report final.csv";

ProcessBuilder builder = new ProcessBuilder(
    "converter",
    "--input",
    inputFile,
    "--format",
    "json"
);
~~~

Do not manually add quotes around `inputFile`. For an executable path containing spaces, also pass the path as a separate element:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "C:/Program Files/Tools/converter.exe",
    "--version"
);
~~~

Paths and how executables are located depend on the platform. If the executable is not in PATH, use a path determined by application configuration. On Windows, the executable name may have an extension; on Unix-like systems, the file needs execute permission.

Argument boundaries do not replace business validation. An invoked program may interpret an argument starting with a hyphen as an option. If passing a user-selected filename, validate the path and use an option-termination delimiter like `--` if the executable itself supports it.

## 6. Configuring the Working Directory with directory()

By default, the subprocess inherits the current working directory of the Java process. You can set the working directory using `directory(File)`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "git",
    "status",
    "--short"
);

builder.directory(new File("/workspace/project"));
Process process = builder.start();
~~~

Relative paths are resolved by the subprocess relative to its working directory. This affects:

- Input and output file paths.
- Configuration files looked up relatively.
- Repository manipulation commands.
- Programs that use the current working directory to locate resources.

You can read back the configured directory using `builder.directory()`. If the value is null, the process uses the default working directory of the parent process according to the execution environment.

Use absolute paths when data locations must be explicit. Check that the directory exists and is accessible before running if the task depends on it.

## 7. Subprocess Environment

`builder.environment()` returns a Map containing the environment variables supplied to the subprocess. Initially, the map is typically initialized from the environment of the Java process:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "tool",
    "--check"
);

Map<String, String> environment = builder.environment();
environment.put("APP_MODE", "production");
environment.put("LOG_LEVEL", "info");
~~~

Only override or add necessary variables. Do not call `clear()` if the subprocess still needs PATH, HOME, SystemRoot, or other platform variables.

You can remove a specific variable:

~~~java
builder.environment().remove("UNWANTED_OPTION");
~~~

Whether environment variable names are case-sensitive depends on the platform. Windows typically handles variable names case-insensitively, whereas Unix-like systems are typically case-sensitive.

Do not pass secrets such as passwords or tokens on the command line if a safer option exists: arguments can appear in process listings, logs, or monitoring tools. Environment variables can also be observed by subprocesses or diagnostic tools; choose the secret-passing channel based on the system's threat model.

## 8. Launching with start()

`start()` requests the operating system to create the process and returns a `Process`:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);

Process process = builder.start();
~~~

Common errors:

- `IOException` if the executable cannot be launched, cannot be found, or an I/O error occurs when creating the process.
- `SecurityException` if the runtime/system security policy denies the action.
- `NullPointerException` or `IllegalArgumentException` if the command or configuration is invalid according to the API contract.

`start()` does not mean the subprocess has finished running. It only creates the process and returns a handle for the parent to manage. The subprocess may finish very quickly, continue running for a long time, wait for input, or fail while processing the task.

A ProcessBuilder can be configured and then used to call `start()` multiple times. Each call creates a new process with the current configuration. Do not modify the same builder concurrently from multiple threads; create a separate builder for each task or synchronize configuration changes.

## 9. Reading stdout and stderr

After starting, the parent can read output:

~~~java
Process process = new ProcessBuilder(
    "java",
    "-version"
).start();

BufferedReader stdout = new BufferedReader(
    new InputStreamReader(process.getInputStream())
);

String line;
while ((line = stdout.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
System.out.println("exit=" + exitCode);
~~~

This simple example only reads stdout. Many programs write diagnostic information to stderr; if unread, the application may miss error messages.

To read the two streams separately, both must be consumed while the process is running. You should not read all of stdout and only then read stderr or vice versa if the process may write large amounts of data to both streams. Operating system pipe buffers are limited; if one pipe fills up, the subprocess can block when writing.

## 10. Merging stderr into stdout with redirectErrorStream

If you do not need to distinguish normal output from error output, you can merge the two streams:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java",
    "-version"
);

builder.redirectErrorStream(true);

Process process = builder.start();

BufferedReader output = new BufferedReader(
    new InputStreamReader(process.getInputStream())
);

String line;
while ((line = output.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
~~~

`redirectErrorStream(true)` has existed since Java 5. When enabled, stderr data is merged into the subprocess's stdout, and the parent reads both together via `process.getInputStream()`.

This approach is simple when logs need to be collected into a single stream. However, the application can no longer distinguish which line came from stdout and which came from stderr. If you need to classify errors or handle the two streams differently, read both concurrently instead of merging.

Do not read `getErrorStream()` separately expecting to receive the merged stderr data; when merge mode is enabled, data must be read through the Process's input stream.

## 11. Why Must Output Be Read Concurrently?

Each process typically has separate pipes for stdout and stderr. If the subprocess writes a lot of data to a pipe that the parent does not read, the pipe can fill up. When that happens:

1. The subprocess blocks on its write operation.
2. The parent process is waiting on another stream or waiting for the process to finish.
3. Neither side can proceed, leading to a deadlock.

Common anti-pattern:

~~~java
String stdout = readAll(process.getInputStream());
int exitCode = process.waitFor();
String stderr = readAll(process.getErrorStream());
~~~

If stderr fills up while the parent is reading stdout, the subprocess can block and never close stdout.

Solutions:

- Merge stderr into stdout if distinguishing them is unnecessary.
- Read stdout and stderr on two separate threads.
- Redirect output to files if the API and platform support it.
- Use an executor to manage the two stream-reading tasks.
- Limit the amount of data stored in memory or stream it progressively to a sink.

Do not wait for `waitFor()` before starting to consume output when the process can produce significant data. Readers must be active while the child is running.

## 12. Example of Reading Two Streams Concurrently Using ExecutorService

The example below uses a Callable for each stream. This is an approach that can be implemented starting from Java 5:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.concurrent.Callable;

final class StreamCollector implements Callable<String> {
    private final InputStream input;

    StreamCollector(InputStream input) {
        this.input = input;
    }

    public String call() throws IOException {
        BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, "UTF-8")
        );

        try {
            StringBuilder result = new StringBuilder();
            String line;

            while ((line = reader.readLine()) != null) {
                result.append(line).append('\n');
            }

            return result.toString();
        } finally {
            reader.close();
        }
    }
}
~~~

Launching two collectors (code resides in a method declaring the appropriate exceptions):

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService readers = Executors.newFixedThreadPool(2);

Process process = new ProcessBuilder(
    "tool",
    "--verbose"
).start();

Future<String> stdout = readers.submit(
    new StreamCollector(process.getInputStream())
);

Future<String> stderr = readers.submit(
    new StreamCollector(process.getErrorStream())
);

// Nếu chương trình con không cần input, gửi EOF cho stdin.
process.getOutputStream().close();

int exitCode = process.waitFor();

String out = stdout.get();
String err = stderr.get();

readers.shutdown();

System.out.println("exit=" + exitCode);
System.out.println("stdout=" + out);
System.out.println("stderr=" + err);
~~~

Both collectors start reading right after the process is created. The parent process can wait for the process to finish and then retrieve the Future results, because the readers run independently and consume the pipes.

The example illustrates the mechanism. In production code, you must handle `InterruptedException`, `ExecutionException`, close streams in `finally`, stop the process when the task is cancelled, and limit output size. Do not accumulate unbounded stdout/stderr in a StringBuilder if the subprocess can generate large amounts of data; write in chunks to a file, log sink, or bounded processor.

## 13. Sending Data to the Subprocess's stdin

`process.getOutputStream()` is where the parent writes data that the subprocess reads from stdin:

~~~java
Process process = new ProcessBuilder(
    "sort"
).start();

OutputStream childInput = process.getOutputStream();

childInput.write("banana\napple\n".getBytes("UTF-8"));
childInput.flush();
childInput.close();

BufferedReader result = new BufferedReader(
    new InputStreamReader(process.getInputStream(), "UTF-8")
);

String line;
while ((line = result.readLine()) != null) {
    System.out.println(line);
}

int exitCode = process.waitFor();
~~~

Closing the stdin stream signals to the subprocess that the parent has finished sending input (EOF). If the stream is kept open, the subprocess may continue waiting for more data and never terminate.

If the input protocol requires multiple messages or two-way interaction, do not close the stream immediately; design clear framing, flushing, and termination conditions. At the same time, stdout/stderr must still be read while sending data to avoid pipe saturation.

The example calling `sort` is platform-dependent. In real applications, choose an executable available in the deployment environment and determine the encoding that the program expects.

## 14. Waiting for the Process and Reading the Exit Code

`Process.waitFor()` blocks the current thread until the process terminates and returns the exit code:

~~~java
Process process = new ProcessBuilder(
    "tool",
    "--check"
).start();

int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("Thành công");
} else {
    System.err.println("Tiến trình thất bại: " + exitCode);
}
~~~

Code 0 is commonly used to indicate success, but the specific meaning of exit codes is defined by the subprocess. Read the executable's documentation rather than assuming every program uses the same error code table.

`exitValue()` retrieves the exit code if the process has terminated. If the process is still running, the method throws `IllegalThreadStateException`:

~~~java
// Chỉ gọi sau khi đã biết process kết thúc.
int exitCode = process.exitValue();
~~~

In real code, you can use `waitFor()` to wait before calling `exitValue()`, or handle status according to the API available in the target Java version.

Do not call waitFor on a UI thread or request-serving thread if the task may take a long time and stall processing. You can submit process execution work to a dedicated executor and apply a timeout according to application policy.

## 15. Timeout and Process Termination

In Java 5, `Process.waitFor()` has no overload accepting a timeout. If a time limit is needed on Java 5, the application must implement its own watchdog or run the wait operation in a separate thread and manage process termination carefully.

Java 8 added:

- `Process.waitFor(long, TimeUnit)`: waits up to a specified duration and returns a boolean indicating whether the process has exited.
- `Process.isAlive()`: checks whether the process is still running.
- `Process.destroyForcibly()`: requests forcible termination.

Java 8+ example:

~~~java
import java.util.concurrent.TimeUnit;

Process process = new ProcessBuilder("long-task").start();

boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}
~~~

`destroy()` requests stopping the process according to platform capabilities; it does not guarantee the process stops immediately. `destroyForcibly()` requests forcible termination, but waiting or checking status is still needed if the application must confirm the process has terminated.

The process timeout does not automatically limit the time to read output, initialize the executable, or perform cleanup. You must clearly define the overall task timeout and how to handle timeouts.

## 16. Stopping a Process and Lifecycle Management

Java 5 provides `destroy()` to request terminating a process when a task needs to be cancelled:

~~~java
Process process = builder.start();

try {
    // đọc/ghi stream và chờ tiến trình hoàn tất bình thường
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

You should not call destroy immediately upon task success before reading all output or obtaining the exit code, because data remaining in pipes may be lost. Verify the process has completed normally first; only use destroy when cancellation or policy-based cleanup is needed.

A good management workflow typically consists of:

1. Creating the process.
2. Starting to consume stdout/stderr.
3. Sending stdin if needed and closing it once sent.
4. Waiting for the process within an appropriate time limit.
5. Reading stream results and exit code.
6. If timed out or cancelled, requesting the process to stop.
7. Closing streams and releasing executors/readers.

Do not leave subprocesses running unintentionally in the background when the parent request has failed. If the subprocess spawns additional child processes, stopping the parent process may not stop the entire process tree on all platforms.

## 17. File Redirect and inheritIO in Java 7+

Java 7 added `ProcessBuilder` redirect APIs via `ProcessBuilder.Redirect`:

- `redirectInput(File)` reads the process's stdin from a file.
- `redirectOutput(File)` writes stdout to a file.
- `redirectError(File)` writes stderr to a file.
- `inheritIO()` lets the process share the standard streams of the Java process.

Example:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "compiler",
    "--version"
);

builder.redirectOutput(new File("compiler-output.txt"));
builder.redirectError(new File("compiler-error.txt"));

Process process = builder.start();
int exitCode = process.waitFor();
~~~

When redirecting stdout/stderr to files, the parent does not need to manually read those redirected streams. However, stdin and the exit code still need to be considered.

`inheritIO()` is suitable for command-line tools that should display directly on the parent application's console:

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--interactive");
builder.inheritIO();

Process process = builder.start();
int exitCode = process.waitFor();
~~~

The redirect and inheritIO APIs belong to Java 7+, not Java 5. When code must run on Java 5, use the Process streams and read/write manually as in the previous sections.

## 18. ProcessHandle in Java 9+

Java 9 added `ProcessHandle` to query process information and interact with processes using a more modern model. From a created Process:

~~~java
Process process = new ProcessBuilder("tool").start();

ProcessHandle handle = process.toHandle();

System.out.println(handle.pid());
System.out.println(handle.isAlive());
~~~

`ProcessHandle` can provide the PID, process information, and child process relationships. This API is useful when monitoring processes or working with a process tree.

Do not assume a PID is a persistent identifier across machine reboots or suitable to store as a long-term business key. A PID can be reused after a process terminates.

`ProcessHandle` and `Process.toHandle()` require Java 9+. They complement observability and management, rather than replacing reading stdout/stderr, checking exit codes, or the application's cleanup workflow.

## 19. Safety When Invoking External Programs

Running an external executable expands the application's trust boundary. You must control:

- **Executable:** use a configured and controlled path or program name; avoid letting untrusted data decide which program will run.
- **Arguments:** pass each argument separately via a list; validate values against the executable's contract.
- **Shell:** do not concatenate user input into a shell script. ProcessBuilder does not inherently require a shell for normal commands.
- **Environment:** pass only necessary variables, and do not inadvertently expose tokens or credentials.
- **Working directory:** set an explicit working directory and restrict the process's access permissions.
- **Output:** limit the size of data held in memory; do not log unboundedly or expose secrets.
- **Timeout:** limit execution time and define behavior when a process hangs.
- **OS permissions:** run with the minimum required account and privileges.

An argument list reduces the risk of command-splitting bugs and shell injection, but does not automatically prevent every form of argument injection. For example, if a user value starts with `--delete-all`, the executable might interpret it as an option. Validate input, use an option separator if the program supports it, and do not grant broader permissions than needed.

## 20. Error Handling and Structured Cleanup

Situations requiring specific handling:

| Situation | Symptom | Handling approach |
|---|---|---|
| Cannot launch | `IOException` from `start()` | Check executable, permissions, and environment |
| Process exits with error | Exit code differs from success convention | Read stderr and exit code documentation |
| Large output | Pipe fills up or memory grows continuously | Read concurrently, stream, or redirect |
| Process waits for stdin | `waitFor()` does not finish | Send data and close stdin when done |
| Process runs too long | Does not finish within deadline | Apply timeout, destroy, and cleanup |
| Thread interrupted | `InterruptedException` | Stop/cleanup process appropriately and restore interrupt |
| Reader error | `IOException` or `ExecutionException` | Record error, stop process if unable to continue |

When catching `InterruptedException`, do not swallow the interrupt signal:

~~~java
try {
    int exitCode = process.waitFor();
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    throw e;
}
~~~

The example above demonstrates the principle of restoring the interrupt. In complete code, you need to close streams and shut down executors in `finally`, while avoiding blocking cleanup indefinitely.

Use try-with-resources for readers/writers in Java 7+ when appropriate. For Java 5, close resources in finally. Clearly define which component owns a stream to avoid double-closing or closing before the consumer finishes.

## 21. Practical Example: Running a Tool and Collecting Results

The following example uses Java 5 APIs, merging stderr into stdout so only one reader is needed:

~~~java
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;

public final class ProcessBuilderExample {

    public static int runVersionCommand(File workingDirectory)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(
            "java",
            "-version"
        );

        builder.directory(workingDirectory);
        builder.redirectErrorStream(true);

        Process process = builder.start();

        BufferedReader reader = new BufferedReader(
            new InputStreamReader(
                process.getInputStream(),
                "UTF-8"
            )
        );

        try {
            String line;

            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }

            return process.waitFor();
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            reader.close();
        }
    }

    public static void main(String[] args) throws Exception {
        int exitCode = runVersionCommand(new File("."));

        if (exitCode != 0) {
            throw new IllegalStateException(
                "Lệnh java -version thất bại: " + exitCode
            );
        }
    }
}
~~~

The example illustrates configuring the directory, merging streams, reading output, and obtaining the exit code. The `java` command must be in the runtime environment's PATH. In a real system, use a configured executable path, determine the charset used by the subprocess, and add a timeout.

For programs that generate large output or have separate stdout/stderr, use two readers running concurrently as in section 12. If the task requires an execution deadline, use the timeout API from Java 8+ or a watchdog mechanism suitable for the target version.

## 22. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Concatenating a command into one string with quotes | Arguments split wrongly or quotes become literal data | Pass each argument separately |
| Thinking ProcessBuilder automatically runs a shell | Pipes/redirects/wildcards are not interpreted | Call executable directly or explicit shell when truly needed |
| Reading stdout completely before reading stderr | stderr pipe fills up, process blocks | Read concurrently or merge streams |
| Waiting for waitFor before reading output | Process may hang due to full pipe | Start readers before waiting |
| Forgetting to close stdin | Child continues waiting for input and does not exit | Close getOutputStream when done sending |
| Not reading exit code | Command failure goes unnoticed | Check exit code according to contract |
| Holding entire output unboundedly | Memory growth or OutOfMemoryError | Limit, stream to file or sink |
| Not setting working directory | Relative files searched in wrong location | Call directory(File) |
| Using default charset to read output | Corrupted characters across environments | Choose charset according to contract |
| Calling destroy before collecting results | Output lost or task incomplete | Only cancel on timeout/cancel |
| Not handling interrupt | Thread loses cancellation signal | Cleanup and restore interrupt |
| Passing user input into a shell | Command injection risk | Use argument list, validate, and avoid shell |
| Using Java 7+ redirect APIs on Java 5 | Does not compile with older target | Distinguish APIs by version |
| Assuming stopping parent process stops all descendants | Child processes may keep running | Manage process tree per platform and appropriate API |

## 23. Self-Check Exercises

### Exercise 1 — Role of ProcessBuilder

How do `ProcessBuilder` and `Process` differ?

**Answer:** ProcessBuilder holds the configuration for creating a process; Process represents a running process and provides APIs for communicating, waiting, reading the exit code, and stopping.

### Exercise 2 — Argument with Spaces

If you want to pass a path `report final.csv` as one argument, how should you do it?

**Answer:** Put the entire path into a separate element of the command list. Do not manually add shell quotes.

### Exercise 3 — No Shell

Does `new ProcessBuilder("tool", "|", "other")` create a pipeline?

**Answer:** No. It runs tool with the arguments `|` and `other`. ProcessBuilder does not automatically interpret shell syntax.

### Exercise 4 — stdin Stream

Which Process API is used by the parent to write data to the subprocess's stdin?

**Answer:** `process.getOutputStream()`.

### Exercise 5 — Output Deadlock

Why must stdout and stderr be read concurrently when a process may write large amounts of data?

**Answer:** A pipe can fill up and cause the child to block when writing. If the parent is waiting on another stream or waitFor, both sides can deadlock.

### Exercise 6 — Merging stderr

Which API merges stderr into stdout in ProcessBuilder?

**Answer:** `redirectErrorStream(true)`, available since Java 5.

### Exercise 7 — Timeout

Which version introduced the `Process.waitFor(timeout, unit)` overload?

**Answer:** Java 8. Java 5 only has waitFor without timeout; you must build your own watchdog or separate wait mechanism.

### Exercise 8 — Exit Code

Can you assume every program uses exit code 0 for success?

**Answer:** 0 is a common convention, but specific meanings are defined by the executable. You must refer to the program's contract.

## 24. Key Takeaways When Applying in Modern Java

**ProcessBuilder configures and launches a subprocess; Process is the handle to communicate with and manage that process's lifecycle.** Pass the executable and each argument separately, set the working directory and environment intentionally, and then call start. Process.getOutputStream is the child's stdin; getInputStream and getErrorStream are the child's stdout and stderr, respectively.

Start reading output as soon as the process runs. If you need to distinguish stdout/stderr, consume both streams concurrently; otherwise, you can merge them with redirectErrorStream. After finishing sending stdin, close the stream so the child receives EOF. Wait for completion, check the exit code, apply timeouts, and clean up the process/readers/executor according to policy.

The core APIs of ProcessBuilder have existed since Java 5. File redirects and inheritIO are from Java 7; waitFor timeout and destroyForcibly are from Java 8; ProcessHandle is from Java 9. Clearly distinguish versions to choose APIs suitable for the target runtime. When running external tools, control the executable, arguments, environment, OS permissions, output, and runtime so that subprocesses become a manageable part of the application.
