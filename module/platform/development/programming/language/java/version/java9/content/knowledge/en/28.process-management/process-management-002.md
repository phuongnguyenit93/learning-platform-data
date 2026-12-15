# Current Process, Lookup by PID, and Listing Processes

Since Java 9, the **ProcessHandle** API provides a way to work with operating system processes directly in Java. You can retrieve the process running the JVM, read its PID, look up a process by PID, and traverse the processes that the current program is permitted to see.

This API also provides descriptive process information such as the launch command, start time, CPU duration, and user. Some information depends on the operating system and access permissions, so it is represented using `Optional`.

## 1. ProcessHandle and PID

**ProcessHandle** is a handle representing an operating system process. It allows querying the state, information, and relationships among processes.

A PID (process identifier) is an operating system number used to identify a process at a given point in time. PIDs are commonly used when you need to find a specific process or correlate with information from operating system process management tools.

Foundational methods:

| Method | Purpose |
|---|---|
| ProcessHandle.current() | Gets the handle of the process running the JVM |
| pid() | Gets the PID of the process |
| isAlive() | Checks whether the process is still active |
| info() | Gets descriptive information about the process |
| ProcessHandle.of(pid) | Looks up a handle by PID, returning an `Optional` |
| ProcessHandle.allProcesses() | Creates a `Stream` containing visible processes |
| parent() | Gets the parent process if determinable |
| children() | Lists direct child processes |
| descendants() | Lists child processes at all levels |

`ProcessHandle` and the methods above have existed since Java 9, so they can be used in applications running on Java 9 or later.

## 2. Getting the Current Process and PID

Use `ProcessHandle.current()` to get the handle of the process running the Java program. Call `pid()` on that handle to retrieve the PID:

~~~java
ProcessHandle current = ProcessHandle.current();

long currentPid = current.pid();
boolean alive = current.isAlive();

System.out.println("PID: " + currentPid);
System.out.println("Alive: " + alive);
~~~

`current()` represents the process running the JVM. `pid()` returns the native identifier assigned by the operating system to the process. `isAlive()` indicates whether the process is still active at the time of checking.

A PID can be reused by the operating system after a process terminates. Therefore, if you store a PID for later use, do not assume that the same PID number always refers to the same process throughout the application's runtime.

## 3. Looking Up a Process by PID with ProcessHandle.of()

Use `ProcessHandle.of(long pid)` to look up a process:

~~~java
long pid = 12345;

Optional<ProcessHandle> process = ProcessHandle.of(pid);

if (process.isPresent()) {
    ProcessHandle handle = process.get();
    System.out.println("Found PID: " + handle.pid());
    System.out.println("Alive: " + handle.isAlive());
} else {
    System.out.println("Process not found");
}
~~~

The method returns `Optional<ProcessHandle>`:

- The `Optional` has a value when a handle can be obtained for the requested PID.
- The `Optional` is empty when no process corresponds to the PID at the time of lookup.
- An invalid PID, such as a negative number or 0, may throw `IllegalArgumentException`.
- Depending on the environment and access permissions, the query operation may be denied with `SecurityException`.

You can write this more concisely with `ifPresentOrElse()`:

~~~java
ProcessHandle.of(pid).ifPresentOrElse(
        handle -> System.out.println("Found: " + handle.pid()),
        () -> System.out.println("Process not found")
);
~~~

If the PID is passed from command-line arguments, validate the input before parsing with `Long.parseLong()`. A non-numeric string will throw `NumberFormatException`.

After obtaining the handle, check `isAlive()` before performing operations that require the process to still be active. A process can terminate right after lookup, so the check result only reflects the state at the moment of the call.

## 4. Listing Processes with ProcessHandle.allProcesses()

`ProcessHandle.allProcesses()` returns a `Stream<ProcessHandle>` containing the processes visible to the current process:

~~~java
ProcessHandle.allProcesses()
        .forEach(handle ->
                System.out.println("PID: " + handle.pid()));
~~~

You can combine `Stream` operations to filter live processes and display only a subset of results:

~~~java
ProcessHandle.allProcesses()
        .filter(ProcessHandle::isAlive)
        .limit(10)
        .forEach(handle ->
                System.out.println("PID: " + handle.pid()));
~~~

Points to keep in mind:

- `allProcesses()` returns a `Stream`, so you can use `filter()`, `map()`, `limit()`, `count()`, and other `Stream` operations.
- The `Stream` does not guarantee process ordering. Do not rely on the received order to infer which process was created first.
- The list is not a fixed snapshot. Processes can be created or terminated while the program is iterating.
- An obtained handle may still represent a process that has already terminated by the time the program inspects it. Use `isAlive()` if you need the status at the moment of processing.
- The result only includes processes visible from the current environment; do not assume every process on the operating system is accessible.
- Listing may be restricted by operating system permissions or the runtime environment and may throw `SecurityException`.

If you need to display the full list, omit `limit()`. On systems with many processes, consider filtering before printing or saving results to avoid generating excessive output.

## 5. Reading Descriptive Information with ProcessHandle.Info

Call `info()` on a `ProcessHandle` to get a `ProcessHandle.Info` object:

~~~java
ProcessHandle handle = ProcessHandle.current();
ProcessHandle.Info info = handle.info();

info.command().ifPresent(command ->
        System.out.println("Command: " + command));

info.user().ifPresent(user ->
        System.out.println("User: " + user));

info.startInstant().ifPresent(start ->
        System.out.println("Started: " + start));

info.totalCpuDuration().ifPresent(duration ->
        System.out.println("CPU time: " + duration));
~~~

Some queryable fields:

| Method | Information |
|---|---|
| command() | Path or name of the launch command |
| commandLine() | Command line used to launch |
| arguments() | Command-line arguments |
| startInstant() | Time the process started |
| totalCpuDuration() | Total CPU duration used |
| user() | User owning the process |

These methods return `Optional` because the operating system may not provide every information field. Use `ifPresent()`, `orElse()`, or an appropriate `Optional` handling pattern; do not assume `command()` or `user()` always has a value.

Command-line and `arguments` data may contain paths or sensitive data passed in by the application. Only display or log the fields that are genuinely necessary.

## 6. Relationships Between Parent and Child Processes

`ProcessHandle` also supports traversing the process tree:

~~~java
ProcessHandle current = ProcessHandle.current();

current.parent().ifPresent(parent ->
        System.out.println("Parent PID: " + parent.pid()));

current.children().forEach(child ->
        System.out.println("Child PID: " + child.pid()));

current.descendants().forEach(descendant ->
        System.out.println("Descendant PID: " + descendant.pid()));
~~~

- `parent()` returns an `Optional` containing the parent process if determinable.
- `children()` returns a `Stream` of direct child processes.
- `descendants()` returns a `Stream` of child processes at all levels below.

Child processes can terminate or change during traversal. For more resilient handling, check `isAlive()` at the time of operation and handle the case where a process has already exited.

## 7. Complete Example: Getting PID, Looking Up, and Listing Processes

Save the program as **ProcessHandleDemo.java**. The example uses Java 9 APIs, only queries information, and does not send stop requests or modify other processes.

~~~java
import java.util.Optional;
import java.util.stream.Stream;

public class ProcessHandleDemo {

    private static void printProcess(ProcessHandle process) {
        ProcessHandle.Info info = process.info();
        String command = info.command().orElse("<not exposed>");
        System.out.println("pid=" + process.pid()
                + " alive=" + process.isAlive()
                + " command=" + command);
    }

    public static void main(String[] args) {
        ProcessHandle current = ProcessHandle.current();
        long currentPid = current.pid();

        long pidToFind = args.length == 0
                ? currentPid
                : Long.parseLong(args[0]);

        System.out.println("current pid available: " + (currentPid > 0));
        System.out.println("current process alive: " + current.isAlive());

        try {
            Optional<ProcessHandle> found = ProcessHandle.of(pidToFind);
            System.out.println("lookup pid " + pidToFind + ": "
                    + (found.isPresent() ? "found" : "not found"));
            found.ifPresent(ProcessHandleDemo::printProcess);
        } catch (SecurityException exception) {
            System.out.println("lookup pid " + pidToFind + ": access denied");
        }

        try {
            long visibleCount = ProcessHandle.allProcesses()
                    .filter(ProcessHandle::isAlive)
                    .count();
            System.out.println("visible live process count: " + visibleCount);
            System.out.println("sample visible live processes:");

            try (Stream<ProcessHandle> processes = ProcessHandle.allProcesses()) {
                processes.filter(ProcessHandle::isAlive)
                        .limit(5)
                        .forEach(ProcessHandleDemo::printProcess);
            }
        } catch (SecurityException exception) {
            System.out.println("process listing: access denied");
        }
    }
}
~~~

Compile and run with the default PID as the current process:

~~~bash
javac --release 9 ProcessHandleDemo.java
java ProcessHandleDemo
~~~

You can pass a PID to look up as an argument:

~~~bash
java ProcessHandleDemo 12345
~~~

Sample output when running:

~~~text
current pid available: true
current process alive: true
lookup pid <current-pid>: found
pid=<current-pid> alive=true command=<command-or-not-exposed>
visible live process count: <count>
sample visible live processes:
pid=<pid> alive=true command=<command-or-not-exposed>
pid=<pid> alive=true command=<command-or-not-exposed>
...
~~~

The PID, process count, command path, and lines in the list depend on the operating system and runtime environment. If metadata is not provided, the program displays the string `not exposed`.

## 8. Common Mistakes and Usage Notes

| Mistake | Consequence | Resolution |
|---|---|---|
| Confusing PID with a fixed application index | Looks up the wrong process after the PID is reused | Check state and metadata at the time of lookup |
| Assuming `ProcessHandle.of(pid)` always returns a handle | Process may not be found or access may be denied | Handle both cases with `Optional` and catch `SecurityException` when needed |
| Thinking `allProcesses()` always lists every OS process | Ignores permission limits and environment visibility | Treat the result strictly as currently visible processes |
| Relying on the ordering of `allProcesses()` | Unstable results across runs | Sort by PID explicitly if a display order is needed |
| Assuming a process stays alive after getting the handle | May operate on an already exited process | Check `isAlive()` and handle race conditions |
| Assuming every `ProcessHandle.Info` field has a value | May miss metadata not provided by the OS | Handle `Optional` fields individually |
| Printing full command line and arguments to logs | May expose sensitive information | Log only required fields and control log access |
| Using `Long.parseLong()` without validating input | May throw `NumberFormatException` | Validate the PID before looking up |

## 9. Key Takeaways

- `ProcessHandle` was added in Java 9 to query operating system processes.
- `ProcessHandle.current()` gets the process running the JVM; `pid()` gets the PID and `isAlive()` checks status.
- `ProcessHandle.of(pid)` looks up a process by PID and returns an `Optional`.
- `ProcessHandle.allProcesses()` returns a `Stream` of visible processes; ordering is not guaranteed and the list can change during traversal.
- `ProcessHandle.Info` provides metadata as `Optional` because not every operating system supplies full information.
- `parent()`, `children()`, and `descendants()` support observing relationships among processes.
- PIDs can be reused; a handle can become no longer alive when the process exits.
- When working with processes, account for access permissions, concurrently changing state, and potentially incomplete metadata.
