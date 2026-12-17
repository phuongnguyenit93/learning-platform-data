# ProcessHandle, Process Information, and Observing Child Processes

A Java application may need to know its own PID, inspect its parent process, observe child processes, read command-line metadata, or wait for a process to terminate. Prior to Java 9, the `Process` API focused primarily on processes created via `ProcessBuilder`. Java 9 added `ProcessHandle` to represent and observe operating system processes, including processes not launched by the current application.

`ProcessHandle` allows retrieving PID, liveness state, process metadata, parent/child relationships, descendants, requesting termination, and receiving asynchronous notifications when a process exits. `Process` remains useful when the application launches child processes itself because it provides input/output streams, `waitFor`, and exit values. The two APIs complement each other: `ProcessHandle` focuses on process identity and lifecycle at the operating system level; `Process` focuses on the session with an application-created process.

This lesson belongs to the Runtime API chapter of the RUNTIME_JVM_RUNTIME module. It covers observing the current process and child processes, reading `ProcessHandle.Info`, using `ProcessBuilder` safely, waiting for termination, handling timeouts, and understanding limitations imposed by the operating system, permissions, and process lifecycle concurrency.

## Objectives

After this lesson, you will be able to:

- Distinguish `Process` and `ProcessHandle`.
- Retrieve the PID and metadata of the current process.
- Read command, arguments, command line, user, start time, and CPU duration when provided by the operating system.
- Understand why `ProcessHandle.Info` fields are represented as `Optional`.
- Enumerate direct child processes and descendants.
- Observe system processes with `allProcesses` while accounting for permissions and snapshot semantics.
- Create child processes with `ProcessBuilder` and obtain the corresponding `ProcessHandle`.
- Track process exit via `onExit` and handle exit codes via `Process`.
- Request process termination in a controlled manner.
- Avoid deadlocks when reading stdout/stderr from child processes.
- Design a process-tree monitoring workflow accounting for PID reuse and race conditions.

## 1. Process and ProcessHandle

### 1.1. Process

`Process` is an abstraction representing a process launched by Java, typically via `ProcessBuilder.start()`. The API provides:

- `getInputStream()`: reads stdout of the child process.
- `getErrorStream()`: reads stderr.
- `getOutputStream()`: writes stdin for the child process.
- `waitFor()`: waits for the process to exit.
- `exitValue()`: retrieves the exit code once the process has terminated.
- `destroy()` and `destroyForcibly()`: requests process termination.
- `isAlive()`: checks whether the process is alive.
- `pid()` and `toHandle()`: APIs added in Java 9.

`Process` is bound to a specific process-creation session and enables data exchange over pipes.

### 1.2. ProcessHandle

`ProcessHandle` represents an operating system process. Handles can be obtained for the current process, parent process, child processes, processes looked up by PID, or processes visible in the system.

Key APIs:

| API | Meaning |
|---|---|
| `ProcessHandle.current()` | Handle of the current JVM process |
| `ProcessHandle.of(pid)` | Finds a handle by PID; returns an Optional |
| `ProcessHandle.allProcesses()` | Stream of observable processes |
| `ProcessHandle.parent()` | Parent process if identifiable |
| `ProcessHandle.children()` | Direct child processes |
| `ProcessHandle.descendants()` | Child and descendant processes |
| `ProcessHandle.info()` | Process metadata |
| `ProcessHandle.onExit()` | CompletableFuture completing when the process exits |
| `ProcessHandle.destroy()` | Requests normal termination |
| `ProcessHandle.destroyForcibly()` | Requests forcible termination |

`ProcessHandle` and the new `Process` methods were introduced in Java 9. Examples in this lesson require JDK 9 or newer.

### 1.3. Key Differences

