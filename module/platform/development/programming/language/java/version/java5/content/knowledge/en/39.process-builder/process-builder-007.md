# Starting Processes with start and Handling Launch Failures

## 1. start() Is the Boundary Between Configuration and an Actual Process

`ProcessBuilder` describes how to launch an external program: executable, argument list, working directory, and environment. The `start()` method requests the operating system to create the process and returns a `Process` object for the application to interact with that process.

Two outcome groups must be distinguished:

- **Failed to create the process:** `start()` throws an exception, usually `IOException`. There is no valid `Process` object to wait on or read output from.
- **Process was created yet ran and failed:** `start()` returns `Process`; afterward the subprocess exits with a non-zero exit code. This is the execution result of the subprocess, not a process creation failure.

Distinguishing the two cases properly helps log, retry, and handle errors accurately. For example, a non-existent executable is a startup failure; an executable that runs yet cannot find an input file is typically a business failure of the subprocess.

This lesson belongs to the **ProcessBuilder** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations still applicable in modern Java. `ProcessBuilder` was introduced in Java 5 and remains the standard API for configuring and creating processes. The content focuses on `start()`, launch failures, environment checks, result handling, and safety principles when invoking external programs.

## 2. Configuring ProcessBuilder Before Calling start()

`ProcessBuilder` accepts the command as a list of strings. The first element is the program to run; the subsequent elements are individual arguments.

Example on a Unix-like system:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/git");
command.add("status");
command.add("--short");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

Example on Windows:

```java
List<String> command = new ArrayList<String>();
command.add("C:\\Tools\\report.exe");
command.add("--format");
command.add("json");

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

The executable paths in both examples are illustrative per platform. Real applications should retrieve paths that are configured and validated in the deployment environment.

### 2.1. Each Element Is One Argument

Do not concatenate the entire command into a single string expecting ProcessBuilder to split on spaces automatically:

```java
// Không nên: một chuỗi command không phải cách truyền argument an toàn.
String commandLine = "/usr/bin/tool --input report final.csv";
```

Instead, each parameter is one element:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/tool");
command.add("--input");
command.add("report final.csv");

ProcessBuilder builder = new ProcessBuilder(command);
```

A filename with spaces remains a single argument. There is no need to manually add quotes around the argument value; argument boundaries are already expressed by the list elements.

`ProcessBuilder` does not automatically run commands through a shell. Characters such as semicolons, pipes, or redirection symbols are passed as argument data. If shell syntax is truly needed, the application must invoke a shell explicitly; doing so increases injection risk and cross-OS differences.

### 2.2. Validating the Command List

Before calling `start()`, verify:

- The command list is non-null and non-empty.
- The executable element is non-null and non-empty.
- Arguments are non-null.
- The executable comes from trusted configuration or an allowlist.
- Input values are not concatenated into a shell command snippet.

Basic validation example:

```java
static void validateCommand(List<String> command) {
    if (command == null || command.isEmpty()) {
        throw new IllegalArgumentException(
                "command must not be empty"
        );
    }

    if (command.get(0) == null || command.get(0).length() == 0) {
        throw new IllegalArgumentException(
                "executable must not be empty"
        );
    }

    for (int i = 0; i < command.size(); i++) {
        if (command.get(i) == null) {
            throw new IllegalArgumentException(
                    "command argument must not be null"
            );
        }
    }
}
```

This validation catches configuration errors before calling the operating system. It does not prove the executable exists or has run permissions; those conditions can still change between validation and launch.

## 3. How Does start() Work?

Basic flow:

1. Build the list of executable and arguments.
2. Create `ProcessBuilder`.
3. Set the working directory if needed.
4. Set the environment if needed.
5. Configure how to merge or read standard error.
6. Call `start()`.
7. If successful, receive `Process`.
8. Send input if the subprocess needs it.
9. Read output and error to prevent pipes from filling up.
10. Wait for the process to exit and check the exit code.

Minimal example:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/tool",
        "--version"
);

