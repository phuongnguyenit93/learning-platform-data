# Creating Processes with ProcessBuilder and Identifying Ownership

Java creates operating system processes using **ProcessBuilder**. The command and arguments are configured first, then **start()** is called to launch the child process and return a **Process** object. From this object, the application can read/write standard streams, wait for termination, retrieve the exit code, and convert to a **ProcessHandle** to observe or request stopping the process.

The key to lifecycle management is determining which component in the application is responsible for the launched process. ProcessBuilder only configures and starts it; it does not manage the lifecycle on behalf of the application. The component that calls start() needs to retain the Process/ProcessHandle, define a timeout policy, collect output, and clean up the process when the work finishes or is canceled.

The ProcessBuilder, Process, and ProcessHandle APIs have been stable since Java 9. In JDK 26, they are neither preview nor incubator APIs; there is no need to enable --enable-preview or add experimental modules.

## 1. Roles of ProcessBuilder, Process, and ProcessHandle

| API | Role | Use when |
|---|---|---|
| ProcessBuilder | Configures executable, arguments, working directory, environment, and stream redirection; calls start() to run | Preparing a command and creating a process |
| Process | Represents the process launched by the application; provides stdin/stdout/stderr, waitFor(), exitValue(), destroy(), and onExit() | Coordinating the directly created process |
| ProcessHandle | Represents an operating system process; provides PID, info, parent/children/descendants, state, and destroy operations | Observing the process tree and managing processes by handle |

Each call to ProcessBuilder.start() creates a new process and returns the corresponding Process. You can call start() multiple times on the same ProcessBuilder to create multiple processes with similar configuration; each call returns a separate Process. Modifying ProcessBuilder after start() does not affect processes that are already running.

Process.toHandle() returns the ProcessHandle of that process. You should retain the handle right after start() if the application needs to log the PID, observe the process, or manage child processes.

## 2. Configuring Command and Environment Before start()

ProcessBuilder accepts a list of strings: the first element is the program to run, and subsequent elements are arguments. Each argument should be a separate element in the list.

    Path workingDirectory = Path.of("C:/workspace/my-app");

    ProcessBuilder builder = new ProcessBuilder(
            "git",
            "status",
            "--short"
    );

    builder.directory(workingDirectory.toFile());
    builder.redirectErrorStream(true);

    Process process = builder.start();

Commonly configured properties:

- **command()**: executable and arguments.
- **directory(File)**: working directory of the child process. If unset, the process typically inherits the working directory of the current Java process.
- **environment()**: map of environment variables. By default, it is a copy of the current process's environment; variables can be added, modified, or removed before start().
- **redirectInput(...)**, **redirectOutput(...)**, **redirectError(...)**: redirect stdin, stdout, and stderr to files, pipes, or inherited streams.
- **redirectErrorStream(true)**: merges stderr into stdout for combined reading or redirection.
- **inheritIO()**: lets the child process use the standard streams of the current Java process.

ProcessBuilder does not parse a single command string like a terminal shell. For example, passing "git", "status", "--short" produces an executable and two separate arguments. This approach avoids quoting errors and reduces the risk of command injection. If you intentionally invoke a shell such as cmd.exe /c or sh -c, the application must handle quoting and untrusted input itself.

You should use a trusted executable path or clearly specify the executable to run. If only a command name is passed, the operating system searches for the executable according to the environment's lookup mechanism, usually involving PATH. Do not assume PATH in the child process is always identical to PATH when you open an interactive terminal.

## 3. Identifying the Process Launched by the Application

After start(), keep both the Process and the ProcessHandle:

    Process process = builder.start();
    ProcessHandle child = process.toHandle();

    System.out.println("Child PID: " + child.pid());
    System.out.println("Alive: " + child.isAlive());

Process is the convenient object for controlling the process created by the start() call itself. ProcessHandle adds the ability to observe processes by PID and operating system parent-child relationships.

You can retrieve the PID directly from Process.pid() or ProcessHandle.pid(). The PID is useful for logging, monitoring, and cross-referencing with OS tools. You should not store only the PID and use it as a long-term identifier: after a process terminates, the operating system may reuse the PID for another process. In a Java application, prefer retaining the ProcessHandle returned from process.toHandle() for the specific process you created.