| Need | Suitable API |
|---|---|
| Get current JVM PID | `ProcessHandle.current().pid()` |
| Observe parent/child processes | `ProcessHandle` |
| Read command/user/start time | `ProcessHandle.Info` |
| Spawn a child process | `ProcessBuilder.start()` |
| Write stdin and read stdout/stderr | `Process` |
| Wait for exit code | `Process.waitFor()` and `exitValue()` |
| Wait for process exit asynchronously | `ProcessHandle.onExit()` or `Process.onExit()` |
| Monitor processes not created by the app | `ProcessHandle`, subject to OS permissions |

## 2. Obtaining the PID and Observing the Current JVM

Example:

~~~java
public final class CurrentProcess {
    public static void main(String[] args) {
        ProcessHandle current = ProcessHandle.current();

        System.out.println("pid = " + current.pid());
        System.out.println("alive = " + current.isAlive());
        System.out.println("supports normal termination = "
                + current.supportsNormalTermination());
    }
}
~~~

Run:

~~~bash
javac CurrentProcess.java
java CurrentProcess
~~~

A PID is a process identifier assigned by the operating system. The PID can be used to correlate with OS tools such as `ps`, `top`, `tasklist`, or Process Explorer.

### 2.1. PID is not a durable identifier

When a process terminates, the operating system may reuse its PID for a new process. Storing a PID long-term and later issuing control commands against it risks acting on the wrong process.

For long-term monitoring, also store metadata such as `startInstant`, `command`, or container identity; re-verify the process before performing impactful actions. Never treat a bare PID as an immutable process identity.

### 2.2. ProcessHandle.current() needs no PID lookup permissions

An application can always obtain a handle to the current process per the API. However, certain metadata or control operations on other processes may be restricted by OS permissions or the runtime environment.

## 3. Reading ProcessHandle.Info

`ProcessHandle.Info` provides process information that the operating system can supply:

- `command()`: executable path or name.
- `arguments()`: command-line arguments.
- `commandLine()`: command combined with arguments as a string.
- `startInstant()`: time the process started.
- `totalCpuDuration()`: total CPU time consumed by the process.
- `user()`: account owning the process.

These methods return `Optional` because the information may be unavailable, restricted by permissions, or unsupported by the platform.

### 3.1. Example retrieving metadata

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.Optional;

public final class ProcessInfoDemo {
    public static void main(String[] args) {
        ProcessHandle handle = ProcessHandle.current();
        ProcessHandle.Info info = handle.info();

        System.out.println("pid = " + handle.pid());
        System.out.println("alive = " + handle.isAlive());

        info.command().ifPresent(
                value -> System.out.println("command = " + value));

        info.arguments().ifPresent(
                values -> System.out.println(
                        "arguments = " + Arrays.toString(values)));

        info.commandLine().ifPresent(
                value -> System.out.println("commandLine = " + value));

        info.startInstant().ifPresent(
                value -> System.out.println("started = " + value));

        info.totalCpuDuration().ifPresent(
                value -> System.out.println("cpu = " + value));

        info.user().ifPresent(
                value -> System.out.println("user = " + value));
    }
}
~~~

### 3.2. Why use Optional?

Do not assume every operating system provides complete command lines, arguments, users, or start times. Process permissions can also hide certain fields.

Code must handle `Optional.empty()`. Do not replace missing fields with fake values like PID 0, empty strings, or epoch timestamps if doing so corrupts data semantics.

### 3.3. command and commandLine are different

- `command` is usually just the executable.
- `arguments` is the argument list.
- `commandLine` is the combined representation of command and arguments.

Do not split `commandLine` on spaces to reconstruct arguments. Quoting and escaping rules are platform-dependent; use `arguments()` when provided by the API.

### 3.4. Protecting sensitive information

Command lines can contain tokens, passwords, private file paths, or user data. Do not log full `arguments`/`commandLine` to centralized logs by default. If telemetry is needed, filter or redact sensitive parameters and restrict log access.

## 4. Observing Parent and Child Processes

### 4.1. Parent process

~~~java
ProcessHandle.current().parent().ifPresent(parent -> {
    System.out.println("parent pid = " + parent.pid());
    parent.info().command().ifPresent(
            command -> System.out.println("parent command = " + command));
});
~~~