try {
    Process process = builder.start();
    System.out.println("process started");
} catch (IOException e) {
    System.err.println("Cannot create process: " + e.getMessage());
}
```

This example only proves the process was created. It has not checked whether the subprocess ran successfully, because it has not waited for completion and has not read the exit code.

### 3.1. start() Returns Process

When `start()` succeeds, `Process` provides interaction channels:

| Method | Data direction | Meaning |
| --- | --- | --- |
| `getOutputStream()` | Application → subprocess | Write to the subprocess's standard input |
| `getInputStream()` | Subprocess → application | Read standard output |
| `getErrorStream()` | Subprocess → application | Read standard error |
| `waitFor()` | Application waits | Wait for the process to finish and get exit code |
| `exitValue()` | Application reads | Get exit code if the process has finished |
| `destroy()` | Application → subprocess | Request terminating the process |

Do not call `exitValue()` before the process finishes; the method may throw `IllegalThreadStateException` if the process is still running.

### 3.2. start() Does Not Wait for the Program to Complete

`start()` returns immediately once the process has been created and can run independently. It does not wait for the subprocess to finish its work.

```java
Process process = builder.start();

System.out.println("The child process has been created.");

int exitCode = process.waitFor();

System.out.println("Child exit code: " + exitCode);
```

`waitFor()` can throw `InterruptedException`. The application must decide whether to cancel the process or let it continue, while preserving interrupt status when appropriate.

## 4. IOException: Common Errors When Creating a Process

`ProcessBuilder.start()` throws `IOException` if an I/O error occurs when creating the process. Some common causes:

| Cause | Example | How to investigate |
| --- | --- | --- |
| Executable not found | Wrong path or PATH does not contain the program | Check path and environment |
| Missing execute permission | File exists yet app user is not allowed to execute | Check file permissions and service user privileges |
| Invalid executable | File in wrong format or not runnable on the OS | Check format and architecture |
| Working directory does not exist | Configured directory deleted or mount not ready | Check directory and access permissions |
| System resources exhausted | OS cannot create more processes or handles | Check process limits, memory, and resources |
| Unsuitable environment | Executable depends on environment variable yet variable is missing | Check the environment the process receives |

Specific messages depend on the operating system, JDK, and cause. Do not parse message text to drive business logic because message formatting is not a stable contract.

### 4.1. Catching IOException at the Launch Boundary

Example:

```java
Process process;

try {
    process = builder.start();
} catch (IOException e) {
    System.err.println("Cannot start configured executable.");
    System.err.println("Reason: " + e.getMessage());
    throw e;
}
```

Only assign the `process` variable when `start()` succeeds. If an exception occurs, there is no process handle on which to call `waitFor()` or `destroy()`.

In real applications, also log task name, normalized executable, working directory, and correlation ID. Avoid logging all arguments if they might contain passwords, tokens, or personal data.

### 4.2. Preserving Root Cause When Adding Context

If you need to wrap the exception into an application-domain error, keep the original exception as the cause:

```java
static Process startReport(ProcessBuilder builder)
        throws IOException {

    try {
        return builder.start();
    } catch (IOException e) {
        IOException wrapped = new IOException(
                "Unable to start report generator"
        );
        wrapped.initCause(e);
        throw wrapped;
    }
}
```

`initCause` has existed since Java 5. Keeping the cause allows logs and observability systems to trace back to the initial OS error.

## 5. SecurityException and Input Configuration Errors

`SecurityException` is an unchecked exception that can occur when the runtime environment denies the process creation operation. Applications should not rely on catching this exception as the primary protection mechanism; permission to run programs should be constrained via deployment configuration, OS permissions, containers, or platform sandboxes.

Some configuration errors can be detected before calling `start()`:

- Empty command list.
- Null executable.
- Null argument.
- Path or configuration not matching the application's contract format.

Example:

```java
if (executable == null || executable.length() == 0) {
    throw new IllegalArgumentException(
            "executable is required"
    );
}

if (!workingDirectory.isDirectory()) {
    throw new IllegalArgumentException(
            "working directory does not exist"
    );
}
```

Checking the directory beforehand makes messages clearer, yet does not eliminate race conditions: the directory can be deleted or permissions changed before `start()` runs. Therefore, `IOException` must still be handled at the call site.

Do not rely on the Security Manager as a sandbox mechanism for new applications. Modern JDKs have disabled this mechanism; use operating system and deployment environment permission boundaries.

## 6. Setting the Working Directory

By default, the subprocess inherits the application's current working directory. This can cause programs to look for files in the wrong place if the application is launched from a service manager, IDE, container, or different directory.

Use `directory(File)` to specify the working directory:

```java
File workingDirectory = new File("/srv/report-job");

ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--input",
        "daily.csv"
);

