# Parent, Child, and Process Tree Relationships in Java

Java 9 added the Process API to observe and control processes at the operating system level. At the center of the new API is `ProcessHandle`: an object representing a running process that can provide its PID, process information, relationships with parent/child processes, liveness state, exit events, and stop request operations.

A Java program can create a process with `ProcessBuilder`, get its handle via `Process.toHandle()`, and then observe the process tree using `parent()`, `children()`, and `descendants()`. These APIs are useful when running external tools, managing worker processes, monitoring child processes, or diagnosing applications that launch multiple processes.

## 1. Distinguishing Process and ProcessHandle

These two types are related but serve two different purposes:

- `Process` represents a process launched by the Java program. It supports interacting with the process's input/output streams, waiting for termination, getting the exit code, and requesting termination.
- `ProcessHandle` represents a process at the operating system level. It provides the PID, process information, parent/child relationships, and monitoring or control operations.

Example of creating a process and getting its handle:

~~~java
Process process = new ProcessBuilder("java", "-version").start();
ProcessHandle handle = process.toHandle();

System.out.println("pid=" + handle.pid());
System.out.println("alive=" + handle.isAlive());
~~~

`Process.toHandle()` and most of the `ProcessHandle` API were added in Java 9. A handle helps observe a process even when it was not created by the current `Process` object, provided that the process exists and is accessible under operating system permissions.

Do not treat a PID as a permanent identifier. The operating system can reuse a PID after a process exits. A handle is bound to a specific process; looking up again by PID at a different time may lead to a different process if the PID has been reused.

## 2. Getting a ProcessHandle and PID

There are several common ways to obtain a handle:

### Handle of the Current JVM

~~~java
ProcessHandle current = ProcessHandle.current();

long pid = current.pid();
boolean alive = current.isAlive();
~~~

`current()` returns the handle of the process running the JVM. `pid()` returns the PID assigned by the operating system; the return type is `long`, not `int`.

### Lookup by PID

~~~java
Optional<ProcessHandle> found = ProcessHandle.of(pid);

found.ifPresent(handle ->
    System.out.println("alive=" + handle.isAlive())
);
~~~

`of(pid)` returns an `Optional`. If the corresponding process is not found or cannot be accessed, the result may be an empty `Optional`. The lookup can also be denied by access permissions or operating system policies.

Do not merely check a PID and assume the process is still the same process in a subsequent operation. A process can terminate between two checks; this is a normal race condition when monitoring processes.

### Getting a Handle from Process

~~~java
Process process = new ProcessBuilder("some-command").start();
ProcessHandle handle = process.toHandle();
~~~

This is the appropriate approach when the program creates a process itself with `ProcessBuilder` and wants to use additional `ProcessHandle` APIs.

## 3. Parent and Child Relationships

A process created by another process usually has a parent/child relationship at the operating system level. `ProcessHandle` provides three methods to observe this relationship:

| Method | Return Value | Meaning |
|---|---|---|
| `parent()` | `Optional<ProcessHandle>` | Parent process if determinable |
| `children()` | `Stream<ProcessHandle>` | Direct child processes |
| `descendants()` | `Stream<ProcessHandle>` | All descendant processes at lower levels |

### parent(): Finding the Parent Process

~~~java
ProcessHandle.current().parent().ifPresent(parent -> {
    System.out.println("parent pid=" + parent.pid());
});
~~~

The result is an `Optional` because the parent process cannot always be determined or accessed. The parent process may have already exited, the process may have been launched by a special operating system mechanism, or access permissions may restrict the information.

Do not assume `parent()` always has a value. Always handle the empty `Optional` case.

### children(): Direct Child Processes

~~~java
ProcessHandle current = ProcessHandle.current();

current.children().forEach(child ->
    System.out.println("child pid=" + child.pid())
);
~~~

`children()` only returns direct child processes of the current process. If process A creates B and B creates C, then B is a child of A; C is a descendant of A but not a direct child of A.

### descendants(): All Descendants

~~~java
ProcessHandle.current().descendants().forEach(descendant ->
    System.out.println("descendant pid=" + descendant.pid())
);
~~~

`descendants()` includes children, grandchildren, and deeper levels in the process tree. This `Stream` does not include the root process itself.