`parent()` returns `Optional` because the parent process may be unidentifiable or the current process may have no observable parent under the platform model.

### 4.2. Direct children

~~~java
ProcessHandle current = ProcessHandle.current();

current.children().forEach(child -> {
    System.out.println("child pid = " + child.pid());
    child.info().command().ifPresent(
            command -> System.out.println("child command = " + command));
});
~~~

`children()` returns only direct child processes of the current process.

### 4.3. Descendants

~~~java
ProcessHandle.current().descendants().forEach(descendant ->
        System.out.println("descendant pid = " + descendant.pid()));
~~~

`descendants()` includes child processes across multiple levels beneath the current process. Example:

~~~text
Java service (PID 100)
|
+-- Worker A (PID 120)
|   |
|   +-- Helper A1 (PID 121)
|
+-- Worker B (PID 130)
    |
    +-- Helper B1 (PID 131)
~~~

`children()` of the Java service can include Worker A and Worker B. `descendants()` can include both workers as well as the helper processes.

### 4.4. Snapshots are not process tree transactions

The process tree can change while the application iterates over the stream:

- A child may exit before it is processed.
- A new child may be spawned after the snapshot instant.
- A process may change parent or be reparented by the OS when its parent exits.
- Visibility permissions may vary.

Do not treat `children()`/`descendants()` as an atomic, exhaustive snapshot. When lifecycle control is required, the application should track the `ProcessHandle`s it spawns directly while still handling exit races.

## 5. Observing System Processes

`ProcessHandle.allProcesses()` returns a `Stream` of processes observable at query time.

~~~java
import java.util.Comparator;

public final class ProcessListDemo {
    public static void main(String[] args) {
        ProcessHandle.allProcesses()
                .sorted(Comparator.comparingLong(ProcessHandle::pid))
                .forEach(handle -> {
                    System.out.print("pid=" + handle.pid());
                    handle.info().command().ifPresent(
                            command -> System.out.print(" command=" + command));
                    System.out.println();
                });
    }
}
~~~

### 5.1. Observation limits

The list may depend on:

- Privileges of the user running the JVM.
- Namespace/container isolation.
- OS policy.
- Processes exiting mid-query.
- Metadata exposed by the operating system.

`allProcesses()` is not guaranteed to show every process on the entire machine in every environment. `SecurityException` or missing metadata may occur.

### 5.2. Filtering by executable

Processes can be filtered based on `command` if present. Do not use `commandLine` as the sole security criterion because information may be absent or formatted differently per OS.

~~~java
ProcessHandle.allProcesses()
        .filter(handle -> handle.info().command()
                .map(command -> command.toLowerCase().contains("java"))
                .orElse(false))
        .forEach(handle -> System.out.println(handle.pid()));
~~~

This example only illustrates filtering. The substring `java` can appear in unintended path names; production code must verify executable path and ownership per system policy.

## 6. Creating Child Processes with ProcessBuilder

`ProcessBuilder` is the standard API for creating processes. Each argument should be passed as a separate element instead of concatenated into a shell command.

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "java",
        "-version");
Process process = builder.start();
ProcessHandle handle = process.toHandle();

System.out.println("child pid = " + handle.pid());
~~~

`ProcessBuilder.start()` returns a `Process`. Starting in Java 9, `toHandle()` retrieves the corresponding `ProcessHandle`.

### 6.1. Configuring directory and environment

~~~java
ProcessBuilder builder = new ProcessBuilder(
        executable,
        "--input",
        inputFile);

builder.directory(workingDirectory.toFile());
builder.environment().put("APP_MODE", "worker");
Process process = builder.start();
~~~

The environment is inherited from the parent process by default. Modify only required variables; avoid passing secrets on the command line where the OS or monitoring tools might read them.

### 6.2. Do not interpolate untrusted input into a shell

Avoid constructing commands like:

~~~java
new ProcessBuilder("sh", "-c", "tool " + userInput).start();
~~~

