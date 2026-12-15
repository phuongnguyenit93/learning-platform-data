# `Process.waitFor(Duration)`, Timeouts, and Interruption

> **Chapter:** Standard Library Additions — module **JAVA_VERSION_JAVA24**. This lesson introduces the **`Process.waitFor(Duration)`** overload added in Java 24, how to wait for a child process for a bounded duration, distinguishing **timeout** from **interruption**, and designing handling when a child process does not terminate on time. This knowledge is useful when building tools that run external commands, workers, compilers, batch jobs, or process orchestration systems on modern JDKs, alongside Stream Gatherers, the Class-File API, virtual threads, AOT, and security features.

**Current Status (November 2026):** `Process.waitFor(java.time.Duration)` is a **standard API**, added in **JDK 24** (JDK-8336479), is not preview/incubator, and continues to exist in **JDK 25–27**. The older `waitFor(long, TimeUnit)` method **remains supported**; the new overload adds a readable way to express a duration without automatically changing process lifecycle or termination policy. **JDK 26** adds `Process.close()`/`Closeable`; avoid `try (Process p = ...)` if the code must compile for **JDK 24**.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish the **parent JVM**, **child native process**, **waiting thread**, and **process exit value**.
2. Use `Process.waitFor(Duration)` properly, determining the meaning of boolean `true/false` and `InterruptedException`.
3. Understand `Duration.ZERO`, negative durations, `null`, and the case where the child has already terminated before the call.
4. Choose a bounded wait duration using `Duration.ofMillis`, `ofSeconds`, or application configuration.
5. Handle timeouts via `destroy()` → bounded wait → `destroyForcibly()` if truly necessary; never confuse a timeout with automatic termination.
6. Distinguish `InterruptedException` on the parent thread from the fact that **the child process may still be running**.
7. Restore interrupt status when choosing not to rethrow the exception, and clean up the process appropriately when a request/task is canceled.
8. Avoid deadlocks caused by failing to consume the child's **stdout/stderr**.
9. Compare `waitFor()`, `waitFor(long, TimeUnit)`, `waitFor(Duration)`, and `onExit()`.
10. Write tests for timeout, exit code, interruption, cleanup, and behavior across Windows/Linux/macOS.

**Prerequisites:** JDK **24+** and basic Java knowledge of `ProcessBuilder`, `Thread`, and `Duration`. Examples use pure Java with no external libraries, and do not require `--enable-preview` or `--add-modules`.

## 2. Process, Thread, and Timeout Are Three Distinct Concepts

A Java program typically launches a child process with `ProcessBuilder.start()`. Afterward, it can send input, read output, monitor liveness, wait for exit, or request the process to terminate.

~~~mermaid
flowchart TD
    A["Java application / parent JVM"] --> B["ProcessBuilder.start()"]
    B --> C["Child native process"]
    A --> D["Thread calling waitFor(Duration)"]
    D --> E{"Did child exit before deadline?"}
    C --> E
    E -->|"Yes"| F["true → safe to read exitValue()"]
    E -->|"No"| G["false → timeout, child may still be alive"]
    D -. "Thread interrupted" .-> H["InterruptedException<br/>does not imply killing child"]
    G --> I["Business decision:<br/>keep waiting / cancel / destroy"]
~~~

Four actions must be kept separate:

| Action | What happens | What must not be assumed |
|---|---|---|
| `new ProcessBuilder(...).start()` | OS/JVM spawns a process for a supported command | Does not guarantee the process will finish quickly |
| `p.waitFor(Duration.ofSeconds(2))` | Calling thread **waits at most** a duration for the process to exit | **Does not automatically terminate the child** on expiration |
| `Thread.interrupt()` on the waiting thread | May cause `waitFor` to throw `InterruptedException` | Not a command that sends a kill signal to the child |
| `p.destroy()` or `destroyForcibly()` | Requests the OS to terminate the process | Does not guarantee the process **has exited immediately** |

**A timeout is the parent thread's waiting limit; it is not a CPU-time limit, not an OS-enforced "deadline", and does not alter the child's internal algorithm.**

## 3. Exact Contract of `Process.waitFor(Duration)`

Method signature, published in Java SE 24:

~~~java
public boolean waitFor(java.time.Duration duration)
        throws InterruptedException
~~~

The method belongs to `java.lang.Process`, so **no import is needed for `Process`**, though you need to import `java.time.Duration`.

### Return Values

| State | `Duration` | Result |
|---|---|---|
| Process **already terminated** before call | Positive, zero, or negative | **`true`** immediately |
| Process **still running** | `Duration.ZERO` | **`false`** immediately |
| Process **still running** | `Duration.ofSeconds(-1)` | **`false`** immediately |
| Process **still running** | Positive and exits within wait window | **`true`** |
| Process **still running** | Positive and has not exited when wait window expires | **`false`** |
| Thread interrupted while waiting | Any duration, if interrupted during wait | **`InterruptedException`** |
| Duration is `null` | Invalid | **`NullPointerException`** |