Example structure:

~~~text
JVM A
└── Process B
    ├── Process C
    │   └── Process E
    └── Process D
~~~

For JVM A:

- `children()` contains B.
- `descendants()` contains B, C, D, and E.

The order of elements in the `Stream` is not a guarantee of tree traversal order. If you need to sort by PID, start time, or custom criteria, collect and sort by those criteria.

## 4. Snapshots and Process Tree Changes

`children()` and `descendants()` provide a snapshot of process relationships at the time of query. This is not a continuous subscription tracking every change to the tree.

This leads to several consequences:

- New processes created after taking the snapshot may not appear in the received `Stream`.
- A process may exit before the program finishes handling its handle.
- Parent/child relationships can change when a process exits or the operating system reassigns orphan processes.
- Listing processes and acting on each process is not an atomic transaction.

For example, a process may be alive when the list is retrieved yet exit right before `info()` or `destroy()` is called. Therefore, monitoring code must tolerate changing state and handle results/exceptions on each operation.

Do not keep a list of `ProcessHandle` instances in memory and assume it always reflects the current process tree. When you need a fresh snapshot, call `children()` or `descendants()` again.

## 5. Getting Information with ProcessHandle.Info

`ProcessHandle.info()` returns a `ProcessHandle.Info` object containing accessible information about the process:

~~~java
ProcessHandle.Info info = handle.info();

Optional<String> command = info.command();
Optional<String> commandLine = info.commandLine();
Optional<String[]> arguments = info.arguments();
Optional<Instant> start = info.startInstant();
Optional<Duration> cpu = info.totalCpuDuration();
Optional<String> user = info.user();
~~~

Main information fields:

| Method | Information |
|---|---|
| `command()` | Path or name of the executable program |
| `commandLine()` | Command line used to launch the process |
| `arguments()` | Arguments passed to the program |
| `startInstant()` | Time the process started |
| `totalCpuDuration()` | Total CPU time used |
| `user()` | User owning the process |

Each value is returned as an `Optional`. The operating system, access permissions, how the process was launched, and information availability can cause some fields to have no value. Do not call `get()` blindly.

Safe handling example:

~~~java
ProcessHandle.Info info = handle.info();

String command = info.command().orElse("<unavailable>");
String user = info.user().orElse("<unknown>");

System.out.println("command=" + command);
System.out.println("user=" + user);
~~~

Command-line and argument information can contain sensitive data passed in by the application, such as tokens or passwords. Avoid writing full command lines/arguments to public logs; collect only the fields truly needed and mask sensitive data.

## 6. Listing Visible Processes

`ProcessHandle.allProcesses()` returns a `Stream` of processes visible to the current process:

~~~java
ProcessHandle.allProcesses()
    .forEach(handle ->
        System.out.println(handle.pid())
    );
~~~

This is a useful way to build process observation tools. However, do not treat the result as an absolute list of every process on the machine:

- Operating system permissions can limit which processes are visible.
- Processes can exit while the program is traversing.
- New processes can appear after the snapshot is created.
- Detailed information for some processes may be inaccessible.

When you only need to filter processes by an available property:

~~~java
List<ProcessHandle> javaProcesses = ProcessHandle.allProcesses()
    .filter(handle -> handle.info().command()
        .map(command -> command.toLowerCase().contains("java"))
        .orElse(false))
    .collect(Collectors.toList());
~~~

This snippet is only a filter on accessible command strings. Command names can vary by operating system or JDK installation, so do not use simple string checks as a security identification mechanism.

On machines with many processes, limit the collected information and avoid holding large snapshots longer than necessary.

## 7. Tracking Process Lifecycle with onExit()

`ProcessHandle.onExit()` returns a `CompletableFuture<ProcessHandle>`. The future completes when the process exits:

~~~java
ProcessHandle handle = process.toHandle();

handle.onExit().thenAccept(exited ->
    System.out.println("process ended: " + exited.pid())
);
~~~

This approach is useful when you want to execute a callback after the process exits without blocking the current thread with `waitFor()`.

You can wait for completion using:

~~~java
ProcessHandle exited = handle.onExit().get();
~~~

In production applications, set a timeout if you cannot wait indefinitely:

~~~java
handle.onExit().get(10, TimeUnit.SECONDS);
~~~

`onExit()` is the completion signal for a specific process. If a parent process exits, there is no guarantee that all child processes have also exited. To track each child process, keep its handle and monitor its corresponding future.

With a `Process` object, `waitFor()` remains useful when you need the exit code. You can combine them:

~~~java
Process process = new ProcessBuilder("some-command").start();
ProcessHandle handle = process.toHandle();

handle.onExit().get();
int exitCode = process.exitValue();
~~~

## 8. Requesting Process Termination

`ProcessHandle` provides:

- `destroy()`: requests process termination using the mechanism supported by the platform.
- `destroyForcibly()`: requests forcible termination.
- `supportsNormalTermination()`: indicates whether `destroy()` supports normal termination on the current platform.
- `isAlive()`: checks whether the process is alive at the time of calling.

Example:

~~~java
if (handle.isAlive()) {
    boolean normalSupported = handle.supportsNormalTermination();
    boolean requested = handle.destroy();

    System.out.println("normal termination supported="
        + normalSupported);
    System.out.println("termination requested=" + requested);
}
~~~

A `boolean` result of `true` from `destroy()` or `destroyForcibly()` does not mean the process has definitely terminated immediately. It is a request sent to the operating system; monitor `onExit()` or check `isAlive()` to know the subsequent state.

Do not immediately use `destroyForcibly()` on minor errors. Prefer sending a normal termination request, waiting for a reasonable period, and only then considering forcible termination according to the application's policy.

### Stopping One Process Does Not Mean Stopping the Entire Tree

Calling `destroy()` on a parent process provides no portable guarantee that all descendants will terminate. Behavior when a parent process stops and how the operating system handles child processes vary by platform.

If an application needs to stop an entire process tree it manages, it must retain handles of child processes, determine the list of descendants at stop time, send termination requests to each process, and wait for each process to finish. This list is still a snapshot and can miss newly spawned concurrent processes; application design should prevent spawning new processes before starting shutdown.

When stopping a tree, it is often necessary to handle deeper-level processes before the parent process to reduce the chance of the parent spawning more children during cleanup. This is an application management strategy, not an ordering guarantee of the `descendants` `Stream`.

## 9. Creating a Child Process with ProcessBuilder and Observing Relationships

`ProcessBuilder` remains the primary API for launching external programs:

~~~java
Process process = new ProcessBuilder(
    "java", "-version"
).start();

ProcessHandle child = process.toHandle();
~~~

From this handle, you can:

- Get the PID with `pid()`.
- Check status with `isAlive()`.
- View the parent process with `parent()`.
- Observe its child processes with `children()`.
- Track descendants with `descendants()`.
- Get information via `info()`.
- Wait for termination via `onExit()`.

Distinguish between direct children of the JVM and children created by those child processes. For example, JVM A creates process B; if B launches C, then C is a descendant of A, while C's direct parent is B.

If a program needs to manage a group of processes, design a dedicated lifecycle management class: store created handles, record states, handle timeouts, and stop according to policy. Do not rely solely on scanning `allProcesses()` to find processes created by the application, because other processes on the machine may share the same program name.

## 10. Runnable Java Example: Creating a Child and Inspecting the Process Tree

The following example launches a copy of itself in child mode. The parent JVM checks `parent`, `children`, `descendants`, and waits for the child to exit using `onExit()`.

~~~java
import java.io.File;
import java.util.concurrent.TimeUnit;