### ProcessBuilder Is Not the Lifecycle Owner

Two concepts must be kept separate:

- **Operating system parent-child relationship:** when the JVM calls start(), the new process is typically created as a child process of the Java process at that moment. ProcessHandle.parent() reports the current parent if the operating system provides that information.
- **Application-level ownership:** the component in Java code that requested running the process and is responsible for managing it, such as a service, job runner, or command execution component.

ProcessBuilder does not keep a list of created processes and does not automatically close them when the builder object goes out of scope. Therefore, the component calling start() must retain the Process/ProcessHandle and explicitly transfer responsibility to a lifecycle-managing component if the process needs to outlive the current request.

The termination of the parent JVM is not a portable contract that all child processes or descendants will be terminated along with it. The operating system may re-parent a child process or allow it to continue running. If the application needs to stop external processes on shutdown, it must actively design and test a cleanup policy.

## 4. Observing parent, children, and descendants

ProcessHandle provides APIs to inspect process relationships:

    ProcessHandle current = ProcessHandle.current();

    System.out.println("Current PID: " + current.pid());

    current.parent().ifPresent(parent ->
            System.out.println("Parent PID: " + parent.pid())
    );

    current.children().forEach(child ->
            System.out.println("Child PID: " + child.pid())
    );

    current.descendants().forEach(descendant ->
            System.out.println("Descendant PID: " + descendant.pid())
    );

Meaning:

- **current()** returns the handle of the current JVM.
- **parent()** returns an Optional containing the parent process if the information is available.
- **children()** returns a stream of direct child processes.
- **descendants()** returns a stream of child processes and descendants at deeper levels.

The children() and descendants() streams reflect a snapshot of the process tree at the time of the query. Processes can terminate or spawn additional children while the application is iterating. Therefore, this list is not an atomic transaction locking the entire process tree.

The parent may also no longer exist or be indeterminable at the time of query. The operating system may change parent relationships after a parent process terminates. Do not use parent() as security evidence or proof of ownership.

If you need to manage a specific process created by the application, use the ProcessHandle from Process.toHandle(). If you need to manage an entire process tree, build a dedicated policy: track the children launched by the application, record descendants that need management, and handle races when the process tree changes. Do not call destroy() on every descendant of the JVM simply because it appeared in a snapshot; a process might belong to another component or no longer be related to the work being stopped.

## 5. Reading Process Information via ProcessHandle.Info

ProcessHandle.info() provides information depending on operating system capabilities and access permissions:

    ProcessHandle.Info info = child.info();

    info.command().ifPresent(command ->
            System.out.println("Command: " + command)
    );

    info.commandLine().ifPresent(commandLine ->
            System.out.println("Command line: " + commandLine)
    );

    info.arguments().ifPresent(arguments ->
            System.out.println("Arguments: " + String.join(" ", arguments))
    );

    info.startInstant().ifPresent(start ->
            System.out.println("Started: " + start)
    );

    info.totalCpuDuration().ifPresent(cpu ->
            System.out.println("CPU time: " + cpu)
    );

    info.user().ifPresent(user ->
            System.out.println("User: " + user)
    );

The properties command, commandLine, arguments, startInstant, totalCpuDuration, and user are represented as Optional because the operating system might not provide or allow reading that information. Do not assume every Optional has a value.

Command-line information may contain tokens, passwords, or sensitive parameters if the application passes them directly on the command line. Avoid writing full commandLine/arguments to production logs. Using environment variables or a secret manager also requires considering whether other processes on the OS have permission to read the environment; no secret-passing mechanism is automatically safe in every environment.

## 6. Managing stdin, stdout, and stderr to Avoid Deadlocks

By default, ProcessBuilder creates pipes for stdin, stdout, and stderr of the child process. Java can access them via:

- **getOutputStream()**: data Java writes here goes to the child process's stdin.
- **getInputStream()**: Java reads the child process's stdout.
- **getErrorStream()**: Java reads the child process's stderr.