**Ordering matters:** If the child has already exited, `waitFor(Duration.ZERO)` can return `true`; you cannot write a test asserting "every zero timeout always returns false."

**Do not confuse `true` with success:** `true` only says **the child has exited**. Success/failure status must be read via **`p.exitValue()`**, after knowing the child has actually terminated.

**Implementation detail:** The Javadoc specifies that the **default implementation** of `waitFor(Duration)` checks for process termination by polling `exitValue()`. Concrete `Process` implementations are encouraged to override it to wait more efficiently. Therefore, do not infer from the `Duration` parameter that it is a nanosecond-accurate timer or that all implementations use the exact same OS wait mechanism.

Example:

~~~java
boolean exited = p.waitFor(Duration.ofSeconds(5));

if (exited) {
    int code = p.exitValue();
    System.out.println("Process exited, code=" + code);
} else {
    System.out.println("Did not finish within 5 seconds");
}
~~~

The snippet above is a **code fragment inside a Java method that already has `Process p`**, not a standalone file. When receiving `false`, **do not blindly call `exitValue()`**: if the process is still running, `exitValue()` can throw `IllegalThreadStateException`.

### Does It Always Wait to Exact Nanoseconds?

No. `Duration` has nanosecond resolution, but **actual elapsed time** depends on the JVM, OS scheduler, how the implementation waits on the process, and observation overhead. The Java API only describes the wait duration; it does not guarantee wall-clock microsecond/nanosecond precision.

## 4. Comparing Process Waiting Overloads

| API | Result | Has timeout? | Since version | Best suited for |
|---|---|---|---|---|
| `int waitFor()` | **Exit code** | No | Very early Java | When allowed to wait until child exits |
| `boolean waitFor(long n, TimeUnit unit)` | **Has exited?** | Yes | Java 8 | Projects needing compatibility with older JDKs |
| **`boolean waitFor(Duration duration)`** | **Has exited?** | Yes | **Java 24** | New code targeting Java 24+ |
| `CompletableFuture<Process> onExit()` | Future completing when process exits | Asynchronous via future; timeout by orchestration | Java 9 | Async monitoring, composing futures |

Equivalent intent example:

~~~java
// API present since Java 8, still supported:
boolean a = process.waitFor(1500, java.util.concurrent.TimeUnit.MILLISECONDS);

// Standard API added in Java 24:
boolean b = process.waitFor(java.time.Duration.ofMillis(1500));
~~~

These are **two separate waits on the same process** if run sequentially; do not use them as a head-to-head benchmark in the code above. They simply illustrate two equivalent ways to express a duration.

**Why did Java 24 add the new overload?** Previously, callers had to pass a **primitive number and a time unit** as two arguments, making it easy to mix up milliseconds/seconds. `Duration` is a time object already used in many Java APIs such as `Thread.sleep(Duration)` and `Thread.join(Duration)`. The new overload makes intent clearer.

**Do not remove `waitFor(long, TimeUnit)` from migration docs** as a removed legacy API; it still exists on JDK 27 and is the exact compatibility choice for applications that must run on **JDK 21**.

## 5. Complete Example: Spawning a Child Using the Running Java Runtime

An example invoking `"sleep"` on Linux will not run directly on Windows; `"cmd /c timeout"` is Windows-specific. To avoid OS dependencies, we can use **the same installed JVM** as the child process.

Create the file **`ProcessDurationDemo.java`**:

~~~java
import java.nio.file.Path;
import java.time.Duration;

public class ProcessDurationDemo {

    public static void main(String[] args) throws Exception {
        // Child mode: simulate a long-running task.
        if (args.length == 1 && args[0].equals("child")) {
            Thread.sleep(Duration.ofSeconds(6));
            System.exit(7); // Non-zero exit code for illustration.
        }

        String javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin",
                System.getProperty("os.name").startsWith("Windows")
                        ? "java.exe" : "java"
        ).toString();

        ProcessBuilder pb = new ProcessBuilder(
                javaExecutable,
                "-cp",
                System.getProperty("java.class.path"),
                ProcessDurationDemo.class.getName(),
                "child"
        );

        // Demo child does not return output: avoid stdout/stderr pipe blocking.
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = pb.start();
        try {
            // Wait limit much shorter than child sleep duration.
            boolean exited = child.waitFor(Duration.ofMillis(300));

            System.out.println("Finished before timeout: " + exited);

            if (!exited) {
                // Timeout does NOT automatically kill child.
                child.destroy(); // Request normal termination first.
                if (!child.waitFor(Duration.ofSeconds(2))) {
                    child.destroyForcibly();
                    if (!child.waitFor(Duration.ofSeconds(3))) {
                        throw new IllegalStateException(
                                "Child did not terminate after escalation");
                    }
                }
            }

            // At this point we know the child has terminated.
            System.out.println("Child exited; exit code=" + child.exitValue());
        } catch (InterruptedException ex) {
            // Caller canceled while waiting: do not leave child orphaned.
            child.destroyForcibly();
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            // Best-effort cleanup if another error branch occurred.
            if (child.isAlive()) {
                child.destroyForcibly();
            }
        }
    }
}
~~~