If `userInput` contains shell control characters, it can lead to command injection. Prefer invoking the executable directly and passing each argument separately:

~~~java
new ProcessBuilder("tool", "--name", validatedName).start();
~~~

You must still validate the executable path, arguments, and file permissions. Passing separate arguments avoids shell parsing but does not replace validation.

## 7. Lab: Creating a Child Process and Observing Lifecycle

The following lab uses the same class as either parent or child. The parent launches a child JVM, reads output, inspects metadata, and waits for the process to finish.

### 7.1. Source code

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;

public final class ProcessHandleLab {
    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("child")) {
            runChild();
            return;
        }

        runParent();
    }

    private static void runChild() throws InterruptedException {
        System.out.println("child started, pid="
                + ProcessHandle.current().pid());
        Thread.sleep(1500);
        System.out.println("child finished");
    }

    private static void runParent() throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .contains("win");

        Path java = Paths.get(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java");

        ProcessBuilder builder = new ProcessBuilder(
                java.toString(),
                "-cp",
                System.getProperty("java.class.path"),
                ProcessHandleLab.class.getName(),
                "child");

        builder.redirectErrorStream(true);
        Process process = builder.start();
        ProcessHandle child = process.toHandle();

        System.out.println("parent pid = " + ProcessHandle.current().pid());
        System.out.println("child pid = " + child.pid());
        System.out.println("child alive = " + child.isAlive());

        child.info().command().ifPresent(
                value -> System.out.println("child command = " + value));
        child.info().startInstant().ifPresent(
                value -> System.out.println("child started = " + value));

        child.onExit().thenAccept(exited ->
                System.out.println("onExit observed pid=" + exited.pid()));

        process.getInputStream().transferTo(System.out);

        int exitCode = process.waitFor();
        System.out.println("exit code = " + exitCode);
        System.out.println("child alive after wait = " + child.isAlive());
    }
}
~~~

### 7.2. Compile and run

~~~bash
javac ProcessHandleLab.java
java ProcessHandleLab
~~~

The example assumes the `java` executable resides in `java.home/bin` and the current classpath remains valid from the child's working directory. For complex packaged applications, pass classpath/module path or executable path matching the actual deployment.

### 7.3. Observations to check

- Parent and child have distinct PIDs.
- Child command may display the path to `java`.
- `startInstant` may or may not be present depending on platform/permissions.
- Child output is read by the parent via the `Process` input stream.
- `onExit` completes when the child finishes.
- `waitFor` returns the exit code.
- `isAlive` returns `false` after the process has terminated.

The `onExit` callback may execute on a different thread; do not depend on print ordering between the callback and lines after `waitFor` without explicit synchronization.

## 8. Reading stdout, stderr, and Avoiding Pipe Deadlocks

When `ProcessBuilder` spawns a child, stdout and stderr by default can be connected to pipes read by the parent. If the child writes a lot of data and the parent does not read it, pipe buffers can fill up. The child blocks on write while the parent may be waiting for the child to exit: both sides deadlock.

### 8.1. Merge stderr into stdout

~~~java
ProcessBuilder builder = new ProcessBuilder(command, argument);
builder.redirectErrorStream(true);
Process process = builder.start();
process.getInputStream().transferTo(System.out);
int exitCode = process.waitFor();
~~~

The lab example uses this approach so the parent only needs to read one stream.

### 8.2. Read stdout and stderr separately

If the two streams must stay separate, read them concurrently using two tasks/threads or redirect them to files. Never read stdout to EOF before reading stderr if the child could fill the stderr pipe prior to closing stdout.

### 8.3. Redirect to files

~~~java
ProcessBuilder builder = new ProcessBuilder(command, argument);
builder.redirectOutput(outputFile);
builder.redirectError(errorFile);
Process process = builder.start();
int exitCode = process.waitFor();
~~~

Redirection avoids having the parent drain pipes manually, though disk space, file permissions, and log lifecycle must be managed.

### 8.4. stdin