A common mistake is calling waitFor() while the child process writes large amounts of data to stdout or stderr that the application is not reading. Pipes have finite capacity; when full, the child process blocks on write, while Java blocks waiting for the process to terminate. Both sides wait on each other and create a deadlock.

There are three common ways to handle this:

1. Redirect stdout/stderr to files using redirectOutput and redirectError.
2. Use redirectErrorStream(true) and then read a single combined stream.
3. If stdout and stderr must be read separately, consume both streams concurrently using two separate tasks or an asynchronous I/O mechanism.

Example of redirecting output to a file:

    ProcessBuilder builder = new ProcessBuilder("java", "-version");
    builder.redirectErrorStream(true);
    builder.redirectOutput(Path.of("child-output.log").toFile());

    Process process = builder.start();
    process.getOutputStream().close(); // Signal EOF to stdin if no input is sent.

    int exitCode = process.waitFor();

The java -version command typically writes version info to stderr; redirectErrorStream(true) merges that stream into stdout and the file receives all output. Closing getOutputStream() when there is no input helps the child receive EOF instead of waiting indefinitely for input.

If you need to read directly, start the tasks consuming stdout and stderr before or concurrently with waiting for the process. Do not sequentially read stdout until EOF and only then read stderr if the child might fill stderr while Java is waiting on stdout.

## 7. Waiting for Process Termination and Reading the Exit Code

Process.waitFor() waits for the process to terminate and returns the exit code. This method may throw InterruptedException if the waiting Java thread is interrupted.

Process.waitFor(timeout, unit) waits for a bounded duration and returns a boolean:

- true: the process terminated within the deadline.
- false: the wait timed out and the process has not yet terminated.

Only call exitValue() after confirming the process has terminated. If the process is still running, exitValue() throws IllegalThreadStateException.

    boolean finished = process.waitFor(10, TimeUnit.SECONDS);

    if (finished) {
        System.out.println("Exit code: " + process.exitValue());
    } else {
        System.out.println("Process is still running after timeout");
    }

By convention, exit code 0 typically indicates success, while non-zero values indicate errors according to the child program's contract. However, the specific meaning of an exit code depends on the invoked executable; the application must consult that command's documentation or convention.

### Waiting Asynchronously with onExit()

If you do not want to block the current thread, use Process.onExit():

    process.onExit().thenAccept(exited -> {
        System.out.println("Child ended with code "
                + exited.exitValue());
    });

onExit() returns a CompletableFuture<Process> that completes when the process terminates. It can be composed with other CompletableFuture operations to coordinate work. However, onExit() does not read stdout/stderr automatically; you still must handle streams or redirects to prevent the child from blocking due to a full pipe.

## 8. Stopping Processes with a Timeout and Confirming Termination

Process.destroy() requests stopping the process. How the operating system executes it may vary; do not assume every platform sends the same signal or guarantees a graceful shutdown. Process.destroyForcibly() requests forcible termination, but that also does not mean the process has disappeared immediately when the method returns.

After requesting a stop, wait and confirm using waitFor() or isAlive():

    process.destroy();

    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();

        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Process did not terminate after forcible termination request"
            );
        }
    }

ProcessHandle has corresponding methods destroy(), destroyForcibly(), and supportsNormalTermination(). supportsNormalTermination() indicates whether destroy() requests normal termination according to the implementation's capability. It does not guarantee the child application will complete cleanup within a specific time.

Do not call destroyForcibly() immediately upon timeout if the child application can finish cleanup within a short window. A common policy is to request stopping first, wait a grace period, and only then request forcible termination. Afterward, still wait and verify whether the process has terminated.

## 9. Handling Interruption While the Java Thread Is Waiting

waitFor() is an interruptible operation. If the owner thread is interrupted while waiting, waitFor() throws InterruptedException and clears the interrupt status when throwing the exception. The application must decide whether that means canceling the work or simply propagating the signal up to a higher layer.

