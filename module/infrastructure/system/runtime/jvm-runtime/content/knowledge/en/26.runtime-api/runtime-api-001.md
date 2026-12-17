# `Runtime.getRuntime()` and Process Observation and Control Capabilities

## 1. What is `Runtime`?

`java.lang.Runtime` represents the runtime environment associated with the current Java process. This class provides several operations for observing JVM resources, requesting garbage collection, registering actions on JVM shutdown, launching child processes, and loading native libraries.

An application obtains the current Runtime object via:

```java
Runtime runtime = Runtime.getRuntime();
```

`getRuntime()` returns the Runtime object associated with the running JVM. It is the entry point to the current process's runtime, not an API for creating a new JVM or controlling all processes on the machine.

Key capabilities:

- Observe heap via `freeMemory()`, `totalMemory()`, and `maxMemory()`.
- Check the number of processors currently recognized by the JVM via `availableProcessors()`.
- Submit a GC request via `gc()`.
- Register shutdown hooks and request the JVM to exit.
- Launch an operating system process via `exec()`.
- Load a native library via `load()` or `loadLibrary()`.

`Runtime` is a low-level API. For many modern needs, it should be combined with `java.lang.management`, `ProcessBuilder`, `ProcessHandle`, JFR, and appropriate operational tools.

## 2. Observing Heap Memory

The three most commonly used methods:

| Method | Meaning |
|---|---|
| `freeMemory()` | Estimates the amount of free space in the current heap |
| `totalMemory()` | The amount of heap memory the JVM currently has |
| `maxMemory()` | The maximum amount of heap memory the JVM will attempt to use |

Example:

```java
public class RuntimeMemoryDemo {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long free = runtime.freeMemory();
        long total = runtime.totalMemory();
        long max = runtime.maxMemory();
        long used = total - free;

        System.out.printf("heap used:      %d MiB%n", toMiB(used));
        System.out.printf("heap free:      %d MiB%n", toMiB(free));
        System.out.printf("heap committed: %d MiB%n", toMiB(total));
        System.out.printf("heap max:       %d MiB%n", toMiB(max));
    }

    private static long toMiB(long bytes) {
        return bytes / (1024 * 1024);
    }
}
```

`totalMemory() - freeMemory()` is a simple estimate for the heap currently in use at the time of reading. Values may change immediately afterward due to object allocation, GC, or heap expansion/contraction.

### 2.1. Distinguishing used, free, committed, and max

Suppose a measurement returns:

| Metric | Hypothetical value | Interpretation |
|---|---:|---|
| `totalMemory()` | 900 MiB | Heap the JVM currently has/committed |
| `freeMemory()` | 250 MiB | Estimated free portion in the current heap |
| `total - free` | 650 MiB | Heap portion in use according to the simple calculation |
| `maxMemory()` | 1500 MiB | Maximum heap level the JVM will attempt to use |

The heap can grow from 900 MiB to nearly 1500 MiB when needed, depending on the collector and configuration. Therefore, a low `freeMemory()` does not automatically mean the JVM is about to run out of allocation capacity; the JVM may still expand the heap.

Conversely, a high `freeMemory()` does not prove the process has plenty of physical RAM left. These values only describe the heap; they do not fully account for Metaspace, thread stacks, code cache, direct buffers, JNI/FFM, and native libraries.

### 2.2. Do not use `Runtime` to measure total process memory

`Runtime` does not provide RSS, PSS, total native memory, or container memory. If the heap is stable while RSS grows, combine with:

- `MemoryMXBean` and `MemoryPoolMXBean` for heap/non-heap pools.
- Native Memory Tracking (NMT) if the JVM was started with NMT enabled.
- `BufferPoolMXBean` for direct/mapped buffer pools.
- OS metrics such as `/proc/PID/smaps_rollup`, Process Explorer, or VMMap.
- cgroup metrics inside containers.