If the child waits for input, the parent can write via `process.getOutputStream()`. Once no more data remains, close the stream so the child receives EOF if the protocol expects it. Do not leave stdin open indefinitely if the child exits only after EOF.

## 9. Waiting for Process Termination

### 9.1. waitFor

~~~java
int exitCode = process.waitFor();
~~~

`waitFor` blocks the current thread until the child process exits. Use it on worker threads or where blocking is acceptable; avoid blocking event loops or critical request threads.

### 9.2. Exit value

~~~java
if (!process.isAlive()) {
    System.out.println("exit = " + process.exitValue());
}
~~~

Calling `exitValue` while the process is still running throws `IllegalThreadStateException`. `waitFor` returns the exit code once the process terminates.

### 9.3. Asynchronous onExit

~~~java
ProcessHandle handle = process.toHandle();

handle.onExit().thenAccept(exited -> {
    System.out.println("process ended: " + exited.pid());
});
~~~

`onExit` returns a `CompletableFuture<ProcessHandle>`. It is useful when the application wants to continue other work while the child runs.

`Process` also has `onExit()` returning `CompletableFuture<Process>`. If the exit code is needed, use the `Process` object after the future completes and call `exitValue()`.

### 9.4. onExit does not provide the exit code

`ProcessHandle.onExit()` completes with a `ProcessHandle`, not an exit code. If the exit status of an application-spawned process is needed, retain the `Process` object and use `waitFor()`/`exitValue()` after completion.

## 10. Timeouts and Process Termination

Never wait indefinitely if a child process can hang.

### 10.1. Waiting with a timeout

~~~java
import java.util.concurrent.TimeUnit;

boolean finished = process.waitFor(10, TimeUnit.SECONDS);
if (!finished) {
    process.destroy();
}
~~~

`waitFor(timeout, unit)` returns `true` if the process exited within the allotted time, `false` if the timeout elapsed.

### 10.2. Graceful termination before force

~~~java
boolean finished = process.waitFor(10, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
    finished = process.waitFor(3, TimeUnit.SECONDS);
}

if (!finished) {
    process.destroyForcibly();
    process.waitFor();
}
~~~

`destroy()` requests normal termination per platform capabilities. `destroyForcibly()` requests forcible termination. How the OS performs these and how the process handles graceful termination may differ.

`destroyForcibly()` is also a request; do not assume termination completes instantaneously. Wait or observe `isAlive`/`onExit` when confirmation is needed.

### 10.3. supportsNormalTermination

`ProcessHandle.supportsNormalTermination()` indicates whether the implementation supports normal termination as defined by the API. This value does not replace checking the actual outcome of `destroy()`.

### 10.4. Never kill a process by name alone

An executable name is not a unique identifier. Multiple services may run the same binary. Before requesting termination, verify PID, start time, command, user, ownership, and operational intent.

## 11. Observing and Managing the Process Tree

An application may spawn a child process, which in turn spawns grandchildren. When the parent exits, child processes may remain alive depending on the OS and how the application manages them.

### 11.1. Retrieving descendants

~~~java
ProcessHandle parent = ProcessHandle.current();
parent.descendants().forEach(handle ->
        System.out.println(handle.pid()));
~~~

If collecting the list before acting:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<ProcessHandle> descendants = parent.descendants()
        .collect(Collectors.toList());
~~~

The list is a snapshot at stream traversal time; the process tree may change immediately afterward.

### 11.2. Stopping the process tree

If the application owns the child processes, track each `Process`/`ProcessHandle` when created. On shutdown:

1. Stop accepting new work.
2. Request children to stop gracefully.
3. Wait for a grace period.
4. Observe whether children remain alive.
5. Force terminate only according to defined policy.
6. Verify state and record exit results.

Do not treat calling `descendants()` and then `destroy()` on each handle as an atomic operation. A child may spawn additional descendants during shutdown; prevent children from spawning new work before cleaning up.

### 11.3. Termination order