Compile and run with JDK 24+:

~~~shell
java --version
javac ProcessDurationDemo.java
java ProcessDurationDemo
~~~

Example output **on an OS/JVM where the child terminates in time**:

~~~text
Finished before timeout: false
Child exited; exit code=<OS-assigned code after termination>
~~~

The line `<OS-assigned code after termination>` is a **descriptive placeholder**, not a fixed number. Across Windows/Linux/macOS, the exit code of a killed child can vary. **Do not hard-code `7`** in the timeout branch: the child was stopped before getting a chance to call `System.exit(7)`.

### Lessons from the Program

1. `Path.of(java.home, "bin", ...)` locates the Java executable in **the currently running JDK runtime**, independent of the `PATH` variable when launching the child process.
2. `ProcessBuilder` takes the command as **separate arguments**, not a manually concatenated shell string.
3. `redirectOutput/redirectError(DISCARD)` keeps the example from filling pipes; **do not discard diagnostic logs** in production.
4. `waitFor(Duration.ofMillis(300))` only sets a wait bound. If it returns `false`, parent code **actively** decides to stop the child.
5. `destroy()` requests termination, after which **you must wait again**; if it does not exit, `destroyForcibly()` is the stronger escalation step.
6. `exitValue()` is only called after a wait confirms the child has terminated.
7. If the caller is interrupted, the program **actively requests child termination**, restores the interrupt status, and propagates the exception to the caller.

**No Java API guarantees that every native process on every OS stops within a fixed number of milliseconds.** Production systems must log kill/timeout failures and have operational permissions/procedures to deal with stubborn children. After `destroyForcibly()`, termination may **not be instantaneous**.

## 6. Timeout Does Not Automatically Terminate a Process

A common mistake:

~~~java
Process p = new ProcessBuilder("external-tool", "--work").start();
boolean done = p.waitFor(Duration.ofSeconds(10));

if (!done) {
    System.err.println("Timeout");
    // Mistake: returning immediately, forgetting the process is still alive!
}
~~~

The snippet above also **does not handle I/O streams** and is not a standalone program. It illustrates **detecting expiration without cleanup**.

### Recommended Policy

~~~text
waitFor(timeout)
    │
    ├── true  ──► read exitValue() ──► handle code 0 / non-zero
    │
    └── false ──► record timeout
                      │
                      ├── Application allows job to continue?
                      │       └── retain ProcessHandle/owner to manage
                      │
                      └── Must stop job?
                              │
                         destroy()
                              │
                       waitFor(grace)
                              │
                         ┌────┴─────┐
                         │          │
                      exited     not exited
                         │          │
                      cleanup   destroyForcibly()
                                    │
                               waitFor(limited)
                                    │
                             report if still alive
~~~

Essential production points:

- Only **kill the child** if timeout is a **business cancellation condition**, not because every timed measurement must destroy the process.
- Use a **grace period** for applications needing shutdown hooks, data flushing, or file closing.
- If `destroy()` is insufficient, `destroyForcibly()` should be used conditionally with a wait bound; then log an error if the child has not exited.
- **Do not** treat `destroyForcibly()` as equivalent to "process is dead": the Javadoc notes you may need to wait after calling it.
- Manage **process descendants** separately: a shell/script can spawn grandchild processes, and stopping the parent process does not guarantee all children/grandchildren have terminated. `ProcessHandle.descendants()` helps observe them, though traversal can have races and must follow OS policy.
- Close parent/child streams properly to avoid leaking file descriptors or leaving processes waiting for EOF.

### Exit Code Has Its Own Meaning

Even when `waitFor` returns `true`, the process can still fail:

~~~java
if (p.waitFor(Duration.ofSeconds(10))) {
    if (p.exitValue() != 0) {
        throw new IllegalStateException(
                "Child failed with code " + p.exitValue());
    }
} else {
    // Timeout branch.
}
~~~

This snippet assumes an already created `Process p`. The **boolean** indicates **whether it has exited**, whereas the **`int` exit code** is the completion status provided by the child/OS.

## 7. Interruption: Cancels Waiting, Does Not Kill the Child by Default

`InterruptedException` occurs when the **thread calling `waitFor`** is interrupted while waiting. This is a control signal to the **parent thread**, not a signal automatically sent to the child process.

