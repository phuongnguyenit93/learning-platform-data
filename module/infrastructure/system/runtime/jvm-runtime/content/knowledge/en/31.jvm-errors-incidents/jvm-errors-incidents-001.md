# Distinguishing Application Exceptions, VirtualMachineError, and Process-Level Failures

## 1. Why Is Proper JVM Error Classification Necessary?

When a Java service encounters an incident, logs may show an exception, an `OutOfMemoryError`, a fatal error message, or simply record that the process disappeared. These phenomena differ significantly in severity and how they should be handled.

Three groups need to be distinguished:

1. **Application exceptions:** errors arising in business logic or interactions, typically represented by `Exception` or one of its subclasses. The application can handle them, retry, return an error to the caller, or terminate only the failing task.
2. **Errors belonging to `VirtualMachineError`:** signal that the JVM encountered a severe condition in its execution capability, such as running out of memory or overflowing the stack. This is an `Error` in the Java type system and is generally not safe to continue handling like a normal business error.
3. **Process-level / OS-level failures:** the JVM process crashes, is killed, is terminated by the OOM killer / container runtime, receives a forced stop signal, or exits intentionally. This event can occur without any Java exception being thrown.

You cannot conclude the process has died simply because an exception appears in the logs. Conversely, a process can be killed without a Java stack trace. Accurate diagnosis must combine exception type, thread, JVM fatal log, exit status, OS/container events, and timeline.

## 2. Where Exception and Error Sit in the Java Type System

Objects that can be thrown in Java all descend from `Throwable`:

```text
java.lang.Object
  └── java.lang.Throwable
      ├── java.lang.Error
      │   ├── VirtualMachineError
      │   │   ├── OutOfMemoryError
      │   │   ├── StackOverflowError
      │   │   ├── InternalError
      │   │   └── UnknownError
      │   ├── LinkageError
      │   ├── AssertionError
      │   └── ...
      └── java.lang.Exception
          ├── RuntimeException
          │   ├── NullPointerException
          │   ├── IllegalArgumentException
          │   └── ...
          └── checked exceptions
              ├── IOException
              ├── SQLException
              └── ...
```

The diagram only lists a few common branches. `VirtualMachineError` is a sub-branch of `Error`; it is not synonymous with every `Error`, nor is it synonymous with every error that causes a process to terminate.

### 2.1. Application Exceptions

`Exception` represents situations that the application can anticipate and handle according to contract. For example:

- `IOException`: read/write or I/O communication failure.
- `SQLException`: error from a database driver or SQL statement.
- `TimeoutException`: operation exceeded the wait time.
- `IllegalArgumentException`: invalid input.
- `NullPointerException`: code accessed a null reference.
- `NumberFormatException`: string could not be parsed into a number.

Some exceptions are checked exceptions, forcing code to declare or catch them; `RuntimeException` is an unchecked exception. Both are exceptions, and whether they are recoverable depends on the business context.

Example:

```java
try {
    Order order = orderRepository.findById(orderId);
    paymentService.charge(order);
} catch (PaymentDeclinedException e) {
    return PaymentResult.declined(e.getReason());
} catch (SQLException e) {
    throw new OrderPersistenceException("Cannot load order", e);
}
```

Here, a payment decline may be a business result to return; a database error can be translated into an application-layer exception to be handled at an appropriate boundary.

### 2.2. `Error` Does Not Always Kill the JVM Process

`Error` typically indicates a problem more severe than a business exception or a condition that normal applications should not attempt to handle. However, an `Error` is still a `Throwable` object thrown in Java execution. Some types of `Error`, such as `LinkageError` or `AssertionError`, may cause only a single operation or thread to fail; they do not automatically mean process termination.

Key points to remember:

- `Error` is a Java type branch.
- `VirtualMachineError` is a sub-branch of `Error`.
- Process-level failure is a process/OS event, not necessarily a `Throwable`.

## 3. How Do Application Exceptions Affect Threads and Processes?

An exception thrown in a thread and not caught goes to the thread's uncaught exception handler. Typically, that thread terminates after the handler is invoked.

This does not mean the entire JVM automatically terminates. The JVM continues running if other non-daemon platform threads remain active. If the `main` thread terminates due to an exception while a non-daemon worker is still running, the process can continue to exist.