Do not infer native memory by subtracting `totalMemory()` from RSS. These metrics have different calculation semantics and may include reserved, shared, or non-resident mappings.

## 3. Observing Available Processors

`availableProcessors()` returns the number of processors the JVM currently recognizes as available:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("available processors=" + processors);
```

This value is useful when choosing parallelism levels for executors or CPU-bound workloads. However, it should not be treated as a fixed physical core count:

- The JVM may run in a container with CPU quota or cpuset limits.
- JVM configurations such as `-XX:ActiveProcessorCount` can affect the number of CPUs used by JVM ergonomics.
- The runtime or environment can change the available processor count during the process lifecycle.
- Available processor count does not directly reflect current CPU load.

Example of configuring a CPU-bound pool:

```java
int parallelism = Runtime.getRuntime().availableProcessors();
ExecutorService cpuPool = Executors.newFixedThreadPool(parallelism);
```

This is only a starting point. The right size also depends on the CPU-bound/I/O-bound ratio, task duration, container quota, and other threads in the process. For I/O-waiting tasks, virtual threads may be more suitable; for CPU-bound tasks, creating more workers than CPUs does not automatically increase throughput.

## 4. Requesting Garbage Collection with `gc()`

`Runtime.gc()` requests the JVM to make an effort toward reclaiming unused objects:

```java
Runtime.getRuntime().gc();
```

This method has **request/best-effort** semantics. The JVM does not guarantee that every unreachable object will be reclaimed immediately at call time, nor does it guarantee a specific algorithm or GC cycle.

`System.gc()` is another familiar API to request the same kind of action. In practice, explicit GC can:

- Trigger a GC cycle or equivalent action depending on the collector/JVM.
- Cause pauses or additional GC work.
- Alter latency and throughput.
- Be ignored or restricted if the runtime is configured with options like `-XX:+DisableExplicitGC`.

Do not call `Runtime.gc()` after every request or after every object creation. GC is designed to manage the heap automatically based on allocation pressure and collector policy.

### 4.1. When can explicit GC be useful?

In normal applications, explicit GC is rarely needed. Some administrative tools or experiments may use it to request GC before/after a measurement, but its impact and runtime conditions must be understood.

When investigating a memory leak, calling GC does not resolve reference paths holding objects. Objects still reachable from GC roots will not be reclaimed simply by calling `gc()`.

### 4.2. Measuring heap before and after GC

A simple observational experiment can be written as:

```java
static void printHeap(String label) {
    Runtime r = Runtime.getRuntime();
    long used = r.totalMemory() - r.freeMemory();
    System.out.printf("%s: used=%d MiB, total=%d MiB, max=%d MiB%n",
            label,
            used / (1024 * 1024),
            r.totalMemory() / (1024 * 1024),
            r.maxMemory() / (1024 * 1024));
}

printHeap("before request");
Runtime.getRuntime().gc();
printHeap("after request");
```

This is not an exact measurement of reclaimed objects: GC may run concurrently, committed heap may change, and objects may continue to be retained by references. For deep analysis, use GC logs, JFR, and heap dumps.

## 5. JVM Shutdown and Shutdown Hooks

An application may need to perform final work when the JVM shuts down, such as closing services, flushing logs, or stopping workers. `Runtime` provides shutdown hooks to register threads that will run when the JVM begins a normal shutdown sequence.

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    System.out.println("JVM is shutting down");
    flushApplicationLogs();
}, "application-shutdown-hook"));
```

A shutdown hook is a thread started by the JVM during the shutdown phase. It is not a callback invoked after the process has already terminated.

### 5.1. Situations that initiate orderly shutdown

Orderly shutdown can begin when:

- All non-daemon platform threads have terminated and the JVM has no reason to continue running.
- The application calls `System.exit(status)` or `Runtime.getRuntime().exit(status)`.
- The JVM receives a signal or operating system event handled by the runtime as a normal shutdown request.