builder.directory(workingDirectory);

Process process = builder.start();
```

In the example, the relative path `daily.csv` is interpreted by the subprocess relative to the set working directory.

### 6.1. Validating the Working Directory

Configuration can be checked beforehand:

```java
if (workingDirectory == null
        || !workingDirectory.isDirectory()
        || !workingDirectory.canRead()) {
    throw new IllegalArgumentException(
            "working directory is not accessible"
    );
}
```

If the subprocess needs to write files, write permissions must be checked as required. Permission-check methods are only preliminary verification; actual operations can still fail due to ACLs, mounts, quotas, or system state changes.

### 6.2. Prefer Explicit Paths

Do not rely on an implicit current directory. Use an explicit working directory and determine file paths according to the task's contract.

If input/output are critical files, the application should pass absolute paths or relative paths whose working root has been explicitly configured.

## 7. Setting the Environment for the Subprocess

`environment()` returns the map of environment variables the subprocess will receive. This map initially contains a copy of the environment inherited from the parent process.

Example:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--format",
        "json"
);

Map<String, String> environment = builder.environment();
environment.put("APP_MODE", "batch");
environment.put("REPORT_REGION", "apac");

Process process = builder.start();
```

Only add or change needed variables. Calling `clear()` removes all inherited variables; doing so may prevent the executable from being found or operating due to missing PATH, HOME, libraries, or system configuration.

### 7.1. Do Not Put Secrets on the Command Line If a Safer Channel Exists

Arguments and environment can be observed by administration tools, logs, dumps, or processes with sufficient machine privileges. Do not treat the environment as an unconditionally secure secret vault.

If supported by the subprocess, prefer a secret-passing mechanism appropriate for the platform, such as a temporary file with restricted permissions or a designed input channel. Removing a value from the map after calling start does not guarantee erasing all copies created by the operating system.

## 8. Handling Standard Output and Standard Error

By default, a subprocess has three pipes:

- Standard input: `Process.getOutputStream()`.
- Standard output: `Process.getInputStream()`.
- Standard error: `Process.getErrorStream()`.

If the subprocess writes a lot of data to a pipe without the application reading it, the pipe can fill up. Then the subprocess blocks on write, while the application may be waiting for the process to exit. This is a common form of deadlock when using Process.

### 8.1. Merging Standard Error into Standard Output

If distinguishing the two streams is unnecessary, use `redirectErrorStream(true)`:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--check"
);

builder.redirectErrorStream(true);

Process process = builder.start();
```

Then output and error are routed into the same stream read via `getInputStream()`. This simplifies draining output yet does not keep message types separate.

### 8.2. Reading Output While the Process Runs

With moderate output and merged stderr, you can drain the pipe before calling waitFor:

```java
ProcessBuilder builder = new ProcessBuilder(
        "/usr/bin/report-tool",
        "--version"
);
builder.redirectErrorStream(true);

Process process = builder.start();
process.getOutputStream().close();

String output = readUtf8Limited(
        process.getInputStream(),
        65536
);

int exitCode = process.waitFor();