Example:

```java
public class WorkerFailureDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            throw new IllegalStateException("worker failed");
        }, "worker-1");
        worker.start();

        Thread.sleep(500);
        System.out.println("main is still running");
    }
}
```

The uncaught exception causes `worker-1` to terminate. The `main` thread can still continue, and the JVM only terminates when no non-daemon threads remain to keep the process alive or another termination command occurs.

### 3.1. Uncaught Exception Handler

A global handler can be registered:

```java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    System.err.printf("uncaught in %s: %s%n",
            thread.getName(), error);
    error.printStackTrace(System.err);
});
```

The handler helps record errors from threads without their own dedicated handler. It does not automatically revive dead threads, automatically retry tasks, or guarantee JVM termination. Avoid letting the handler throw additional exceptions or perform unbounded I/O while handling an error.

### 3.2. Exceptions in Executor and Future

With `ExecutorService`, an exception from a task submitted via `submit()` is typically stored in the `Future`. It may not appear as an uncaught exception on the worker thread. The caller needs to call `Future.get()` to receive `ExecutionException` and inspect the cause.

```java
Future<String> future = executor.submit(() -> {
    throw new IOException("remote file unavailable");
});

try {
    future.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Log or handle the root error according to the task contract.
}
```

With `CompletableFuture`, errors are typically represented by exceptional completion and must be observed via `join()`, `get()`, `handle()`, `whenComplete()`, or the corresponding processing pipeline.

## 4. What Is `VirtualMachineError`?

`VirtualMachineError` is the error class indicating that the JVM encountered a severe execution failure. Common subclasses include:

- `OutOfMemoryError`.
- `StackOverflowError`.
- `InternalError`.
- `UnknownError`.

Applications generally cannot guarantee continued correct operation after these errors. A `VirtualMachineError` may be thrown on a single thread; whether the JVM remains alive depends on the error type, runtime state, configuration, and subsequent behavior. Do not rely on the process continuing to run when designing business recovery.

### 4.1. OutOfMemoryError

`OutOfMemoryError` occurs when the JVM or a related component cannot satisfy a memory allocation request. The specific message helps identify which memory area has an issue.

| Common message | Area/cause to examine |
|---|---|
| `Java heap space` | Cannot allocate object/array in the Java heap; could be due to a large live set, allocation burst, or heap too small |
| `GC overhead limit exceeded` | GC spends most of its time collecting while reclaiming very little heap per HotSpot heuristics |
| `Metaspace` | Insufficient native memory for class metadata or Metaspace limit reached |
| `Compressed class space` | Exhausted compressed class space region per configuration/runtime |
| `Direct buffer memory` | Unable to allocate direct buffer within configured limit or available native memory |
| `unable to create native thread` | Unable to create thread due to OS/container limits, native memory, process/thread limits, or system resources |
| `Requested array size exceeds VM limit` | Requested array size exceeds the limit supported by the VM |

Not every OOME is a heap leak. For example, `unable to create native thread` requires checking thread count, `ulimit`, cgroup PID limit, stack reservation, and native memory; increasing `-Xmx` can make the situation worse.

### 4.2. StackOverflowError

`StackOverflowError` typically occurs when a thread exhausts its stack, for example due to recursion without a base condition:

```java
static int recurse(int value) {
    return recurse(value + 1);
}
```

Each call creates another frame; when the stack no longer has enough space, the JVM throws `StackOverflowError`. Look for the recursive call chain or call cycle in the stack trace. Increasing `-Xss` sometimes only delays the error and increases native memory per platform thread; it does not replace fixing the recursion or limiting depth.

### 4.3. InternalError and UnknownError

`InternalError` may indicate an internal JVM bug or an unexpected runtime condition. `UnknownError` indicates an error that cannot be classified more specifically. When encountering these errors, save the stack trace, JVM version/vendor/build, flags, and logs near the time of occurrence; check whether an accompanying native crash or fatal error log exists.

## 5. Not Every Error Is a VirtualMachineError

Some other common Error groups:

| Type | Examples | Meaning |
|---|---|---|
| `LinkageError` | `NoClassDefFoundError`, `UnsupportedClassVersionError`, `UnsatisfiedLinkError` | JVM cannot link the required class/library; `ClassNotFoundException` is a separate checked exception |
| `ExceptionInInitializerError` | Error in a static initializer | Class initialization failed; the class may remain in an initialization error state |
| `AssertionError` | Failed `assert` condition | Assumption in code did not hold when assertions were enabled |
| `ThreadDeath` | From legacy thread-stopping mechanism | Can be thrown in a thread; not a `VirtualMachineError` |

`NoClassDefFoundError` is a `LinkageError`; `ClassNotFoundException` is a checked exception. The two names are similar but sit in different branches and usually appear in different class-loading scenarios.

`UnsatisfiedLinkError` can occur when a native library or symbol is missing. It is a `LinkageError`, not a `VirtualMachineError`; however, an error inside native code after successful loading can still crash the process.

## 6. Is `catch (Throwable)` Dangerous?

`Throwable` includes both `Exception` and `Error`. Catching all `Throwable` at the application layer can mask `VirtualMachineError`, `ThreadDeath`, or other severe errors.

Example that should not be used as general recovery:

```java
try {
    processPayment();
} catch (Throwable t) {
    log.error("failed", t);
    return PaymentResult.failed();
}
```

If the error is `OutOfMemoryError`, the error-handling code may continue allocating log objects, building responses, or writing to queues while the JVM is already out of memory. This can worsen the condition or produce incorrect results.

Catch specific exception types that the current layer can handle:

```java
try {
    processPayment();
} catch (PaymentDeclinedException e) {
    return PaymentResult.declined(e.getMessage());
} catch (IOException e) {
    throw new PaymentGatewayUnavailableException(e);
}
```

If a very low-level boundary must catch `Throwable` to log or clean up, handle it carefully and do not assume recovery is possible. A common policy is to identify `VirtualMachineError`, perform minimal safe cleanup if possible, and rethrow the error:

```java
try {
    runTask();
} catch (VirtualMachineError fatal) {
    // Minimal cleanup only; no allocations or complex retries.
    throw fatal;
} catch (Exception expected) {
    handleApplicationFailure(expected);
}
```

This snippet is illustrative. You do not need to add a catch for `VirtualMachineError` in every method; most applications should let severe errors propagate to the appropriate boundary/runtime and have a clear operational strategy.

## 7. Does an Uncaught VirtualMachineError Terminate the JVM?

There is no simple rule that every `VirtualMachineError` immediately kills the process. It is an error thrown in Java execution; the current thread may terminate if the error is unhandled. The JVM may continue running in some cases, but the runtime/application state may no longer be trustworthy.

Examples:

- A `StackOverflowError` on one worker may terminate that worker while other threads keep running.
- An `OutOfMemoryError` may be thrown on one thread when an allocation fails; the process may remain alive, though subsequent operations may also keep failing.
- The JVM or application may be configured to exit on OOME.
- Another native/fatal error may crash the process instead of being represented as a `VirtualMachineError`.

Therefore, do not rely solely on the presence or absence of an `OutOfMemoryError` line to determine whether a process is alive. Check process state, exit status, fatal logs, and container events.

## 8. HotSpot Flags Related to OutOfMemoryError

HotSpot provides several flags to collect evidence or determine behavior when an OOME occurs. Verify available flags and behavior on the exact JDK/vendor before deployment.