When shutdown begins, the JVM starts the registered shutdown hooks. After the hooks complete, the JVM performs the runtime-defined process termination steps.

### 5.2. Hook execution order is not guaranteed

Multiple hooks may run concurrently. The JVM does not guarantee that registration order is execution order. Therefore:

- Do not let hook A depend on hook B definitely running first.
- If cleanup ordering is required, create a single coordinating hook or a shutdown coordinator with an explicit order.
- Do not hold a global lock in a hook if another hook also needs that lock.
- Keep shutdown work bounded and apply application-level timeouts where appropriate.

If a hook does not finish, orderly shutdown may hang. The JVM does not automatically guarantee that every hook will finish within a fixed timeframe.

### 5.3. Registering and removing shutdown hooks

`addShutdownHook(Thread hook)` registers a hook. The thread must be in the `NEW` state and may only be registered once. A hook that has not yet run can be removed with:

```java
Thread hook = new Thread(this::cleanup, "cleanup-hook");
Runtime runtime = Runtime.getRuntime();

runtime.addShutdownHook(hook);

// If the application cleans up on its own before shutdown and no longer needs the hook:
boolean removed = runtime.removeShutdownHook(hook);
```

`removeShutdownHook()` returns `true` if the hook was successfully removed, `false` if that thread was not a registered hook. Once shutdown has begun, adding or removing a hook may throw `IllegalStateException`. A hook that has already run or is running cannot be removed.

### 5.4. Shutdown hooks do not replace normal cleanup

Hooks are only a final safeguard during normal JVM shutdown. Applications should close resources immediately when no longer needed:

```java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
```

Do not rely on shutdown hooks to close every file/socket/transaction after each request. Hooks do not run in all process termination scenarios, and cleanup may fail if dependent services have already stopped.

## 6. How do `exit()` and `halt()` differ?

Both methods can terminate the current JVM, but their semantics are very different:

| API | Behavior |
|---|---|
| `Runtime.exit(status)` | Initiates orderly shutdown; shutdown hooks are run |
| `System.exit(status)` | Delegates to Runtime's exit mechanism; also initiates orderly shutdown |
| `Runtime.halt(status)` | Forcibly stops the JVM; does not run shutdown hooks and bypasses normal cleanup steps |

Example:

```java
Runtime.getRuntime().exit(1);
```

Applications usually use `System.exit(status)` at a higher-level coordination point if terminating the JVM is truly necessary. Do not call exit arbitrarily from shared libraries because it terminates the entire host process, not just the running module.

`halt()` is a more dangerous API, typically reserved for situations requiring immediate termination while accepting skipped cleanup. It can lose unflushed data, leave resources unclosed, and skip hooks.

### 6.1. Cases where hooks do not run

Shutdown hooks are not guaranteed to run if the process is forcibly terminated by:

- `Runtime.halt()`.
- An OS kill not handled by the JVM as an orderly shutdown.
- Container or kernel OOM killer terminating the process.
- Power loss or severe process crash.
- Certain runtime/native crash scenarios.

Therefore, critical data must be durably persisted via transactions/checkpoints while the application is running, rather than waiting until shutdown hooks to save.

## 7. Launching Child Processes

`Runtime.exec()` allows the JVM to launch an operating system program and returns a `Process` object to interact with the child process.

Basic example:

```java
String[] command = {"git", "--version"};
Process process = Runtime.getRuntime().exec(command);

int exitCode = process.waitFor();
System.out.println("exit code=" + exitCode);
```

Overloads of `exec()` accept a command string or token array, optionally with environment and working directory. However, for new code, `ProcessBuilder` is usually clearer and more flexible.

### 7.1. Prefer `ProcessBuilder`

```java
ProcessBuilder builder = new ProcessBuilder(
        "git", "status", "--short");
builder.directory(new File("/workspace/project"));
builder.redirectErrorStream(true);

Process process = builder.start();
String output;
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
    output = reader.lines().collect(Collectors.joining("\n"));
}

int exitCode = process.waitFor();
System.out.println(output);
System.out.println("exit code=" + exitCode);
```