In an application-managed process tree, it is usually best to stop deeper workers first, then the parent/launcher. However, exact order depends on protocols and inter-process dependencies. Do not apply this rule to terminate processes the application does not own.

### 11.4. Process groups and job objects

Some operating systems provide group management mechanisms such as process groups/sessions on Unix-like systems or Job Objects on Windows. `ProcessHandle` provides a portable abstraction, not every OS-specific group feature. When stricter process-tree control is needed, OS-specific integration may be required.

## 12. Observing Processes with Operating System Tools

`ProcessHandle` fits integration inside Java code. During incident investigation, cross-check with OS tools.

### 12.1. Linux

~~~bash
ps -o pid,ppid,user,stat,etime,time,cmd -p <pid>
ps --forest -o pid,ppid,stat,cmd -g <process-group>
cat /proc/<pid>/status
cat /proc/<pid>/cmdline
~~~

Commands and columns depend on distro/`ps` implementation. `/proc` may be restricted inside containers or mount namespaces.

### 12.2. macOS

~~~bash
ps -o pid,ppid,user,stat,etime,time,command -p <pid>
~~~

Activity Monitor or other system tools can also be used to observe CPU, memory, and process trees.

### 12.3. Windows

~~~powershell
Get-Process -Id <pid>
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, Name, CommandLine
~~~

Task Manager, Process Explorer, and Windows Performance Recorder can provide supplementary details. Visibility of command lines and process details depends on security context.

## 13. Handling Race Conditions and Process Lifecycle

A process can exit between two API calls. All observation logic must tolerate changing state.

### 13.1. isAlive can go stale immediately after reading

~~~java
if (handle.isAlive()) {
    handle.destroy();
}
~~~

Between `isAlive` and `destroy`, the process may have already exited. This is a normal race; code must handle the result of `destroy` and not assume state stays unchanged.

### 13.2. PID reuse

A PID can belong to a new process after the old process exits. When performing delayed actions based on a PID, verify `startInstant`/`command` and retain the existing handle if possible. Metadata may also be absent, so policy must handle unverifiable cases.

### 13.3. ProcessHandle.of

~~~java
long pid = 12345L;
ProcessHandle.of(pid).ifPresentOrElse(
        handle -> System.out.println("alive=" + handle.isAlive()),
        () -> System.out.println("process not found or not visible"));
~~~

`Optional.empty()` does not prove the PID never existed; the process may have exited or may not be observable.

### 13.4. Do not hold process streams open longer than needed

Streams from `children()`, `descendants()`, and `allProcesses()` should be closed when finished. Use try-with-resources if a stream is not consumed immediately or if the pipeline may short-circuit:

~~~java
try (var processes = ProcessHandle.allProcesses()) {
    processes.forEach(handle -> System.out.println(handle.pid()));
}
~~~

## 14. Security and Access Control

### 14.1. Process metadata can be sensitive

Command lines and arguments can contain:

- Access tokens.
- Database URLs or passwords.
- Private file paths.
- User identifiers.
- Query text or business parameters.

Collect only necessary fields. Redact before logging and restrict access to process data.

### 14.2. Never execute input data as commands

Use `ProcessBuilder` with separate executable and arguments. Validate input against expected allowlists/formats. Avoid shell command interpolation.

### 14.3. Process control permissions

A JVM does not necessarily have permission to observe or terminate every process. Respect user boundaries, container namespaces, OS permissions, and operational policies. `SecurityException` or `Optional.empty()` must be handled as expected outcomes.

### 14.4. ProcessHandle is not a sandbox

`ProcessHandle` is a process observation and control API. It does not isolate untrusted code and does not replace containers, OS accounts, sandboxes, or process isolation.

## 15. Practice: Tracking Child Exit Asynchronously

The following example spawns a child process, registers an exit callback, and continues parent work:

~~~java
Process process = new ProcessBuilder(command, argument).start();
ProcessHandle child = process.toHandle();

child.onExit().thenAccept(exited -> {
    System.out.println("child exited: " + exited.pid());
});