If the thread is interrupted, the process-managing component should generally request the child to stop, wait for a grace period, escalate to destroyForcibly() if necessary, then restore the interrupt status and propagate the exception:

    static void stopProcess(Process process) {
        process.destroy();

        try {
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                if (!process.waitFor(2, TimeUnit.SECONDS)) {
                    System.err.println("Child is still alive");
                }
            }
        } catch (InterruptedException e) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
        }
    }

    static int waitForProcess(Process process) throws InterruptedException {
        try {
            if (!process.waitFor(30, TimeUnit.SECONDS)) {
                stopProcess(process);
                throw new IllegalStateException("Process timed out");
            }
            return process.exitValue();
        } catch (InterruptedException e) {
            stopProcess(process);
            Thread.currentThread().interrupt();
            throw e;
        }
    }

In production code, avoid having multiple components compete for the right to stop the same Process. Designate a single lifecycle owner responsible for timeouts, interrupts, and cleanup. If there are multiple callers, they should send a cancellation request to the owner rather than each caller invoking destroy() directly.

## 10. Complete Example: start, Record Owner, Redirect, and Timeout

The following example launches the Java executable of the same JDK running the program. It redirects stdout/stderr to a log file, stores the ProcessHandle, waits up to 10 seconds, and performs a two-stage stop if needed.

    import java.io.IOException;
    import java.nio.file.Path;
    import java.util.concurrent.TimeUnit;

    public class ManagedChildProcess {

        private static boolean stop(Process process) {
            process.destroy();

            try {
                if (process.waitFor(2, TimeUnit.SECONDS)) {
                    return true;
                }

                process.destroyForcibly();
                return process.waitFor(2, TimeUnit.SECONDS);

            } catch (InterruptedException e) {
                process.destroyForcibly();
                Thread.currentThread().interrupt();
                return false;
            }
        }

        public static void main(String[] args)
                throws IOException, InterruptedException {

            String executable = Path.of(
                    System.getProperty("java.home"),
                    "bin",
                    System.getProperty("os.name").startsWith("Windows")
                            ? "java.exe"
                            : "java"
            ).toString();

            Path output = Path.of("child-process.log")
                    .toAbsolutePath();

            ProcessBuilder builder = new ProcessBuilder(
                    executable,
                    "-version"
            );

            builder.directory(Path.of(".").toAbsolutePath().toFile());
            builder.redirectErrorStream(true);
            builder.redirectOutput(output.toFile());

            Process process = builder.start();
            ProcessHandle handle = process.toHandle();

            // No input sent: close stdin so child receives EOF.
            process.getOutputStream().close();

            System.out.println("Owner PID: "
                    + ProcessHandle.current().pid());
            System.out.println("Child PID: " + handle.pid());
            System.out.println("Command: "
                    + handle.info().command().orElse("unavailable"));

            try {
                boolean finished = process.waitFor(
                        10,
                        TimeUnit.SECONDS
                );

                if (!finished) {
                    if (!stop(process)) {
                        throw new IllegalStateException(
                                "Could not confirm child stopped"
                        );
                    }
                    System.out.println("Child was stopped due to timeout");
                }

                System.out.println("Exit code: " + process.exitValue());
                System.out.println("Output file: " + output);

            } catch (InterruptedException e) {
                stop(process);
                Thread.currentThread().interrupt();
                throw e;
            }
        }
    }

Compile and run with JDK 26:

    javac --release 26 -encoding UTF-8 -d out src/ManagedChildProcess.java
    java -cp out ManagedChildProcess

This example uses stable APIs, so `--enable-preview` is not needed. The child-process.log file contains the Java version information printed by the child. The PIDs of the current JVM and the child are logged separately to show the process relationship at launch time.

## 11. Managing the Process Tree and Child Processes Spawned by a Child

A child process can itself spawn other processes. In that case, the Process representing the direct child does not automatically provide Process objects for all descendants. You can use ProcessHandle.descendants() to observe the subtree at a given point in time:

    ProcessHandle root = process.toHandle();

    List<ProcessHandle> snapshot = root.descendants().toList();

    for (ProcessHandle descendant : snapshot) {
        System.out.println(
                descendant.pid() + " "
                        + descendant.info().command().orElse("unknown")
        );
    }