`ProcessBuilder` allows configuring:

- Executable and argument list.
- Working directory via `directory(...)`.
- Environment via `environment()`.
- Redirecting stdin/stdout/stderr.
- Merging stderr into stdout via `redirectErrorStream(true)`.
- Creating pipelines across multiple processes on supported JDKs.

### 7.2. Avoiding deadlocks when reading output

A child process may write large amounts of data to stdout or stderr. If the pipe buffer fills up and Java does not read it, the child process may block; while Java is waiting in `waitFor()`, both sides can wait on each other.

Ways to handle this:

- Read stdout and stderr concurrently if keeping the two streams separate.
- Use `redirectErrorStream(true)` if distinguishing the two outputs is unnecessary.
- Redirect output directly to a file or `ProcessBuilder.Redirect.DISCARD` if supported by the JDK.
- Set a timeout for the child process and terminate it if overdue.

Example using a timeout:

```java
Process process = new ProcessBuilder("some-command", "--version")
        .redirectErrorStream(true)
        .start();

boolean completed = process.waitFor(10, TimeUnit.SECONDS);
if (!completed) {
    process.destroy();
    if (!process.waitFor(2, TimeUnit.SECONDS)) {
        process.destroyForcibly();
    }
}
```

If output needs to be read, continue consuming the stream concurrently or redirect before waiting. Close streams after processing to release resources.

### 7.3. Do not concatenate user input into a command string

Do not build a command by concatenating strings containing untrusted data:

```java
// Unsafe: data can alter how the command is parsed.
String command = "tool --name " + userInput;
Runtime.getRuntime().exec(command);
```

Pass the executable and each argument separately:

```java
List<String> command = List.of(
        "tool", "--name", userInput);
Process process = new ProcessBuilder(command).start();
```

`ProcessBuilder` does not run through a shell by default; each element is an argument. If explicitly invoking a shell such as `sh -c` or `cmd /c`, the application must handle quoting and input validation to avoid command injection.

### 7.4. Environment and working directory

`ProcessBuilder.environment()` returns the environment map passed to the child process. Environment variables can be set or removed before `start()`:

```java
ProcessBuilder builder = new ProcessBuilder("tool", "--version");
builder.environment().put("APP_MODE", "diagnostic");
builder.directory(new File("/opt/app"));
Process process = builder.start();
```

Do not log secrets in command logs or environment dumps. A child process's environment can be read by users with appropriate privileges on the system and may appear in diagnostics.

## 8. Managing the `Process` Object

After launching, `Process` represents the child process. Key methods:

| Method | Purpose |
|---|---|
| `getInputStream()` | Reads stdout of the child process |
| `getErrorStream()` | Reads stderr |
| `getOutputStream()` | Sends data to stdin of the child process |
| `waitFor()` | Waits for the process to exit and returns the exit code |
| `waitFor(timeout, unit)` | Waits up to a specified duration |
| `exitValue()` | Reads the exit code if the process has terminated |
| `destroy()` | Requests process termination |
| `destroyForcibly()` | Requests forcible termination |
| `isAlive()` | Checks whether the process is still running |
| `toHandle()` | Obtains the corresponding `ProcessHandle` if supported |

`destroy()` does not guarantee immediate process termination; check `isAlive()` or use `waitFor(timeout, unit)`. Only use `destroyForcibly()` after considering the consequences of forcible termination.

### 8.1. Exit code

An exit code of `0` typically indicates success, though specific meanings are defined by the child program. Do not only check that the process exited; inspect both the exit code and output/error.

### 8.2. ProcessHandle and child processes

Since Java 9, `ProcessHandle` provides an API for observing and interacting with processes at the operating system level:

```java
ProcessHandle handle = process.toHandle();

System.out.println("pid=" + handle.pid());
System.out.println("alive=" + handle.isAlive());
handle.info().command().ifPresent(System.out::println);
```

`ProcessHandle.current()` represents the current process. This API can provide PID, command information, start instant, CPU duration, and parent/children relationships depending on platform/permissions.

Not all information is available on every OS. Values in `ProcessHandle.Info` are usually `Optional`; code must handle missing data.

## 9. Loading Native Libraries

`Runtime` provides:

- `load(String filename)`: loads a native library from an absolute filename/path as required by the API.
- `loadLibrary(String libname)`: loads a library by logical name; the JVM searches for the file according to platform rules and library paths.

Example:

```java
System.loadLibrary("compression_native");
```

Across different platforms, actual filenames may vary, such as prefixes/suffixes like `lib...so`, `.dylib`, or `.dll`. Using `loadLibrary()` avoids hard-coding OS-specific filenames.

`System.load()` and `System.loadLibrary()` are common calls in Java code; they use the native library loading mechanism corresponding to Runtime.

### 9.1. Common errors

- `UnsatisfiedLinkError`: library not found, missing symbol, or unable to bind native method.
- Incompatible architecture: e.g., a 32-bit library loaded into a 64-bit JVM.
- Incompatible ABI or native dependencies.
- Native library depends on another OS library that is not installed.
- The same library loaded in an inappropriate class-loader context.

Native libraries run in the same process space as the JVM. Memory corruption or crashes in native code can crash the entire JVM, not just throw a Java exception.

## 10. Runtime API and Modern Management APIs

`Runtime` is a convenient entry point, not a complete management tool. It can be combined with:

| Need | Suitable API/Tool |
|---|---|
| Heap/non-heap metrics | `MemoryMXBean`, `MemoryPoolMXBean` |
| Direct/mapped buffers | `BufferPoolMXBean` |
| Thread metrics and dumps | `ThreadMXBean`, `jcmd`, JFR |
| Class loading metrics | `ClassLoadingMXBean` |
| Process PID, parent, children | `ProcessHandle` |
| Launching and configuring child processes | `ProcessBuilder` |
| Runtime recording | Java Flight Recorder (`jcmd JFR.start`) |
| HotSpot native memory | Native Memory Tracking (`jcmd VM.native_memory`) |

Example of getting heap metrics via `MemoryMXBean`:

```java
MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.println("used=" + heap.getUsed());
System.out.println("committed=" + heap.getCommitted());
System.out.println("max=" + heap.getMax());
```

`MemoryMXBean` provides a clearer metric structure for building dashboards. It still does not measure total process RSS.

## 11. Errors and Limitations When Using the Runtime API

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `freeMemory()` is high but container is still OOM killed | Native memory, direct buffers, mappings, or thread stacks growing | NMT, OS RSS/PSS, and cgroup metrics |
| `maxMemory()` is smaller than expected | `-Xmx`, ergonomics, or container-aware heap sizing | `jcmd VM.flags -all`, `VM.info` |
| `availableProcessors()` is low | CPU quota/cpuset or `ActiveProcessorCount` | Check container CPU limits and JVM flags |
| `gc()` does not noticeably reduce heap | Objects still reachable, explicit GC disabled, or collector behaves differently | GC log, heap dump, `DisableExplicitGC` |
| JVM does not exit after calling `exit()` | Shutdown hook hung or cleanup task waiting indefinitely | Thread dump and hook logs |
| Hook does not run when container terminates | Process forcibly killed or crashed | Container events, OS logs, and shutdown signal handling |
| Child process hangs | stdout/stderr pipe full, missing timeout, or child waiting on stdin | Drain streams, redirect, timeout, and thread dump |
| `UnsatisfiedLinkError` | Missing library, symbol, or incompatible ABI | OS library path, architecture, and native dependencies |

## 12. Safe Workflow for Using the Runtime API