System.out.println(output);
System.out.println("exitCode=" + exitCode);
```

Closing standard input tells the subprocess that the application is sending no more data. If the subprocess needs input, write enough data, flush, and close the stream according to its protocol.

### 8.3. Limiting Output Kept in Memory While Still Draining the Pipe

You should not hold unbounded output in RAM. The following helper retains at most the configured number of bytes while still reading the entire stream so the subprocess does not stall on a full pipe:

```java
static String readUtf8Limited(InputStream input, int maxBytes)
        throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    ByteArrayOutputStream kept = new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;

    while ((count = input.read(buffer)) != -1) {
        int remaining = maxBytes - kept.size();

        if (remaining > 0) {
            int toKeep = Math.min(count, remaining);
            kept.write(buffer, 0, toKeep);
        }
    }

    return new String(kept.toByteArray(), "UTF-8");
}
```

This example assumes output is UTF-8. If truncated right in the middle of a multi-byte UTF-8 byte sequence, the end of the diagnostic snippet may be decoded as a replacement character. If full output must be saved, stream it to a file or bounded storage rather than growing memory unboundedly.

### 8.4. When stdout and stderr Must Be Kept Separate

If not merging the two streams, both `getInputStream()` and `getErrorStream()` must be read concurrently, typically by two dedicated stream-draining threads. Do not read one stream sequentially to EOF while neglecting the other if the process can write large amounts of data to both.

After reading finishes, close the streams. When a reader thread encounters IOException, record the error and still perform process cleanup according to application policy.

## 9. Distinguishing Start Errors from Non-Zero Exit Codes

A process can launch successfully and then exit with a non-zero code. This is the result of the subprocess.

```java
Process process = builder.start();

int exitCode = process.waitFor();

if (exitCode == 0) {
    System.out.println("child process completed successfully");
} else {
    System.err.println(
            "child process failed with exit code " + exitCode
    );
}
```

Do not write logic that only catches `IOException` assuming all subprocess errors have been handled. `IOException` from `start()` means the process could not be created; exit code means the process ran and exited with some status.

Exit codes have meanings specific to each executable. Read the subprocess documentation to know which code indicates success, input error, configuration error, or transient error.

### 9.1. Outcome Classification Table

| Situation | Symptom | Handling approach |
| --- | --- | --- |
| Executable does not exist | `start()` throws IOException | Check configuration and installation |
| No execute permission | Usually IOException or permission error from environment | Check user and ACL |
| Invalid command | May fail pre-start validation or throw exception on launch | Check command list |
| Process ran successfully | start returns Process, exit code per contract is 0 | Record completion |
| Process ran yet failed | start returns Process, exit code non-zero | Analyze output and error code |
| Application interrupted while waiting | waitFor throws InterruptedException | Cleanup per policy and restore interrupt |

## 10. Handling Interrupts and Cleanup

`waitFor()` waits indefinitely and can be interrupted. If the application cannot continue waiting, it must decide how to terminate the subprocess.

Example:

```java
Process process = builder.start();

try {
    int exitCode = process.waitFor();
    System.out.println("exitCode=" + exitCode);
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();
    IOException wrapped = new IOException(
            "Interrupted while waiting for child process"
    );
    wrapped.initCause(e);
    throw wrapped;
}
```

The example demonstrates two principles:

- Send a stop request to the process when the task is no longer waited on.
- Restore the interrupt flag via `Thread.currentThread().interrupt()` before propagating the error up to the caller.

On Java 5, `Process.destroy()` requests process termination without providing a strong guarantee that all child processes or descendants have stopped. If the application launches a tool that spawns child processes, an OS-level process tree management mechanism or coordinator tool is needed.

### 10.1. Cleanup When Reading Output Fails

If the application already has a Process yet reading streams encounters IOException, do not leave the process running unchecked:

```java
Process process = builder.start();

