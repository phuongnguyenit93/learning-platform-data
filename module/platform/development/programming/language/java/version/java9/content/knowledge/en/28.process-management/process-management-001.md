# ProcessHandle and Process ID (PID) in Java

## 1. What Is ProcessHandle?

`ProcessHandle` is a Java 9 API used to identify, observe, and send control requests to an operating system process. Each `ProcessHandle` represents a process and provides the process identifier (PID), liveness state, process information, parent/child relationships, and process termination operations.

The core APIs reside in `java.lang`, so no import is needed:

- `ProcessHandle.current()`: gets the handle of the current Java process.
- `ProcessHandle.of(pid)`: looks up a handle by PID and returns an `Optional`.
- `ProcessHandle.allProcesses()`: gets a `Stream` of processes visible to the current application.
- `handle.pid()`: gets the PID of type `long`.
- `handle.info()`: gets descriptive information about the process.
- `handle.parent()`, `children()`, `descendants()`: access process relationships.
- `handle.onExit()`: receives an asynchronous notification when the process terminates.
- `handle.destroy()` and `destroyForcibly()`: send a request to terminate the process.

`ProcessHandle` is useful when an application needs to track child processes, display a PID, check whether a process is still running, monitor a process tree, or wait for a process to exit without blocking a thread in a continuous polling loop.

## 2. What Is a PID and Getting the Current PID

A PID (process identifier) is a numeric identifier assigned by the operating system to a process. In Java, a PID has type `long`, so you should not cast it to `int` without a specific reason.

Getting the PID of the current JVM process:

~~~java
long pid = ProcessHandle.current().pid();

System.out.println("Current PID: " + pid);
~~~

`current()` always returns the `ProcessHandle` of the process running the code. `pid()` returns the corresponding process identifier on the operating system.

A PID is useful for:

- Displaying the process in logs or monitoring dashboards.
- Correlating the application with operating system process management tools.
- Finding a process whose PID is already known.
- Recording child processes launched by the application.

A PID is not a durable identifier for the entire system lifetime. After a process terminates, the operating system may reuse the same PID for another process. You should not store a PID long-term and assume that a later lookup will still point to the exact original process.

## 3. Finding a ProcessHandle by PID

`ProcessHandle.of(long pid)` returns `Optional<ProcessHandle>`. The `Optional` has a value when the corresponding process exists and is visible; if not found or inaccessible, the result may be empty.

~~~java
long pid = 12345L;

ProcessHandle.of(pid).ifPresentOrElse(
    handle -> System.out.println("Process is alive: " + handle.isAlive()),
    () -> System.out.println("Process not found or not visible")
);
~~~

If you want to handle it explicitly:

~~~java
Optional<ProcessHandle> optionalHandle = ProcessHandle.of(pid);

if (optionalHandle.isPresent()) {
    ProcessHandle handle = optionalHandle.orElseThrow();
    System.out.println("PID: " + handle.pid());
    System.out.println("Alive: " + handle.isAlive());
}
~~~

You should not call `get()` directly without checking the `Optional`. Use `ifPresent`, `ifPresentOrElse`, or `orElseThrow` to make the case where the PID has no handle explicit.

A PID may have terminated or been reused between lookup and operation. Obtaining a handle does not guarantee the process remains alive at every subsequent moment; check `isAlive()` right before the required operation and handle the case where the process has already exited.

## 4. Distinguishing Process and ProcessHandle

These two types are related but serve two different purposes.

| Type | Role |
|---|---|
| Process | Represents a process launched by the application, providing input/output/error streams, `waitFor()`, `exitValue()`, and waiting or termination operations |
| ProcessHandle | Represents an operating system process, providing PID, information, process relationships, status, and control operations |

When launching a process with `ProcessBuilder`, you can convert from `Process` to `ProcessHandle`:

~~~java
Process process = new ProcessBuilder("java", "-version").start();