~~~mermaid
sequenceDiagram
    participant M as Coordinator Thread
    participant W as Thread in waitFor
    participant P as Child Process
    W->>P: waitFor(Duration.ofSeconds(30))
    M->>W: interrupt()
    W-->>M: InterruptedException
    Note over P: Child process may still be running
    W->>P: destroy / destroyForcibly if policy cancels job
~~~

**Handling rules:**

- If the method declares `throws InterruptedException`, you can clean up and **propagate** to the caller.
- If the method **catches the exception without rethrowing**, call `Thread.currentThread().interrupt()` to **restore the interrupt status** for the caller, unless an explicit contract specifies otherwise.
- `InterruptedException` normally **clears the interrupt status** when thrown from a blocking operation; restoring it is necessary if you want to pass the cancellation signal via the flag.
- If policy requires stopping the child too when the caller is canceled, call `destroy/destroyForcibly` and track cleanup. Do not assume a thread interrupt has permission to terminate arbitrary system processes.
- Do not catch and ignore the exception to loop `waitFor` forever: the system might never be able to cancel the task.

### Example Simulating Interruption in a JVM Test

This is a **code snippet added to a test** after creating a long-lived `Process child`:

~~~java
Thread watcher = Thread.ofPlatform().start(() -> {
    try {
        boolean done = child.waitFor(Duration.ofSeconds(30));
        System.out.println("watcher result=" + done);
    } catch (InterruptedException ex) {
        // Policy: stop waiting, but preserve signal for caller.
        Thread.currentThread().interrupt();
        System.out.println("watcher interrupted");
    }
});

Thread.sleep(Duration.ofMillis(200));
watcher.interrupt();
watcher.join(Duration.ofSeconds(2));

// The child's owner remains responsible for stopping/cleaning up the child.
child.destroyForcibly();
~~~

**Does not compile standalone:** `child` must come from `ProcessBuilder.start()` in a test program. Thread scheduling varies across OSes, so only use output as **observation**, never hard-coding that a thread enters `waitFor` at an exact nanosecond. If the child already exited before the interrupt, the watcher may return a normal result.

### Why Not Leave the Interrupt Status Set and Keep Calling Blocking APIs?

If you restore the flag and continue to another interruptible blocking operation, that operation may **immediately throw `InterruptedException`**. This is an intentional consequence of preserving the cancellation signal; therefore, after catching an interrupt, the clearest path is usually to **clean up and return/propagate**, rather than continuing the workflow as if nothing happened.

## 8. Managing stdout/stderr to Avoid Deadlock

`Process.waitFor(Duration)` is only useful if the child is actually able to **complete**. Per the Javadoc, OS pipes have finite capacity: if the child writes a lot to stdout/stderr while the parent **does not read**, the child can block on a full pipe and never finish; `waitFor` will then time out even though computation finished.

~~~text
Child process:
  continuously writes stdout/stderr
          ↓
OS pipe fills up
          ↓
child blocks on write
          ↓
parent only calls waitFor(), does not read
          ↓
timeout / deadlock
~~~

### Three Safe Strategies

| Strategy | When to use | Notes |
|---|---|---|
| `redirectOutput(Redirect.DISCARD)` + `redirectError(DISCARD)` | Tests not needing output, output has no business value | Loses logs; do not use to hide production errors |
| `redirectErrorStream(true)` + `inheritIO()` or log-file redirect | Running commands with continuous logs | Can expose data if pushing stdout/stderr to public console/logs |
| Read stdout/stderr **concurrently** with worker threads/async drains | Need to capture output while preserving independent timeout | Limit buffer sizes, encoding, output-order, and reader cleanup |

### Example Redirecting to a Managed Log File

~~~java
import java.io.File;
import java.time.Duration;

ProcessBuilder pb = new ProcessBuilder("my-tool", "--version");
pb.redirectErrorStream(true); // Merge stderr into stdout.
pb.redirectOutput(ProcessBuilder.Redirect.appendTo(
        new File("child.log")));

Process p = pb.start();
boolean ended = p.waitFor(Duration.ofSeconds(5));
~~~

This is a structural snippet to place inside a method handling checked exceptions; `my-tool` is only a **placeholder command**, not an existing binary. In production, pick a log path with valid permissions, rotation, and quota; if the child produces heavy output, the file can grow quickly. Never pass **untrusted input** directly as the executable/argument name or concatenate uncontrolled shell commands.

### What If Output Must Be Captured in Memory?

**Do not** call `p.inputReader().readAllLines()` **before** `waitFor(Duration)` if the child might never close stdout: reading everything can block indefinitely and defeat the timeout. Design an independent reader, limit bytes/lines, or redirect to a file first and use a tool/task with its own deadline.

**Do not ignore stdin:** If the child waits for input or EOF from `getOutputStream()`, it may fail to exit. When no input is needed, close the output stream or configure `redirectInput` appropriately instead of leaving the child waiting forever.

## 9. Edge Cases: `Duration.ZERO`, Negative, `null`, Very Small Durations