try {
    process.getOutputStream().close();
    String output = readUtf8Limited(
            process.getInputStream(),
            65536
    );
    int exitCode = process.waitFor();

    System.out.println(output);
    System.out.println(exitCode);
} catch (IOException e) {
    process.destroy();
    throw e;
} catch (InterruptedException e) {
    process.destroy();
    Thread.currentThread().interrupt();

    IOException wrapped = new IOException(
            "Interrupted while waiting for child process"
    );
    wrapped.initCause(e);
    throw wrapped;
} finally {
    try {
        process.getInputStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }

    try {
        process.getErrorStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }

    try {
        process.getOutputStream().close();
    } catch (IOException ignored) {
        // Preserve the primary result or exception.
    }
}
```

This is a basic cleanup example with one merged output stream. If not merging stderr, readers are needed for both streams. During cleanup, do not mask the original exception with stream-closing errors.

## 11. Timeouts and Execution Time Limits

Java 5's `Process.waitFor()` has no timeout parameter. If a subprocess can hang, do not let a request or worker wait indefinitely.

Design options:

- Use an operating system timeout mechanism or process supervisor.
- Run the task in a worker with a deadline and clear cleanup path.
- On newer JDKs, use the `waitFor(timeout, TimeUnit)` overload added in Java 8.
- After timeout, send a stop request and verify the process has exited according to deployment policy.

Example using Java 8+ timeout API:

```java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
}
```

This is an API added after Java 5; do not use this snippet if the source must compile with Java 5. If timeout capability is needed on older runtimes, implement it with a thread/deadline coordinator and proper cleanup, avoiding creating an unbounded thread per process.

## 12. Safety When Launching External Programs

Launching a process grants execution rights to another program under the current application's privileges. Executable, arguments, environment, and working directory must be treated as part of the security boundary.

### 12.1. Only Allow Defined Executables

- Use absolute paths or a controlled resolution mechanism.
- Allowlist executables allowed to run.
- Do not take the executable directly from user requests.
- Ensure files cannot be swapped unintentionally in the deployment environment.
- Run the application with a user having the minimum necessary privileges.

Using a bare executable name and relying on PATH can cause the application to run the wrong program if PATH is altered or differs from the expected environment.

### 12.2. Do Not Concatenate User Input into Shell Commands

It is safer to pass each input as a separate argument:

```java
List<String> command = new ArrayList<String>();
command.add("/usr/bin/report-tool");
command.add("--file");
command.add(validatedFileName);

ProcessBuilder builder = new ProcessBuilder(command);
```

This avoids the application concatenating input into shell syntax. Nevertheless, the executable must still validate argument content according to its own contract; an argument can still carry special meaning for the target program.

### 12.3. Controlling Sensitive Data and Output

- Do not log tokens, passwords, or private data in arguments.
- Limit output size held in memory.
- Do not return raw internal stderr to end users if it contains paths or sensitive info.
- Set limits on execution time and concurrent processes.
- Define who owns and is responsible for stopping the process.
- Record executable, exit code, runtime, and correlation ID according to logging policies.

## 13. Complete Example: start, Reading Output, and Handling Errors

The following example runs a configured executable, merges stderr into stdout, closes stdin since no input data is needed, drains output with a memory cap, and distinguishes process creation failure from exit code:

```java
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

public class ProcessStartDemo {

    private static final int MAX_OUTPUT_BYTES = 65536;

    public static void main(String[] args) {
        List<String> command = new ArrayList<String>();
        command.add("/usr/bin/report-tool");
        command.add("--version");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new File("/srv/report-job"));
        builder.redirectErrorStream(true);

        Process process;

        try {
            process = builder.start();
        } catch (IOException e) {
            System.err.println("Process creation failed: " + e.getMessage());
            return;
        } catch (SecurityException e) {
            System.err.println("Process launch was denied by the runtime.");
            return;
        }

