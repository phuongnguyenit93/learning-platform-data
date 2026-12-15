# Snapshots, Process Termination, and PID Reuse

## Objectives

After this lesson, you can:

- Distinguish `ProcessHandle` from the `ProcessHandle.Info` information snapshot.
- Understand when `info()` collects data and why metadata fields may be absent.
- Track process termination using `onExit()` rather than relying solely on a single `isAlive()` check.
- Explain why a PID can be reused by the operating system after the old process exits.
- Avoid confusing a new process with the same PID with a previously observed process.

## 1. ProcessHandle and ProcessHandle.Info Are Two Different Things

Java 9 added the Process API in `java.lang.ProcessHandle`. This API allows retrieving the PID, checking status, reading some information, and tracking when a process exits.

Two concepts must be distinguished:

- **`ProcessHandle`** represents a specific process that the program is observing. Operations such as `pid()`, `isAlive()`, and `onExit()` provide information about the numeric identifier and lifecycle of the process.
- **`ProcessHandle.Info`** is a metadata snapshot obtained when calling `handle.info()`. It describes the information that the runtime could retrieve at the time of the query.

Example:

~~~java
ProcessHandle handle = ProcessHandle.current();
long pid = handle.pid();

ProcessHandle.Info snapshot = handle.info();
~~~

The `snapshot` variable is not a live, continuously updating window of data. If the process changes state or exits afterward, the previously obtained `Info` object still represents the initial observation. To observe again, call `info()` another time; the new call may return different values or less information if the process has exited.

Holding a snapshot does not keep the process alive, does not prevent the operating system from reusing the PID, and does not make the information current data.

## 2. Metadata in Info Is Optional

`ProcessHandle.Info` provides several metadata fields:

| Method | Information |
|---|---|
| `command()` | Path or name of the executable |
| `commandLine()` | Executable command along with parameters as a string |
| `arguments()` | Arguments passed to the executable |
| `startInstant()` | Time the process started |
| `totalCpuDuration()` | CPU time used |
| `user()` | User owning the process |

These methods return `Optional`, for example:

~~~java
ProcessHandle.Info info = handle.info();

Optional<String> command = info.command();
Optional<String> commandLine = info.commandLine();
Optional<String[]> arguments = info.arguments();
Optional<Instant> start = info.startInstant();
Optional<Duration> cpu = info.totalCpuDuration();
Optional<String> user = info.user();
~~~

A field may be `Optional.empty()` because the operating system does not provide that information, the runtime cannot access it, the process has exited, or the implementation does not support the corresponding field. Do not assume all fields have values.

Check the `Optional` before using it:

~~~java
String executable = info.command().orElse("<unavailable>");

info.startInstant().ifPresent(
        instant -> System.out.println("Started at: " + instant));
~~~

Do not call `get()` blindly. Also do not use a single optional metadata field as sole proof that a PID still represents the same process.

Command-line and argument information can contain paths, account names, or sensitive data passed in by the application. Only log necessary fields; avoid accidentally logging tokens, passwords, or secrets present in command-line parameters.

## 3. A Snapshot Can Persist After the Process Exits

You can retrieve information before a process exits and continue using the snapshot after receiving the exit notification:

~~~java
ProcessHandle handle = process.toHandle();

ProcessHandle.Info beforeExit = handle.info();
Optional<String> commandAtCapture = beforeExit.command();
Optional<Instant> startAtCapture = beforeExit.startInstant();

handle.onExit().join();

// The two Optionals above still hold the previously captured values.
System.out.println(commandAtCapture.orElse("<unavailable>"));
System.out.println(startAtCapture.orElse(null));
~~~

Captured values do not automatically change to post-exit state. This is useful when you need to save metadata for logging or later investigation.

However, a snapshot only contains the fields the runtime provided at query time. If a field is empty, keeping the object longer will not make that field appear. If you need to store history, proactively copy the necessary values into your application's data structures.

## 4. Tracking Termination with onExit

`ProcessHandle.onExit()` returns a `CompletableFuture<ProcessHandle>`. The future completes when the represented process exits:

~~~java
CompletableFuture<ProcessHandle> exitFuture = handle.onExit();

exitFuture.thenAccept(exited -> {
    System.out.println("Process ended: " + exited.pid());
});
~~~

You can use `join()` to wait in synchronous examples or combine with callbacks to continue processing asynchronously.

Comparison with `isAlive()`:

~~~java
if (handle.isAlive()) {
    // The process is alive at the moment of checking.
}
~~~

`isAlive()` is only a point-in-time observation. The process may exit immediately after the method returns `true`. Therefore, check-then-act code can encounter a race condition:

1. Thread A checks `isAlive()` and gets `true`.
2. The process exits.
3. Thread A proceeds to perform an action based on the stale assumption.

`onExit()` is appropriate when you need to know the process has exited. It does not turn other check-and-act operations into an atomic transaction, nor does it guarantee the process stays alive after a callback runs.

## 5. PIDs Can Be Reused

A PID is a number assigned by the operating system to a process. A PID is usually unique while a process exists, but after the process exits, the operating system may reassign the same number to another process.

Example of a possible sequence:

| Time | Event |
|---|---|
| T1 | Process A runs with PID 4200 |
| T2 | A exits |
| T3 | Operating system reuses PID 4200 for Process B |
| T4 | Application calls `ProcessHandle.of(4200)` |

At T4, `ProcessHandle.of(4200)` may return the handle of B. Having the same PID does not prove it is still A.

~~~java
long oldPid = oldHandle.pid();

// After oldHandle has exited, the PID may have been reused.
Optional<ProcessHandle> currentOwner = ProcessHandle.of(oldPid);
~~~