### 8.1. Generating a Heap Dump on OOME

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/java/heapdump.hprof
```

When an eligible OOME occurs and the JVM still has enough capability to create a dump, a heap dump can help analyze the object graph. Dumps require substantial disk space and may contain sensitive data. Ensure the directory exists, has enough space, has proper write permissions, and follows file protection policies.

A heap dump primarily helps analyze heap objects. It does not fully explain OOME caused by native threads, Metaspace, direct buffers, or native allocators.

### 8.2. Exiting the Process on OOME

Some HotSpot builds support:

```bash
-XX:+ExitOnOutOfMemoryError
```

This flag instructs the JVM to exit when an OOME occurs. It can be useful in orchestrated environments where a supervisor automatically restarts the instance, though you must understand that the process will be lost and in-flight requests may fail.

### 8.3. Crashing the JVM on OOME

Some HotSpot builds support:

```bash
-XX:+CrashOnOutOfMemoryError
```

This flag instructs the JVM to trigger a fatal error when an OOME occurs. It serves certain workflows for collecting core dumps/fatal diagnostics, but it creates an intentional crash and requires a clear operational plan.

### 8.4. Running a Command on OOME

HotSpot may support `-XX:OnOutOfMemoryError` to execute a configured command when OOME occurs. The command must be brief, safe, and not depend on exhausted resources. Do not put secrets on the command line; verify quoting and execution permissions on the OS.

Do not blindly enable exit/crash behaviors simultaneously. Choose a policy based on availability requirements, restart capability, forensic needs, and how the platform manages processes.

## 9. JVM Process-Level and OS-Level Failures

A Java process can terminate without a Java exception. Common cause categories:

- JVM fatal error or native crash.
- Kernel OOM killer terminating the process due to memory pressure.
- Container runtime stopping the container for exceeding memory limit or policy.
- Supervisor/orchestrator intentionally restarting or killing the process.
- Operator sending a stop signal.
- Application calling `System.exit()` or `Runtime.halt()`.
- Host/VM reboot, power loss, or host failure.

### 9.1. Orderly Shutdown and Stop Signals

On Unix-like systems, `SIGTERM` is typically handled by HotSpot as a normal shutdown request, allowing the JVM to initiate orderly shutdown and run shutdown hooks. `SIGINT` may also be handled depending on configuration/runtime.

`SIGKILL` cannot be caught or handled by the process. When a process receives `SIGKILL`, shutdown hooks do not run and the JVM has no opportunity to flush logs or clean up.

On Windows, process termination mechanisms differ from Unix signals; a forced termination command can terminate the process without running Java shutdown hooks.

### 9.2. Exit Code Does Not Explain Cause by Itself

In Unix shells, status `128 + signal number` is commonly used to represent a process terminated by a signal. Thus:

- `137` typically corresponds to `SIGKILL` (128 + 9).
- `143` typically corresponds to `SIGTERM` (128 + 15).

These values are common conventions, not sole proof of OOM or stop reason. Exit code `137` can result from another actor sending SIGKILL; correlate cgroup/kernel logs and orchestrator state. On Windows or orchestration layers, exit code reporting may differ.

In Kubernetes, container status may show `reason: OOMKilled`; this is strong evidence of a container memory kill. Also check `lastState`, restart count, pod events, and cgroup metrics.

## 10. JVM Fatal Errors and Native Crashes

A native error can cause the JVM to stop abruptly, for example:

- JNI code writing out of bounds or using a freed pointer.
- A native library having a race condition or memory corruption.
- A bug in JVM/JIT/GC/runtime native code.
- Hardware or OS fault.
- Native call causing an access violation/segmentation fault.

When HotSpot is able to handle a fatal error, the JVM typically generates a file `hs_err_pid<PID>.log` in the working directory or configured location. The file may contain:

- Signal or exception code that caused the crash.
- `Problematic frame` indicating the relevant frame at crash time.
- Current thread and native/Java stacks.
- JVM version, vendor, build, command line, and flags.
- OS, CPU, memory, and loaded libraries information.
- Certain heap, thread, and runtime state information.

`Problematic frame` is a clue, not definitive proof that the named library is the culprit. Memory corruption may have occurred earlier and only manifested in another frame.

### 10.1. Core Dump

On supported operating systems, a core dump can save process state at crash time for analysis using a debugger like `gdb` or an appropriate tool. Core dump generation depends on OS policy, `ulimit`, container security, disk space, and JVM configuration.

Core dumps and `hs_err_pid` files can contain sensitive data in memory. Restrict access permissions, encrypt at rest/in transit, and follow retention periods.

### 10.2. Absence of `hs_err_pid` Does Not Mean No Crash

If a process is killed by `SIGKILL`, the OOM killer, or container runtime kill, the JVM typically has no chance to run its fatal error handler to write `hs_err_pid`. Similarly, a host crash or power loss may not produce a file.

If a process disappears without a fatal log, check OS/container events, supervisor logs, exit status, and host lifecycle.

## 11. Comparing the Three Incident Groups

| Criterion | Application exception | `VirtualMachineError` | Process-level failure |
|---|---|---|---|
| Nature | `Exception` or business logic/IO error | Subclass of `Error` from severe JVM condition | Process/OS/container termination or crash |
| Has Java stack trace? | Usually yes if logged | Usually yes if observed/logged; may be missing if process crashes | Not necessarily |
| Scope | One operation, task, or thread | Usually severely affects thread/runtime | Entire process stopped or unable to run |
| Catchable? | Usually catchable by specific type | Language-catchable, but recovery should not be assumed | Cannot be caught in Java if killed by OS |
| Can process continue? | Usually yes | Possibly, but state may be unsafe | No; process has terminated |
| Primary evidence | Exception type, cause, request/task context | OOME message, stack, GC/native metrics | Exit status, OS/container events, fatal log/core dump |
| Remediation direction | Fix logic, controlled retry, return business error | Preserve evidence, analyze resource region, consider restart | Identify actor/OS reason, restore instance, prevent recurrence |

## 12. Triage Workflow When a Service Fails Suddenly or Disappears

### Step 1: Verify Whether the Process Is Alive

Check supervisor/orchestrator, PID, restart count, and termination timestamp. Do not start by assuming the last logged exception is the root cause.

### Step 2: Look for Java Evidence

- Find exception stack traces and cause chains.
- Identify exception/error type, thread name, and related request/task.
- Check uncaught exception logs.
- Check for `OutOfMemoryError`, `StackOverflowError`, or other `VirtualMachineError`.
- Check for `hs_err_pid*.log` and core dumps if present.

### Step 3: Look for OS/Container Evidence

- Check exit status and signal.
- Check kernel OOM logs, cgroup `memory.events`, or container state.
- For Kubernetes, inspect pod/container `lastState`, `reason`, events, and restart count.
- Check supervisor/system service logs to see what requested the stop/restart.

### Step 4: Correlate JVM Version and Configuration

Record vendor/build, command line, heap flags, GC selection, direct memory, thread stack, OOME flags, and container limits. The same exception message can have different causes depending on memory region and configuration.

### Step 5: Collect Corresponding Data

| Hypothesis | Evidence to collect |
|---|---|
| Java heap exhaustion | GC log, heap dump, JFR allocation, `jcmd GC.heap_info` |
| Metaspace/class loader growth | Metaspace metrics, class loading stats, heap dump/root path |
| Native/direct memory exhaustion | NMT, BufferPoolMXBean, RSS/PSS, OS mappings |
| Native thread creation failure | Thread dump, thread count, PID limits, `ulimit`, cgroup PID/memory |
| Stack overflow | Stack trace, recursion/call cycle, `-Xss`, and code path |
| Native crash | `hs_err_pid`, core dump, native library/build/symbols |
| OS/container kill | Exit status, kernel/cgroup/orchestrator events |

### Step 6: Determine Recovery Behavior

Decide whether to continue, stop the task, restart the process, or fail fast based on error type and data integrity. Do not infinitely retry an operation that causes OOME or a native crash. For transient business errors, retries require bounds, backoff, idempotency, and timeouts.

## 13. Investigation Support Commands

The following commands are examples; substitute PID and paths according to your actual environment.

Identify the JVM:

```bash
jcmd -l
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags
```

Check heap/GC:

```bash
jcmd 18420 GC.heap_info
jcmd 18420 GC.class_histogram
```

Collect a thread dump:

```bash
jcmd 18420 Thread.print -l > /tmp/threads.txt
```

Record JFR over a short window:

```bash
jcmd 18420 JFR.start name=incident settings=profile duration=120s filename=/tmp/incident.jfr
```

Check container cgroup v2 if access is available:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

`jcmd` commands require attaching to the target JVM. If the process is already dead, you cannot attach to query lost runtime state; use logs, dumps, and OS evidence recorded earlier.

## 14. Designing Logging and Monitoring to Avoid Losing Evidence

A production system should retain sufficient context to classify incidents:

- Exception class, cause chain, stack trace, and appropriate correlation/request ID.
- Thread name and task/request context.
- JVM vendor/version/build and key flags.
- Heap, Metaspace, direct buffer, thread count, and GC metrics.
- Process CPU, RSS/PSS, and container memory/PID metrics.
- Restart count, exit status, termination reason, and timestamp.
- Continuous JFR recording or GC logs when operational needs require historical data.

Do not log passwords, tokens, session cookies, or sensitive payloads in exception messages or diagnostic metadata. Heap dumps, core dumps, JFR files, and thread dumps can contain internal data; control permissions and retention.

### 14.1. Distinguishing Alerts by Symptom

- **Exception rate increases while process remains alive:** check business errors, dependencies, and thread/task failures.
- **OOME appears while process remains alive:** check OOME type, memory region, continuing threads, and fail-fast policy.
- **Process restarts without Java stack trace:** check exit status, OOMKilled, signal, and supervisor logs.
- **Fatal error log appears:** inspect problematic frame, native stack, JVM build, and related libraries.
- **Container restarts with memory event:** identify cgroup limit, RSS, and native/heap breakdown.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every exception kills the JVM | Uncaught exceptions usually terminate only the thread; the JVM can continue if non-daemon threads remain |
| Every `Error` is a `VirtualMachineError` | `LinkageError`, `AssertionError`, and `ThreadDeath` are separate branches |
| Every `VirtualMachineError` immediately kills the process | It is thrown during Java execution; the process may stay alive, but safe recovery should not be assumed |
| `OutOfMemoryError` is always a Java heap leak | It can be caused by Metaspace, direct buffers, native threads, array limits, or native memory |
| `unable to create native thread` requires increasing `-Xmx` | Check thread/PID limits, stacks, and native memory; increasing heap can reduce headroom |
| Catching `Throwable` and returning an error is good recovery | It can mask severe errors and continue running in an unsafe state |
| An uncaught exception on any thread exits the process | That thread terminates; the JVM shuts down only when no non-daemon threads remain or a termination command occurs |
| No `hs_err_pid` means the JVM did not crash | SIGKILL/OOM kill may give the JVM no chance to write a fatal log |
| Exit code 137 always proves OOM | Usually represents SIGKILL by Unix convention; must correlate kernel/container events |
| Shutdown hooks always run when a process exits | Hooks do not run on SIGKILL, halt, crash, or host power loss |
| `LinkageError` is a native crash | It is a Java Error about linking; a native crash is a different process/runtime event |

## 16. Knowledge Check

1. Distinguish `Exception`, `Error`, `VirtualMachineError`, and process-level failure.
2. Why does an uncaught exception in a worker thread not necessarily terminate the JVM?
3. How are exceptions from `ExecutorService.submit()` observed through `Future`?
4. Which common subclasses belong to `VirtualMachineError`?
5. Distinguish `Java heap space`, `Metaspace`, `Direct buffer memory`, and `unable to create native thread`.
6. Why is `StackOverflowError` typically related to recursion/call depth, and why is increasing `-Xss` not always the solution?
7. How does `LinkageError` differ from `VirtualMachineError`?
8. Why should you not catch `Throwable` and continue handling it like a business error?
9. Distinguish `ExitOnOutOfMemoryError`, `CrashOnOutOfMemoryError`, and `HeapDumpOnOutOfMemoryError`.
10. Why might SIGKILL/OOM killer produce no Java stack trace or `hs_err_pid`?
11. What evidence do exit code 137 and Kubernetes status `OOMKilled` provide, and what are their limitations?
12. Build a triage workflow when a JVM process disappears without an exception log.

## 17. Key Takeaways

Application exceptions are Java-layer errors that can be handled according to business contracts; uncaught exceptions typically terminate a thread rather than terminating the JVM by default. `VirtualMachineError` such as `OutOfMemoryError` and `StackOverflowError` signal severe runtime conditions and should not be treated as errors that can be arbitrarily retried. Process-level failures occur when the JVM crashes, is killed by the OS/container, or the process is instructed to exit; they may not generate Java exceptions or run shutdown hooks. During triage, verify process state, exception type, thread, JVM fatal log, exit status, kernel/cgroup events, and OOME configuration. Collect heap dumps, JFR, GC logs, thread dumps, NMT, or core dumps according to the specific hypothesis while protecting sensitive data in diagnostic artifacts.