public class ProcessTreeExample {
    public static void main(String[] args) throws Exception {
        if (args.length == 1 && "--child".equals(args[0])) {
            Thread.sleep(3000);
            return;
        }

        ProcessHandle current = ProcessHandle.current();
        System.out.println("current alive=" + current.isAlive());
        System.out.println("current pid positive=" + (current.pid() > 0));

        boolean windows = System.getProperty("os.name")
            .toLowerCase().contains("win");
        String javaExecutable = System.getProperty("java.home")
            + File.separator + "bin" + File.separator
            + (windows ? "java.exe" : "java");

        Process child = new ProcessBuilder(
            javaExecutable,
            "-cp",
            System.getProperty("java.class.path"),
            ProcessTreeExample.class.getName(),
            "--child"
        ).start();

        ProcessHandle childHandle = child.toHandle();

        boolean parentMatches = childHandle.parent()
            .map(parent -> parent.pid() == current.pid())
            .orElse(false);
        System.out.println("child parent is current=" + parentMatches);

        boolean directChildListed = current.children()
            .anyMatch(handle -> handle.pid() == childHandle.pid());
        System.out.println("direct child listed=" + directChildListed);

        boolean descendantListed = current.descendants()
            .anyMatch(handle -> handle.pid() == childHandle.pid());
        System.out.println("descendant listed=" + descendantListed);

        childHandle.onExit().get(10, TimeUnit.SECONDS);
        System.out.println("child exited=" + !childHandle.isAlive());
        System.out.println("child exit code=" + child.exitValue());
    }
}
~~~

Save in `ProcessTreeExample.java`, compile, and run with Java 17 or later:

~~~shell
javac --release 9 -Xlint:all ProcessTreeExample.java
java ProcessTreeExample
~~~

Stdout output on a system allowing observation of child processes:

~~~text
current alive=true
current pid positive=true
child parent is current=true
direct child listed=true
descendant listed=true
child exited=true
child exit code=0
~~~

Explanation:

1. The current JVM obtains its handle with `ProcessHandle.current()`.
2. `ProcessBuilder` creates a child JVM running the same class in `--child` mode.
3. `Process.toHandle()` gets the handle of the child process.
4. `childHandle.parent()` confirms the child's parent process is the current JVM.
5. `current.children()` finds the direct child.
6. `current.descendants()` also contains that child because the child is a descendant of the current JVM.
7. `onExit()` completes when the child exits; afterward, `isAlive()` returns `false` and `exitValue()` returns exit code 0.

In environments with restricted permissions or where process observation is disallowed, relationship check results may differ. Production programs must handle missing information rather than assuming every operating system provides complete data.

## 11. Race Conditions and Limitations to Understand

Process management always interacts with state changing outside the JVM. Common situations include:

- A process exits right after `isAlive()` returns `true`.
- A parent process exits before `parent()` is called.
- New child processes appear after `children()` is called.
- A process is restricted by OS permissions so `info()` only provides partial data.
- A PID is reused after the old process exits.
- A `destroy()` request has been sent, yet the process continues running for a period of time.
- A child process spawns new descendants while the application is shutting down.

Therefore:

1. Use `Optional` for data that may be absent.
2. Handle `IOException`, `SecurityException`, timeouts, and changing process state.
3. Use `onExit()` to wait for completion rather than relying on a single `isAlive()` check.
4. Do not assume a process tree snapshot is a live list.
5. Do not use a PID as a long-term identifier key.
6. Design bounded shutdowns with policies for handling processes that remain alive.

## 12. Common Mistakes

- **Confusing `children` with `descendants`:** `children` only includes direct children; `descendants` includes all levels below.
- **Assuming `parent` always has a value:** `parent` returns `Optional` and can be empty.
- **Treating `descendants` as a live tree:** it is a snapshot at call time and does not automatically update as processes change.
- **Assuming `allProcesses` sees every process:** OS permissions and accessibility may restrict the results.
- **Calling `Optional.get()` without checking:** `command`, `user`, `parent`, and `Info` fields may have no data.
- **Treating PID as a permanent identifier:** PIDs can be reused after a process exits.
- **Assuming destroying a parent automatically stops all child processes:** the API does not guarantee such portable behavior.
- **Treating `destroy()` returning `true` as meaning the process has stopped:** wait on `onExit` or verify state afterward.
- **Logging the entire command line:** arguments can contain secrets; log only needed fields and mask sensitive data.
- **Using `allProcesses` scans to manage application processes:** retain handles of processes created by the application itself and manage their lifecycle explicitly.

## 13. Official References

- [ProcessHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): PID, parent, children, descendants, allProcesses, Info, onExit, and stop operations.
- [Process — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): relationship between Process and ProcessHandle, waitFor, exitValue, toHandle, and process lifecycle.
- [ProcessBuilder — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): launching processes and configuring command/environment/IO.
- [JEP 102: Process API Updates](https://openjdk.org/jeps/102): design of the Process API added in Java 9.