System.out.println("parent continues other work");
~~~

In real applications, the callback should:

- Avoid long blocking work on the completion thread.
- Record results and correlation ID.
- Close/release related streams, files, and resources.
- Retrieve the exit code from `Process` if needed.
- Update the worker's state machine.

To combine the callback with the exit code:

~~~java
process.onExit().thenAccept(completed -> {
    int exitCode = completed.exitValue();
    System.out.println("exit code = " + exitCode);
});
~~~

## 16. Supervisor Design Pattern for Child Processes

A service managing worker processes should define a clear state machine:

~~~text
STOPPED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +---- exit unexpectedly ----> FAILED
   |
   +---- shutdown requested ---> STOPPING
                                  |
                         +--------+--------+
                         |                 |
                    exits in time      timeout
                         |                 |
                         v                 v
                      STOPPED        FORCE_STOPPING
                                           |
                                           v
                                        STOPPED
~~~

The supervisor should manage:

- Validated command and arguments.
- Working directory and environment.
- `ProcessHandle`/PID and start time.
- stdout/stderr routing.
- Startup timeout and worker readiness protocol.
- Exit code and restart policy.
- Graceful shutdown and force timeout.
- Restart counts, backoff, and circuit breaker.

Never infinitely restart a crash-looping worker. Cap retries and record the root cause.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ProcessHandle.Info` missing command | OS does not expose it or restricted permissions | Handle `Optional.empty()` |
| `ProcessHandle.of(pid)` returns empty | PID does not exist or is not observable | Verify namespace and process lifecycle |
| `children()` misses expected process | Process exited, not a direct child, or snapshot timing | Check `descendants()` and OS process tree |
| Parent hangs waiting on child | Child waiting on stdin or blocked writing pipe | Close stdin or drain stdout/stderr |
| `waitFor` never returns | Child has not exited | Use timeout and diagnose child |
| `exitValue` throws `IllegalThreadStateException` | Process still alive | Wait for `waitFor` or `onExit` |
| `destroy` fails to stop child | OS/child does not handle normal termination or lacks permission | Wait grace period, verify, force per policy |
| Logs leak tokens | Logging raw `commandLine`/`arguments` | Redact and minimize metadata |
| Wrong process killed | PID reuse or matching by name only | Verify start time, command, owner, and ownership |
| Descendants stay alive after parent exit | Child detached or process tree changed | Manage child lifecycles and OS-specific process groups if needed |

## 18. Practice Checklist

- Retrieved the PID and metadata of the current process.
- Read `ProcessHandle.Info` using `Optional`.
- Distinguished `command`, `arguments`, and `commandLine`.
- Noted sensitive metadata risks.
- Observed parent, children, and descendants.
- Understood `allProcesses` reflects only observable processes.
- Spawned a child using `ProcessBuilder`.
- Obtained `ProcessHandle` via `Process.toHandle()`.
- Drained stdout/stderr without causing pipe deadlock.
- Waited for child via `waitFor` and read exit code.
- Tracked exit via `onExit`.
- Tested timeout and graceful/force termination in the lab.
- Handled PID reuse and races between `isAlive` and subsequent actions.
- Inspected the process tree at the OS level.
- Identified permission and container boundaries.
- Documented process ownership and shutdown policy.

## Conclusion

`ProcessHandle` extends the Java runtime API from managing only application-created child processes to observing and controlling operating system processes. It provides PID, metadata, parent/child relationships, descendants, liveness state, and `onExit`. `Process` remains necessary when exchanging stdin/stdout/stderr, waiting for child processes, and retrieving exit codes.

In implementation, handle metadata as `Optional`, enforce access control, protect sensitive command lines, and never treat a PID as a durable identifier. The process tree can change between snapshot and action; therefore, manage application-owned child processes with explicit ownership, timeouts, graceful shutdown, and state verification. Use `ProcessBuilder` with separate arguments, always drain or redirect output, and terminate only properly verified target processes.