`ProcessHandle.of(pid)` only looks up the process currently holding that PID at call time. If the `Optional` has a value, that does not prove the found process is the same process previously observed.

Do not use a PID as a long-term identifier in a database, job queue, or cache to identify a process across multiple points in time. Do not delay a dangerous action and then only look up again by an old PID.

## 6. How to Combine PID with Other Information?

If you need to correlate processes in logs or monitoring systems, you can store additional metadata:

- PID to aid lookup and log reading.
- `startInstant()` if provided by the runtime, helping distinguish two uses of the same PID at different times.
- Command or command line if permitted to store and genuinely needed.
- An application-generated identifier if the application controls the child process.

Combining a PID with the start time is a useful correlation signal, but should not be treated as a globally guaranteed unique identifier. `startInstant()` is `Optional` and its precision depends on the OS/implementation. If you need durable identification, use an application-level ID or random token received by the child process via arguments or an IPC channel.

If the application launches a process itself using `ProcessBuilder`, keep the `Process` or `ProcessHandle` obtained from that launch and monitor `onExit()`. Do not reconstruct the association with the old process solely by calling `ProcessHandle.of(pid)` after it has exited.

## 7. Complete Example: Capturing a Snapshot Then Waiting for the Child Process to Exit

Create file **ProcessSnapshotDemo.java**:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Instant;
import java.util.Locale;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

public class ProcessSnapshotDemo {

    private static String javaExecutable() {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .contains("win");

        Path executable = Paths.get(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java");

        return executable.toString();
    }

    public static void main(String[] args) throws Exception {
        Process child = new ProcessBuilder(javaExecutable(), "-version")
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start();

        ProcessHandle handle = child.toHandle();
        long pidAtStart = handle.pid();

        // Capture metadata before the process exits.
        ProcessHandle.Info snapshot = handle.info();
        Optional<String> commandAtStart = snapshot.command();
        Optional<Instant> startAtStart = snapshot.startInstant();

        // Register termination tracking.
        CompletableFuture<ProcessHandle> exitFuture = handle.onExit();
        ProcessHandle exitedHandle = exitFuture.join();

        System.out.println("snapshot captured = " + (snapshot != null));
        System.out.println("pid positive = " + (pidAtStart > 0));
        System.out.println("command metadata available = "
                + commandAtStart.isPresent());
        System.out.println("start instant available = "
                + startAtStart.isPresent());
        System.out.println("child exit code = " + child.exitValue());
        System.out.println("alive after onExit = " + handle.isAlive());
        System.out.println("onExit handle has original pid = "
                + (exitedHandle.pid() == pidAtStart));

        // The captured snapshot and Optionals can still be read.
        System.out.println("captured command Optional retained = "
                + (commandAtStart != null));
        System.out.println("captured start Optional retained = "
                + (startAtStart != null));
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out ProcessSnapshotDemo.java
java -cp out ProcessSnapshotDemo
~~~

In a typical Java environment, output looks like:

~~~text
snapshot captured = true
pid positive = true
command metadata available = true
start instant available = true
child exit code = 0
alive after onExit = false
onExit handle has original pid = true
captured command Optional retained = true
captured start Optional retained = true
~~~

The two lines `command metadata available` and `start instant available` depend on the operating system, access permissions, and implementation; they may be `false`. The remaining lines confirm that the snapshot was captured before waiting, the child process exited, and the future returned the handle of the process just tracked.

The example runs `java -version` using the executable in `java.home`, so it does not depend on a specific shell. The child process's output is redirected so it does not mix with test output.

## 8. Safe Practice Rules

- Take a snapshot early if you need to store metadata of a short-lived process.
- Always check `Optional`; do not assume command, arguments, start time, CPU duration, or user are always available.
- Use `onExit()` when reacting to termination events; avoid continuous polling loops.
- Treat `isAlive()` as an observation that can become stale immediately after returning.
- Do not use a PID as a long-term identifier after a process exits.
- Use an application-level ID when durable correlation across logs, databases, and multiple launches is needed.
- Consider sensitive data before storing command lines or arguments.
- Do not assume holding `ProcessHandle.Info` keeps a process alive or prevents a PID from being reassigned.

## 9. Common Mistakes

### Thinking Info Is Live Data

`Info` is a snapshot. To obtain a fresh observation, call `handle.info()` again and still accept that `Optional` fields may be empty.

### Calling Optional.get() Without Checking

Process information may be restricted by the operating system or access permissions. Use `orElse`, `ifPresent`, or check `isPresent()`.

### Using an Old PID After the Process Exits

A PID may be assigned to another process. A subsequent `ProcessHandle.of(pid)` call may find the new process.

### Assuming isAlive() Guarantees the Process Remains Alive in the Next Step

State can change immediately after the check. Design error handling and race-condition handling around the actual action.

### Treating startInstant as an Absolute Identifier

This field may be absent and its precision varies by environment. Use it to assist correlation, not to replace an application identifier.

### Assuming onExit() Keeps the Process Alive

The future only notifies when the process exits. It does not extend the process's lifetime and does not make a PID safely reusable as an identifier.

## 10. Checklist

- [ ] Distinguished `ProcessHandle` from `ProcessHandle.Info`.
- [ ] Understood that `Info` is a snapshot at the time `info()` is called.
- [ ] Checked `Optional` before reading metadata.
- [ ] Saved necessary fields before short-lived processes exit.
- [ ] Used `onExit()` to monitor termination when appropriate.
- [ ] Treated `isAlive()` as an instantaneous observation subject to races.
- [ ] Understood that PIDs can be reused after a process exits.
- [ ] Avoided using a standalone PID as a long-term identifier.
- [ ] Considered application-level IDs and sensitive data in command lines.
- [ ] Compiled and ran the example with Java 9+.