long pid = process.pid();
ProcessHandle handle = process.toHandle();

System.out.println("PID: " + pid);
System.out.println("Same PID: " + (pid == handle.pid()));
~~~

`Process.pid()` and `Process.toHandle()` have been available since Java 9. `ProcessHandle` does not provide stdin, stdout, or stderr streams; if you need to read output or write input for a child process, continue using the `Process` object.

`ProcessHandle.current()` gets the current JVM process. `Process.toHandle()` gets the handle of a process that the application launched. Choose the API depending on whether you need to manage I/O streams or observe and control processes at the operating system level.

## 5. Reading Information with ProcessHandle.Info

`handle.info()` returns `ProcessHandle.Info`, containing obtainable information about the process. Its methods return `Optional` because the operating system or access permissions may not provide every field.

Some information fields:

| Method | Meaning |
|---|---|
| command() | Path or name of the executable program |
| commandLine() | Command line that launched the process |
| arguments() | Array of arguments of the process |
| startInstant() | Start time |
| totalCpuDuration() | Total CPU time used |
| user() | User owning the process |

Example:

~~~java
ProcessHandle handle = ProcessHandle.current();
ProcessHandle.Info info = handle.info();

info.command().ifPresent(command ->
    System.out.println("Command: " + command)
);

info.startInstant().ifPresent(start ->
    System.out.println("Started: " + start)
);

info.totalCpuDuration().ifPresent(cpu ->
    System.out.println("CPU time: " + cpu)
);
~~~

Do not assume `command()`, `arguments()`, or `user()` always have a value. Check the `Optional` before using it. `Info` is a snapshot at the time of retrieval; if you need fresher state, call `info()` again.

`commandLine()` and `arguments()` may contain paths, account names, tokens, or sensitive data passed on the command line by the application. Avoid writing all of these fields to shared logs or exposing them to unauthorized viewers.

## 6. Parent, Child, and Process Tree Relationships

`ProcessHandle` supports accessing process relationships:

- `parent()`: `Optional` containing the parent process if present and visible.
- `children()`: `Stream` of direct child processes.
- `descendants()`: `Stream` of child and descendant processes in the process tree.

Getting the PID of the parent process:

~~~java
ProcessHandle.current().parent()
    .ifPresent(parent -> System.out.println("Parent PID: " + parent.pid()));
~~~

Listing direct child processes:

~~~java
ProcessHandle.current().children()
    .forEach(child -> System.out.println("Child PID: " + child.pid()));
~~~

Listing descendant processes:

~~~java
ProcessHandle.current().descendants()
    .forEach(descendant ->
        System.out.println("Descendant PID: " + descendant.pid())
    );
~~~

`children()` only includes direct children. `descendants()` traverses the entire subtree beneath the current process. If you need to process the whole tree, clearly define the order and policy for when a process terminates during traversal.

Process streams reflect the observable state at creation time and are not an atomic snapshot of the entire system. Processes may terminate or the process tree may change while being processed. Always check `isAlive()` before critical actions and handle the case where a handle is no longer active.

## 7. Listing Processes with allProcesses()

`ProcessHandle.allProcesses()` returns a `Stream` of `ProcessHandle` instances visible to the current process:

~~~java
ProcessHandle.allProcesses()
    .limit(20)
    .forEach(handle ->
        System.out.println(
            handle.pid() + " " + handle.info().command().orElse("unknown")
        )
    );
~~~

The example limits to 20 elements to avoid printing the entire process list. If you need to count visible processes:

~~~java
long count = ProcessHandle.allProcesses().count();
System.out.println("Visible process count: " + count);
~~~

The list depends on the operating system and access permissions. Not every process on the machine necessarily appears. The count and state of processes can change even during traversal; do not use this list as a consistent snapshot for making critical decisions.

Listing and reading process information may be restricted by the platform or execution environment. Handle `UnsupportedOperationException` when deploying on environments without full support, and do not assume every metadata field is available.