        try {
            process.getOutputStream().close();

            String output = readUtf8Limited(
                    process.getInputStream(),
                    MAX_OUTPUT_BYTES
            );

            int exitCode = process.waitFor();

            System.out.println(output);

            if (exitCode == 0) {
                System.out.println("Task completed.");
            } else {
                System.err.println(
                        "Task exited with code " + exitCode
                );
            }
        } catch (IOException e) {
            process.destroy();
            System.err.println("Process I/O failed: " + e.getMessage());
        } catch (InterruptedException e) {
            process.destroy();
            Thread.currentThread().interrupt();
            System.err.println("Waiting for process was interrupted.");
        } finally {
            closeQuietly(process.getInputStream());
            closeQuietly(process.getErrorStream());
            closeQuietly(process.getOutputStream());
        }
    }

    private static String readUtf8Limited(
            InputStream input,
            int maxBytes) throws IOException {

        ByteArrayOutputStream kept = new ByteArrayOutputStream();
        byte[] buffer = new byte[4096];
        int count;

        while ((count = input.read(buffer)) != -1) {
            int remaining = maxBytes - kept.size();

            if (remaining > 0) {
                int toKeep = Math.min(count, remaining);
                kept.write(buffer, 0, toKeep);
            }
        }

        return new String(kept.toByteArray(), "UTF-8");
    }

    private static void closeQuietly(InputStream input) {
        try {
            input.close();
        } catch (IOException ignored) {
            // Cleanup must not hide the primary failure.
        }
    }

    private static void closeQuietly(java.io.OutputStream output) {
        try {
            output.close();
        } catch (IOException ignored) {
            // Cleanup must not hide the primary failure.
        }
    }
}
```

In real deployments, replace the executable and working directory with environment configuration. If the subprocess needs input, write input before reading output and close stdin at the right time. If stderr must be kept separate, add a concurrently running reader.

## 14. Launch Failure Diagnosis Checklist

When `start()` fails, check in order:

1. Is the command list empty or containing null?
2. Does the executable have the right path and right format for the operating system?
3. Does the user running the application have execute permission on the file?
4. Does the working directory exist and is it accessible?
5. Do PATH and environment match the expected deployment environment?
6. Does the executable depend on uninstalled libraries or runtimes?
7. Is the system hitting process, file descriptor, or resource limits?
8. Does an OS/container policy block process creation?
9. Are arguments passed as separate elements with proper boundaries?
10. Are start failures being confused with non-zero exit codes?
11. Does the application read stdout/stderr to avoid full pipes?
12. Are timeout, interrupt handling, and error cleanup in place?

Record the full exception along with sanitized task information. Do not automatically retry every IOException: missing executable or permission denied errors will not resolve themselves after a few tries. Only retry when a transient error has been classified and the operation is idempotent.

## 15. Self-Check Exercises

1. What data type does `ProcessBuilder.start()` return?
2. When does start throw IOException?
3. If start throws IOException, is there a Process handle on which to call destroy?
4. Why does a non-existent executable error differ from a non-zero exit code?
5. What does each element in the command list represent?
6. Why should you not concatenate user input into a shell command?
7. How does `directory(File)` affect the subprocess's relative paths?
8. What values does `environment()` initially contain?
9. Why should you not clear the environment arbitrarily?
10. How does `redirectErrorStream(true)` change how streams are read?
11. Why must stdout and stderr be drained?
12. Why close stdin when the subprocess needs no input?
13. Which exception can `waitFor()` throw when the thread is interrupted?
14. What must be done with the interrupt flag after handling InterruptedException?
15. Why is a non-zero exit code not a process creation failure?
16. Does Java 5 have a waitFor overload with timeout?
17. Why should you not log all arguments?
18. When should process creation failures be retried?

**Suggested Answers:**

1. A Process object.
2. When an I/O error occurs while creating the process, such as an inaccessible executable or working directory.
3. No. start has not returned a valid Process.
4. In the former case no process could be created; in the latter the process ran and exited itself with an error code.
5. The first element is the executable; subsequent elements are individual arguments.
6. To avoid injection and argument-splitting bugs.
7. Serves as the base directory for the subprocess's relative paths.
8. A copy of the environment inherited from the parent process.
9. It can remove PATH and variables required for the executable to run.
10. Merges stderr into stdout to read a single stream.
11. Full pipes can block the subprocess and cause deadlock.
12. So the subprocess receives EOF when there is no input data.
13. InterruptedException.
14. Call Thread.currentThread().interrupt() if the interrupt was handled and propagating the error or exiting.
15. Because the process was created and ran.
16. No; the timeout overload was added in Java 8.
17. Arguments can contain secrets or sensitive data.
18. Only when the error is classified as transient and retrying is safe.

## 16. References

- [Java SE API — ProcessBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): command, working directory, environment, redirectErrorStream, and start.
- [Java SE API — Process](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Process.html): streams, waitFor, exitValue, and destroy.
- [Java SE API — IOException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/IOException.html): I/O errors during process creation and interaction.
- [Java SE API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): handling thread interruption while waiting.
- [Java SE API — SecurityException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SecurityException.html): exception when an operation is denied by access policy.

**Key Takeaway:** `start()` creates a process and returns `Process`; creation failures are typically reported via `IOException`. After creation succeeds, you must read output, wait for the process, and check the exit code separately. Pass the executable and each argument as a list, configure working directory and environment explicitly, drain pipes, handle interrupts, and restrict privileges when running external programs.