A snapshot can become stale immediately after it is taken: processes can terminate, spawn more children, or be re-parented by the operating system. There is no single portable operation that guarantees atomically stopping an entire changing process tree.

If the application requires stopping the entire tree, design from the start so that every process launched by the application is tracked and has a lifecycle owner. When cleanup is needed, take a descendant snapshot, request stopping the managed processes, wait a grace period, and only then stop the root. Observation should be repeated if the workload can spawn new descendants during cleanup; you must still account for races and test on the deployment operating system.

Do not use ProcessHandle.allProcesses() to infer which processes belong to the application. That API lists observable processes on the system, not business ownership. Similarly, ProcessHandle.of(pid) only looks up a handle for a current PID if present; knowing a PID does not mean the application has the right or responsibility to stop that process.

## 12. Security and Reliability Considerations

- **Command injection:** never concatenate untrusted input into a shell string. Use a fixed executable and individual arguments; validate argument values according to business rules.
- **Executable search path:** do not trust user-controlled PATH or working directory when running sensitive commands. Use a trusted executable path.
- **Environment:** pass only necessary environment variables; avoid placing secrets on the command line or in logs. Child processes may inherit the environment from the JVM.
- **Output:** child logs may contain tokens, personal information, or sensitive data. Set appropriate log file permissions and retention policies.
- **Resource exhaustion:** limit execution time, output size, concurrent process count, and retry count. Redirecting to a file also requires controlling file size.
- **Process ownership:** only stop processes that your component actually manages. Never kill a process by PID solely because it had a descendant relationship in a stale snapshot.
- **Cleanup:** stop the child during normal lifecycle completion and on cancellation; a shutdown hook is only a fallback measure, not a replacement for explicit cleanup.

If large data must be transferred between Java and a child process, use controlled streams and consume them concurrently. If you only need to invoke a tool that produces a file, redirecting output to a file and limiting execution time is usually simpler.

## 13. Implementation Checklist

1. Use ProcessBuilder to configure the executable and arguments as separate elements.
2. Specify working directory, environment, and redirect policy before start().
3. Immediately after start(), retain the child's Process and ProcessHandle.
4. Identify which component is the lifecycle owner and who is responsible for stopping the process.
5. Read stdout/stderr concurrently or redirect them to avoid pipe deadlocks.
6. Close stdin if the child does not need input.
7. Use waitFor(timeout, unit) or onExit() instead of uncontrolled infinite waiting.
8. Only read exitValue() after the process has terminated.
9. On timeout/interruption, request stopping, wait a grace period, and only then use destroyForcibly().
10. Verify with isAlive() or waitFor() after requesting a stop.
11. If managing descendants, understand that children()/descendants() are snapshots that can change.
12. Do not infer ownership solely from a PID or parent().
13. Test on the target OS, user permissions, and production container/runtime.
14. Use stable JDK 26 APIs; do not enable preview or depend on internal APIs.

## Official Documentation

- [Java SE 26 API — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): configuring command, directory, environment, redirects, and start().
- [Java SE 26 API — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): streams, waitFor, timeouts, exitValue, destroy, onExit, and toHandle.
- [Java SE 26 API — ProcessHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): PID, parent, children, descendants, info, onExit, and control operations.
- [Java SE 26 API — ProcessHandle.Info](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.Info.html): command, arguments, start time, CPU duration, and user.
- [Java SE 26 API — ProcessBuilder.Redirect](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html): redirecting streams to files, pipes, DISCARD, or inherited streams.
- [Oracle Java Tutorials — Process API](https://docs.oracle.com/javase/tutorial/essential/environment/process.html): model for launching and communicating with processes.
- [Java SE 26 API — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): coordinating asynchronous results from Process.onExit().

ProcessBuilder and ProcessHandle are stable Java APIs usable on JDK 26 without a preview flag. What must be designed carefully are lifecycle ownership, I/O streams, timeouts, interruption, and descendant termination. The JVM does not decide on the application's behalf when an external process needs to end.