## 8. Monitoring Process Termination with onExit()

`onExit()` returns a `CompletableFuture<ProcessHandle>`. The future completes when the process terminates. This is an asynchronous waiting mechanism, allowing the application to continue doing other work while the child process runs.

~~~java
Process process = new ProcessBuilder("java", "-version").start();
ProcessHandle handle = process.toHandle();

handle.onExit().thenAccept(exited -> {
    System.out.println("Exited PID: " + exited.pid());
    System.out.println("Still alive: " + exited.isAlive());
});
~~~

If you need to wait immediately on the current thread:

~~~java
ProcessHandle exited = handle.onExit().join();
System.out.println("Process ended: " + !exited.isAlive());
~~~

`join()` blocks the calling thread until the `Future` completes. In UI or server applications, prefer `thenAccept`, `thenApply`, or an appropriate asynchronous mechanism instead of blocking the main processing thread.

`Process` also has `onExit()`, which returns `CompletableFuture<Process>`. Use `Process.onExit()` if you need to continue working with the `Process` object, such as reading `exitValue()`. Use `ProcessHandle.onExit()` if you need the result as the handle of the exited process.

`onExit()` is also useful when a process might terminate before registering the callback: the `Future` will complete according to the process state, so you do not need to write a polling loop with `isAlive()`.

## 9. Sending a Process Termination Request

`ProcessHandle` provides two operations:

- `destroy()`: sends a request to terminate the process. Whether normal termination occurs depends on the implementation and operating system.
- `destroyForcibly()`: sends a request for forcible termination.

`supportsNormalTermination()` indicates whether `destroy()` is capable of terminating the process normally. If it returns `false`, `destroy()` may have an effect equivalent to `destroyForcibly()` on that implementation.

~~~java
ProcessHandle handle = ProcessHandle.of(pid).orElseThrow();

if (handle.isAlive()) {
    boolean normalSupported = handle.supportsNormalTermination();
    System.out.println("Normal termination supported: " + normalSupported);

    boolean requestAccepted = handle.destroy();
    System.out.println("Termination request accepted: " + requestAccepted);
}
~~~

If you need to request forcible termination:

~~~java
if (handle.isAlive()) {
    boolean requestAccepted = handle.destroyForcibly();
    System.out.println("Force request accepted: " + requestAccepted);
}
~~~

The `boolean` value indicates whether the request was successfully sent according to the implementation; it does not assert that the process has disappeared immediately when the method returns. Use `onExit()` to wait for completion or check `isAlive()` afterward.

Only send termination requests to processes that the application has permission to manage. You should not terminate a PID merely because it appears in a list; the PID may have been reused and the current process may no longer be the process the application intended to handle.

## 10. Complete Example: Getting PID and Waiting for a Child Process

The example creates a child Java process using `ProcessBuilder`, obtains its `ProcessHandle`, registers `onExit()`, and reads the exit code after the process terminates. The program uses the Java executable path under `java.home` so it runs on Windows, Linux, and macOS.

**File ProcessHandleDemo.java:**

~~~java
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;

public class ProcessHandleDemo {
    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--child")) {
            return;
        }

        ProcessHandle current = ProcessHandle.current();
        long currentPid = current.pid();

        System.out.println("current pid positive: " + (currentPid > 0));
        System.out.println("lookup current pid: "
                + ProcessHandle.of(currentPid).isPresent());
        System.out.println("current alive: " + current.isAlive());

        String osName = System.getProperty("os.name").toLowerCase(Locale.ROOT);
        String javaName = osName.contains("win") ? "java.exe" : "java";
        String javaExecutable = Path.of(
                System.getProperty("java.home"), "bin", javaName).toString();

        Process child = new ProcessBuilder(
                javaExecutable,
                "-cp",
                System.getProperty("java.class.path"),
                ProcessHandleDemo.class.getName(),
                "--child")
                .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                .redirectError(ProcessBuilder.Redirect.DISCARD)
                .start();

        try {
            ProcessHandle childHandle = child.toHandle();
            System.out.println("child pid positive: " + (childHandle.pid() > 0));

            CompletableFuture<ProcessHandle> exit = childHandle.onExit();
            ProcessHandle exited = exit.join();

            System.out.println("child exited: " + !exited.isAlive());
            System.out.println("child exit code: " + child.exitValue());
        } finally {
            if (child.isAlive()) {
                child.destroyForcibly();
                child.waitFor();
            }
        }
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all ProcessHandleDemo.java
java ProcessHandleDemo
~~~