### Zero or Negative

~~~java
// Assuming p is a valid Process:
boolean poll1 = p.waitFor(Duration.ZERO);
boolean poll2 = p.waitFor(Duration.ofMillis(-5));
~~~

Both calls effectively **check whether the process has exited without waiting further**. The result can be `true` if the process has already terminated; if it is still alive, `false`.

**Do not confuse with `Thread.sleep(Duration.ZERO)`**, because `sleep` does not wait on a child and has its own contract.

### Null

~~~java
// Invalid:
p.waitFor((Duration) null); // NullPointerException
~~~

Do not use `null` to mean "no timeout." To wait until the child exits, use `p.waitFor()` (which returns the exit code); for an explicit bound, pass a positive `Duration`.

### Small Durations and Wall-Clock Time

~~~java
boolean exited = p.waitFor(Duration.ofNanos(1));
~~~

You cannot use this code to claim the JVM supports **one-nanosecond precision** for process termination. This is a timeout with a very small nominal length, but process inspection, thread scheduling, and IPC overhead introduce latency that varies by OS.

### Very Large Durations

`Duration` can represent values larger than the nanosecond range of a `long`. The `waitFor(Duration)` API is responsible for handling valid durations per the JDK contract; however, in business logic you should enforce **reasonable bounds** via validated configuration to keep children from being held indefinitely. Do not manually convert `duration.toNanos()` if that could **overflow**; pass the `Duration` directly to the API whenever possible.

### Exited with Non-Zero Exit Code

~~~java
boolean exited = p.waitFor(Duration.ZERO);
if (exited) {
    System.out.println("Code=" + p.exitValue()); // May be non-zero.
}
~~~

And remember that the process can finish **right after `waitFor` returns `false`**, so `false` is not a permanent state measurement. After a timeout, you can re-check or apply a termination policy per business rules.

## 10. `onExit()`: Asynchronous Monitoring Instead of Blocking a Thread

`Process.onExit()` has existed since Java 9 and returns a `CompletableFuture<Process>`. It lets you register follow-up steps after the child exits without requiring the coordinating thread to block in `waitFor` immediately.

~~~java
// Assuming Process p already exists:
java.util.concurrent.CompletableFuture<Process> finished = p.onExit();

finished.thenAccept(exited ->
        System.out.println("Child exit code=" + exited.exitValue()));
~~~

**Practical differences:**

| `waitFor(Duration)` | `onExit()` |
|---|---|
| Calling thread waits boundedly in a synchronous call | Returns a future immediately to attach subsequent steps |
| Returns boolean, can throw `InterruptedException` | Returns `CompletableFuture<Process>` |
| Timeout is a direct parameter of the API | Timeout must be managed by the future/orchestrator |
| Easy to use for sequential CLIs/batches | Suitable for coordinating multiple children without blocking the coordinator thread |
| Still must handle child on timeout | Still must handle child when future times out |

### The `CompletableFuture.orTimeout` Trap

~~~java
// Assuming Process p from ProcessBuilder.start():
var future = p.onExit()
        .orTimeout(2, java.util.concurrent.TimeUnit.SECONDS);
~~~

`orTimeout` completes the future **exceptionally** upon expiration; **it does not kill the process**. Similarly, canceling the future normally **does not replace** the responsibility to manage the native child's lifecycle.

If using futures for multiple processes, an owner must hold the `Process`/`ProcessHandle` to **destroy/clean up** when orchestration decides to cancel.

### Which Should You Choose?

- A CLI or simple task needing the result before continuing: `waitFor(Duration)` is concise and easy to follow.
- Handling many concurrent processes, pipelines, or event-driven orchestration: `onExit()` and callbacks fit better.
- Needing deadline cancellation while capturing stdout/stderr: combine a **bounded wait/future** with **I/O drains** and a clear **cancellation policy**.

## 11. Virtual Threads and Interruption

On JDK 24, virtual threads are a standard feature present since Java 21. You **can** call `waitFor(Duration)` from a virtual thread just like other Java threads:

~~~java
// Illustrative snippet in a method with Process p:
Thread waiter = Thread.ofVirtual().start(() -> {
    try {
        boolean ended = p.waitFor(Duration.ofSeconds(5));
        System.out.println("ended=" + ended);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});
~~~

**What does not change:**

- `Duration` is still the call's timeout, not an enforced execution limit on the child.
- If the virtual thread is interrupted, `waitFor` can still throw `InterruptedException`; the child is not automatically killed.
- Cleanup logic and stdout/stderr handling are still required.
- Virtual threads do not make native processes shorter or automatically clean up descendants.

**Do not conflate** JEP 491 (virtual threads and improved synchronization in JDK 24) with `Process.waitFor(Duration)`. These are distinct changes; if optimizing throughput for an application that spawns many subprocesses, benchmark simultaneous JVM/OS processes, file descriptors, CPU, and system limits — not just virtual thread counts.

### Structured Cancellation Differs from Subprocess Cancellation

A canceled task can interrupt the virtual thread waiting on the child. However, the native child lives **outside the Java task tree**; it still needs a process owner to guarantee lifecycle management. Before integrating subprocesses into structured concurrency, clearly define: who holds the `Process`, who is allowed to kill it, what signal is sent on task timeout, who consumes logs, and who ensures the exit status is recorded.

## 12. JDK 24 Compatibility vs JDK 21 and JDK 26+

### JDK 24 and JDK 25

~~~shell
javac --release 24 ProcessDurationDemo.java
java ProcessDurationDemo
~~~

The main examples use `Process.waitFor(Duration)` and **do not** use the `Process.close()` API, so they remain Java 24 source-compatible under normal conditions. If a machine uses JDK 25 but needs to verify source/API target 24, `--release 24` is appropriate. The feature requires no preview flags.

### JDK 21 — Older Timed Wait API Still Exists

If a project must support Java 21 LTS, `Process.waitFor(Duration)` **does not exist** at the JDK 21 API level. Switch the call to:

~~~java
boolean completed = process.waitFor(
        5, java.util.concurrent.TimeUnit.SECONDS);
~~~

This is a supported API, not a removed legacy one. When targeting Java 21, `process.waitFor(Duration.ofSeconds(5))` will fail to compile under `javac --release 21`.

Do not try to "fix" it with reflection or `--enable-preview` on Java 21: the method genuinely **does not exist** in Java 21.

### JDK 26 and 27 — `Process` Implements `Closeable`

**Starting in JDK 26**, `Process` implements `Closeable` and has `close()`. Therefore, on JDK 26+ you may see the pattern:

~~~java
// ONLY use when targeting JDK 26+:
try (Process p = new ProcessBuilder("my-tool", "--version").start()) {
    // Manage streams and read results as required.
    p.waitFor(Duration.ofSeconds(5));
}
~~~

**Do not copy this pattern to JDK 24**, because `Process` does not implement `AutoCloseable` there. Also do not treat `close()` as an automatic "timeout-safe kill": the JDK 26/27 Javadoc states `close()` closes I/O streams and then **waits for the process to terminate**, so it can block for a long time if the child is still running. When handling timeouts, **you still need a separate lifecycle strategy** before closing `Process`.

| Feature | JDK 21 | JDK 24 | JDK 25 | JDK 26–27 |
|---|---|---|---|---|
| `waitFor()` | Yes | Yes | Yes | Yes |
| `waitFor(long, TimeUnit)` | Yes | Yes | Yes | Yes |
| **`waitFor(Duration)`** | **No** | **Yes, standard** | Yes | Yes |
| `onExit()` | Yes | Yes | Yes | Yes |
| `Process.close()/Closeable` | No | No | No | **Since 26** |

**Upgrade principle:** Evaluate both the **binary's minimum API** and the **actual runtime** in production. A program compiled against the JDK 24 API cannot be expected to run on Java 21 merely because `Duration` already existed in Java 21.

## 13. Timeout Policy for Real-World Applications

In systems running external programs, separate the timeouts:

| Interval | Meaning | Mechanism |
|---|---|---|
| **Start timeout** | Time waiting for the child to become ready | Readiness protocol or health check, not just `waitFor` |
| **Execution timeout** | Time the job is allowed to run | `waitFor(Duration)` or orchestrator deadline |
| **Graceful shutdown timeout** | Wait period after `destroy()` | Second `waitFor(Duration.ofSeconds(...))` |
| **Forced shutdown timeout** | Wait period after `destroyForcibly()` | `waitFor(Duration...)` + alert if still alive |
| **Output-drain timeout** | Window for readers to finish after child exit | Dedicated future/thread/stream policy |

A common mistake is **double-counting timeouts** and waiting longer than the overall deadline:

~~~text
Maximum observed time:
  execution timeout  = 10 s
  graceful timeout   =  2 s
  forced timeout     =  3 s
  -------------------------
  total may be roughly 15 s + overhead
~~~

If an SLO specifies **10 seconds total**, compute a shared deadline using `System.nanoTime()` (used for measuring elapsed intervals, not `System.currentTimeMillis()`, which is unsuitable for stable interval measurement) and calculate the **remaining duration** before each wait. Do not keep adding new grace periods while ignoring the total budget.

### Helper Pattern for Validating Configured Timeouts

~~~java
import java.time.Duration;

// Snippet placed in a configuration class:
static Duration validateTimeout(Duration timeout) {
    if (timeout == null || timeout.isNegative() || timeout.isZero()) {
        throw new IllegalArgumentException("timeout must be positive");
    }
    if (timeout.compareTo(Duration.ofMinutes(5)) > 0) {
        throw new IllegalArgumentException("timeout too large");
    }
    return timeout;
}
~~~

In the core Java API, zero/negative durations are meaningful (`poll`); however, when used as a **job execution limit**, you should **validate it as positive** to prevent misconfiguration from causing jobs to appear timed out immediately. This is a business decision, **not** a requirement that every `Process.waitFor(Duration)` call must be positive.

### Command Safety and Secret Management

- Use `ProcessBuilder` with an **argument list** rather than concatenating shell strings from user input.
- Only allow executables with explicit paths or an allowlist.
- Set working directory and env vars following least privilege; do not print secrets in logs or process args.
- Do not run untrusted code directly under the same privileged container/OS account; use an appropriate process/container sandbox.
- If the child can spawn descendants, enforce process-tree and cleanup policies at the OS/orchestrator level.

## 14. Automated Testing of Edge Cases

A good test must specify **what it is verifying** instead of using tiny millisecond numbers and hoping the scheduler behaves identically every time.

| Case | Setup | Expected Verification |
|---|---|---|
| Child finishes before deadline | Child exits quickly, sufficiently long timeout | `waitFor(Duration) == true` |
| Child fails with non-zero exit code | Child returns `System.exit(7)` | `waitFor` returns true, `exitValue() == 7` |
| Child still running, zero duration | Child intentionally waits on input/sleep | `waitFor(Duration.ZERO) == false` while alive |
| Child already exited, zero duration | Wait for child via `waitFor()` first | `waitFor(Duration.ZERO) == true` |
| Negative duration | Child still alive | `waitFor(Duration.ofMillis(-1)) == false` |
| Null duration | Pass cast null to select overload | `NullPointerException` |
| Positive timeout | Child sleeps for several seconds, shorter timeout | `false`, child may still be alive and is cleaned up |
| Interrupt waiting thread | Child running, interrupt watcher | `InterruptedException`, cleanup per policy |
| Large stderr/stdout | Child emits continuous output | No deadlock thanks to redirect or drains |
| Child ignores graceful kill | Child simulates ignoring signal where OS permits | Escalate `destroyForcibly` and wait again |
| Parent spawns many children | Multiple concurrent subprocesses | No leak of processes, streams, threads/handles |
| Target Java 21 build | `javac --release 21` | Code with `waitFor(Duration)` must fail with missing overload |
| Target Java 24 build | `javac --release 24` | Main example compiles without preview |

**Avoid overly tight timing tests:** Do not use `Duration.ofMillis(1)` to prove scheduler precision; use timeouts that cleanly separate child work duration from parent wait duration, and assert conditions rather than hard-coding exact millisecond timings.

### A Simple Negative Test

~~~java
// Assuming p ran and was confirmed to have exited:
p.waitFor();
if (!p.waitFor(Duration.ZERO)) {
    throw new AssertionError("Process exited yet waitFor(ZERO) returned false");
}
~~~

This is a **code fragment**, not a standalone file. `p.waitFor()` can wait indefinitely; only use it in tests when the child is guaranteed to exit quickly, or replace it with a bounded wait followed by assertion.

### Using a Diagnostic Command for API Target

~~~shell
java --version
javac --version
javac --release 24 ProcessDurationDemo.java
java ProcessDurationDemo
~~~

If using a JDK 24 compiler, `javac ProcessDurationDemo.java` works without `--release 24`. Do not pass `--release 24` to a **JDK 21** compiler, because the older compiler does not know about future release targets.

## 15. Common Errors and Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `no suitable method found for waitFor(Duration)` | Compile target before JDK 24, or wrong runtime/compiler | Use JDK 24+ or the `waitFor(long, TimeUnit)` overload if still supporting Java 21 |
| `waitFor(Duration)` returns false | Child did not exit within wait limit, or duration non-positive | Check timeout and workload; inspect/clean up child per policy |
| `waitFor(Duration.ZERO)` returns true | Child had already exited before the call | Matches API contract, not a bug |
| `waitFor` returns true yet task failed | Child exited with non-zero exit code | Read `exitValue()` and stderr |
| `IllegalThreadStateException` calling `exitValue()` | Process has not terminated yet | Only call after `waitFor == true` or `waitFor()` |
| `InterruptedException` | Waiting thread was interrupted | Clean up child appropriately; propagate or re-interrupt |
| Child still running after timeout | Timeout does not auto-kill | `destroy()`, bounded grace, `destroyForcibly()` when needed |
| Child does not exit after `destroyForcibly()` | OS scheduling/process state, permissions, OS behavior | Bounded re-wait, alert/supervisor handling |
| Process hangs indefinitely though child logic finished | stdout/stderr pipe full, stdin waiting for EOF | Drain/redirect I/O properly |
| `readAllLines()` blocks, timeout never takes effect | Parent reads all output **before** bounded wait | Independent reader or redirect; coordinate deadline |
| `try (Process p = ...)` fails to compile on JDK 24 | `Process` does not implement `Closeable` prior to JDK 26 | Manage streams + lifecycle manually when targeting 24 |
| `onExit().orTimeout` future times out but child remains | Future timeout does not auto-kill process | Terminate native process separately |
| Different results between Windows/Linux | Different OS process status, signals, shell, commands | Use portable Java child, do not hard-code exit code when killed |
| Grandchild processes left behind | Only destroyed parent, did not manage tree | Look at `ProcessHandle.descendants()`, use OS process-group policy |
| Calling `Runtime.exec(String)` with untrusted input | Complex command/argument quoting and shell semantics | Use `ProcessBuilder(List<String>)`, validate executable/args |

## 16. Practice Exercises

1. **Read the contract:** Explain why `waitFor(Duration.ofSeconds(2)) == true` does not mean the command succeeded.
2. **No-wait polling:** Call `Duration.ZERO` and `Duration.ofMillis(-1)` while the child is still running; after the child exits, call them again and compare.
3. **Old vs. new call:** Write a `waitFor(1500, MILLISECONDS)` call and an equivalent `Duration` call without changing how the return value is handled.
4. **Timeout:** Run `ProcessDurationDemo` and explain why the program explicitly calls `destroy()` after `waitFor` returns false.
5. **Exit code:** Change child mode to exit immediately with `System.exit(7)` and use a long timeout to verify `true` and `exitValue() == 7`.
6. **Interruption:** Wait on a child from a platform thread, send `interrupt()` from another thread; distinguish the interrupt status from the child's liveness.
7. **Reading output:** Replace `DISCARD` with `redirectErrorStream(true)` and bounded logging. Explain how to avoid filling the stdout pipe.
8. **Avoid `readAllLines` before bounded wait:** Write a buggy example and replace it with a reader thread/future with a cleanup policy.
9. **Graceful then forced:** Design two wait windows `grace`/`force`, handling the case where the child remains alive after both.
10. **Virtual threads:** Call `waitFor(Duration)` from a virtual thread; demonstrate that parent timeout does not automatically stop the child.
11. **JDK compatibility:** Explain why `Process.waitFor(Duration)` compiles on JDK 24 but fails with `--release 21`; why `try (Process p = ...)` only applies starting in JDK 26.
12. **Total deadline:** A workflow has execution=10s, grace=2s, force=3s. Propose how to cap the **total budget** rather than defaulting to waiting up to 15 seconds.
13. **Process tree:** A shell command spawns two worker children and then the shell exits. Why does `Process.waitFor(...)` on the shell not prove both workers have exited?
14. **Security:** Analyze why command arguments should be passed via `ProcessBuilder` instead of concatenating a shell command from user-provided input.

**Completion criteria:** You use `waitFor(Duration)` properly in Java 24+, understand **`true` = process terminated** and **`false` = timeout/zero wait**, clean up the child per policy on timeout or interruption, manage I/O to avoid deadlocks, and clearly distinguish APIs added in JDK 24 from the `Process.close` improvement in JDK 26.

## 17. Official References

1. Oracle, [JDK 24 Release Notes — New Method Process.waitFor(Duration), JDK-8336479](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — confirms the overload added in JDK 24.
2. Oracle, [`Process` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Process.html) — `waitFor(Duration)`, timeout, interruption, `exitValue`, `destroy`, and I/O deadlock.
3. Oracle, [Java SE 24 New API List](https://docs.oracle.com/en/java/javase/24/docs/api/new-list.html) — `Process.waitFor(Duration)` has `Since 24`.
4. Oracle, [`Process` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Process.html) — overload remains present and reflects current process management guidance.
5. Oracle, [`ProcessBuilder` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessBuilder.html) — running subprocesses, command arguments, input/output/error redirection, and environment.
6. Oracle, [`ProcessBuilder.Redirect` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessBuilder.Redirect.html) — `DISCARD`, `INHERIT`, and file redirection.
7. Oracle, [`Duration` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/Duration.html) — creating and checking durations.
8. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — `sleep(Duration)`, `join(Duration)`, interrupt semantics.
9. Oracle, [`ProcessHandle` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessHandle.html) — children/descendants/isAlive and process-tree management.
10. Oracle, [`CompletableFuture` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — `orTimeout` and asynchronous orchestration.
11. Oracle, [`Process` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html) — `Process.close()` introduced in JDK 26, not used when targeting Java 24.

> **Remember:** `Process.waitFor(Duration)` **only waits**, it does not automatically kill the native child. `true` says **exited**, not **exit code is 0**; `false` says not exited within the wait time or non-positive duration. `InterruptedException` is a signal to the **waiting thread**, not the child. Ensure cleanup, stdout/stderr handling, and total time limits at the orchestration layer. **Standard API since Java 24; `Process.close()` only since Java 26.**