1. **Observe heap:** read `freeMemory()`, `totalMemory()`, and `maxMemory()` as point-in-time heap metrics.
2. **Observe CPU:** use `availableProcessors()` as input for parallelism configuration, then benchmark under container quotas.
3. **Do not overuse explicit GC:** only request GC when there is a clear measurement/operational reason.
4. **Manage shutdown:** use hooks for final cleanup, but close resources normally within the application lifecycle.
5. **Choose exit properly:** use orderly shutdown for normal termination flows; avoid `halt()` except in special situations.
6. **Manage child processes:** prefer `ProcessBuilder`, pass separate arguments, drain stdout/stderr, set timeouts, and check exit codes.
7. **Restrict process privileges:** never run commands from untrusted input; restrict OS/container permissions of child programs.
8. **Manage native libraries:** verify architecture, ABI, dependencies, and class-loader lifecycle.
9. **Use specialized APIs:** supplement with MXBeans, ProcessHandle, JFR, NMT, and OS metrics for deep investigation.
10. **Test shutdown/crash paths:** verify the application remains safe if hooks do not run or if child processes/native libraries fail.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `Runtime.getRuntime()` creates a new Runtime | It returns the Runtime associated with the current JVM |
| `freeMemory()` is the machine's free RAM | It only estimates free heap space inside the JVM |
| `maxMemory()` is the RSS limit | It is the heap limit, not the process memory limit |
| `availableProcessors()` always equals physical core count | It reflects the processors currently recognized by the JVM, which may be limited by container/JVM config |
| `gc()` guarantees all unreachable objects are reclaimed immediately | It is a best-effort request, not a guaranteed synchronous reclamation command |
| Shutdown hooks always run when the process terminates | Hooks do not run on halt, forcible kill, crash, or power loss |
| Shutdown hooks run in registration order | The JVM does not guarantee order; multiple hooks may run concurrently |
| `exit()` and `halt()` are the same | `exit()` runs orderly shutdown; `halt()` skips hooks and normal cleanup |
| `Runtime.exec(String)` inherently understands shell syntax | It does not run through a shell by default; use ProcessBuilder with an argument list |
| `waitFor()` alone is enough to manage a child process | You must handle stdout/stderr, timeout, stdin, exit code, and cancellation |
| A native library error only affects the calling method | Native crashes/memory corruption can crash the entire JVM |

## 14. Knowledge Self-Check

1. What object does `Runtime.getRuntime()` return?
2. Distinguish `freeMemory()`, `totalMemory()`, and `maxMemory()`.
3. Why do Runtime memory values not reflect RSS or total native memory?
4. How is `availableProcessors()` affected by containers and JVM flags?
5. Why does `Runtime.gc()` not guarantee immediate object reclamation?
6. In which phase are shutdown hooks executed, and why should you not depend on hook order?
7. Distinguish `exit()` from `halt()`.
8. Why do shutdown hooks not replace try-with-resources?
9. Why should `ProcessBuilder` and element-by-element arguments be preferred?
10. What must be done to prevent deadlock when a child process writes heavily to stdout/stderr?
11. What capabilities does `ProcessHandle` add compared to `Process`?
12. When are `load()` and `loadLibrary()` used? What are common native library errors?

## 15. Key Takeaways

`Runtime.getRuntime()` provides the access point to the current JVM's runtime. The three metrics `freeMemory()`, `totalMemory()`, and `maxMemory()` describe the heap, not total process memory. `availableProcessors()` helps configure parallelism but must account for CPU quotas and container environments. `gc()` is only a best-effort request; shutdown hooks support cleanup during orderly shutdown but are not guaranteed to run when a process is killed or crashes. Use `exit()` for orderly shutdown and avoid `halt()` unless forcible stopping is truly required. For child processes, prefer `ProcessBuilder`, read streams, set timeouts, and check exit codes. Combine with MXBeans, ProcessHandle, JFR, NMT, and OS metrics when deeper runtime observation is needed.