Output:

~~~text
current pid positive: true
lookup current pid: true
current alive: true
child pid positive: true
child exited: true
child exit code: 0
~~~

The PID lines only check that the PID is positive rather than printing specific numbers because PIDs change across runs. The child process exits normally, so the exit code is 0. The `finally` block ensures a forcible stop request is sent and waited upon if the child process is still running due to an error during processing.

`Process` does not implement `AutoCloseable`, so do not use `Process` directly in `try-with-resources`. Manage the process lifecycle using `waitFor()`, `onExit()`, `destroy()`, or `destroyForcibly()`, and handle I/O streams as needed.

## 11. Limitations and Common Mistakes

- **Casting PID from `long` to `int`:** may lose data. Keep the `long` type when storing and passing PIDs.
- **Treating PID as a permanent identifier:** the operating system may reuse a PID after a process exits. Do not use an old PID to terminate a process after a delay without verification.
- **Assuming `ProcessHandle.of` always has a value:** the PID might not exist or the process might not be visible. Handle `Optional.empty()`.
- **Assuming `Info` is always complete:** `command`, `arguments`, `user`, and timestamps may not be provided. Check the `Optional`.
- **Confusing `children` with `descendants`:** `children` only includes direct children; `descendants` includes all lower generations as well.
- **Assuming `destroy()` always terminates normally:** behavior depends on the operating system. Check `supportsNormalTermination()` and monitor `onExit()`.
- **Assuming `destroyForcibly()` completes immediately:** it is still a termination request. Wait on `onExit()` or check `isAlive()`.
- **Continuous polling with `isAlive()`:** wastes CPU and is hard to control. Prefer `onExit()` when you need to know when a process ends.
- **Assuming `allProcesses` is an immutable system-wide list:** the result only includes visible processes and can change during traversal.
- **Logging `commandLine` or `arguments`:** these fields may contain sensitive information. Collect and display them only when there is a valid reason and appropriate permissions.
- **Confusing `Process` with `ProcessHandle`:** `Process` manages I/O and the exit code of a launched process; `ProcessHandle` provides the PID, metadata, and process control.

## 12. Choosing the API by Need

| Need | API |
|---|---|
| Get the PID of the current JVM | ProcessHandle.current().pid() |
| Find a process by PID | ProcessHandle.of(pid) |
| Check if a process is still running | isAlive() |
| Read metadata | info() |
| Get the parent process | parent() |
| Get direct child processes | children() |
| Get all descendants | descendants() |
| List visible processes | allProcesses() |
| Wait asynchronously for process exit | onExit() |
| Send a termination request | destroy() |
| Send a forcible termination request | destroyForcibly() |
| Convert from `Process` to `ProcessHandle` | Process.toHandle() |
| Get PID from `Process` | Process.pid() |

## 13. Key Takeaways

`ProcessHandle` is a Java 9 API for working with operating system processes. Use `pid()` to get the PID, `current()` to get the current JVM process, `of()` to look up a process by PID, and `info()` to read metadata as `Optional`. `parent()`, `children()`, and `descendants()` help track the process tree; `onExit()` enables asynchronous waiting. `destroy()` and `destroyForcibly()` only send termination requests, so check state and wait for the process to actually exit. PIDs can be reused, metadata can be incomplete, and process lists depend on the platform and access permissions.
