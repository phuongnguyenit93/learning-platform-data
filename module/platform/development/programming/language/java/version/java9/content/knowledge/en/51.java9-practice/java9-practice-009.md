# Monitoring Child Processes with Timeouts and Output Handling in Java 9+

**Topic:** Java 9 Integrated Practice. This lesson builds a mechanism to launch a child program, monitor its lifecycle, collect stdout/stderr, enforce execution deadlines, handle failures, and reclaim resources properly. It uses `ProcessBuilder`, `Process`, `ProcessHandle`/`onExit()`, and APIs still supported in modern JDKs. The main example **compiles with Java 17** and runs on Windows, Linux, and macOS given a compatible JDK.

> **Principle:** A child process can hang forever if you **simply call `waitFor()` without draining stdout/stderr**: OS pipes have finite buffers. Conversely, calling `readAllBytes()` directly on the calling thread can block indefinitely if the child never closes its output streams. Practical solution: **start output readers concurrently, enforce a timeout on the process, terminate it on timeout, wait for termination to finish, and cap the bytes retained in RAM**.

## 1. When Do You Need Subprocess Management?

Java applications sometimes invoke external tools such as compilers, image processors, data converters, CLI test runners, or separate Java workers. The OS spawns an **independent process** with its own PID, memory, environment, working directory, and I/O streams. Java cannot control it like an ordinary method call.

Typical requirements go hand in hand:

1. **Launch exact binary and arguments:** never concatenate untrusted user input into a shell command string.
2. **Track completion:** know whether the process is still running or exited, and inspect its exit code afterward.
3. **Enforce deadlines:** prevent hung jobs; distinguish timeouts from non-zero exit codes.
4. **Capture stdout/stderr:** keep pipes drained without buffering unbounded output in RAM.
5. **Clean up resources:** close stdin, close streams, stop reader tasks, wait for forced termination, and account for child/descendant processes.
6. **Diagnostics:** retain output logs with sensible size limits and security hygiene.

**Critical boundary:** A timeout passed to `waitFor(timeout, unit)` does **not** automatically cap end-to-end time across startup, output collection, cleanup, and descendant processes. Applications with strict SLAs should track a single **overall deadline budget** across every phase.

## 2. Process Model and Three Standard Streams

From the Java parent's perspective:

```text
Java parent                    OS child process
    |                               |
    | ProcessBuilder.start()        |
    +------------------------------>|
    |                               |
    | process.getOutputStream() ----> stdin  (input INTO child)
    | process.getInputStream() <----- stdout (output FROM child)
    | process.getErrorStream() <----- stderr (diagnostics FROM child)
    |                               |
    | waitFor(timeout)              | runs, logs, may hang
    | onExit()                       |
    | destroy()/destroyForcibly() -->|
    |                               X
```

Accessor names can look backwards at first glance:

- `Process.getOutputStream()` **writes to the child's stdin**.
- `Process.getInputStream()` **reads the child's stdout**.
- `Process.getErrorStream()` **reads the child's stderr**.

By default, `ProcessBuilder` attaches all three streams via OS pipes. If the child reads no input, **close stdin** early via `process.getOutputStream().close()` so it receives EOF instead of waiting forever for input.

**Never assume streams have infinite capacity.** If the child writes significant output while the parent isn't reading, stdout or stderr can fill up. The child then blocks on `write`, never reaching `exit`, and the parent's `waitFor()` stalls too.

## 3. APIs Still Applicable in Modern Java

| API | Responsibility | Notes |
| --- | --- | --- |
| `new ProcessBuilder(program, arg1, ...)` | Configures executable and argument list | Pass each argument separately; avoid invoking a shell unnecessarily. |
| `ProcessBuilder.start()` | Starts the child and returns `Process` | Throws `IOException` if executable is missing or lacks permissions. |
| `ProcessBuilder.redirectErrorStream(true)` | **Merges stderr into stdout** | Only one pipe to drain; loses separate stdout vs. stderr distinction afterward. |
| `ProcessBuilder.redirectOutput(...)`, `redirectError(...)` | Redirects streams to files or inherits parent I/O | Can avoid manual reader threads; note interaction with merged error streams. |
| `Process.waitFor(long, TimeUnit)` | Waits for exit up to deadline | Returns `true` if exited, `false` on timeout; **does not kill** automatically. |
| `Process.exitValue()` | Reads exit code | Call only after termination; throws `IllegalThreadStateException` if still alive. |
| `Process.isAlive()` | Probes process state | Point-in-time check; races with process termination. |
| `Process.destroy()` | Requests termination | Graceful vs. forceful behavior varies by OS and implementation. |
| `Process.destroyForcibly()` | Requests forceful termination | Does not guarantee **instant** death; wait again afterward. |
| `Process.onExit()` | `CompletableFuture<Process>` completing on exit | Useful for async callbacks since Java 9; completion does not imply exit code 0. |
| `Process.pid()` / `toHandle()` | PID and `ProcessHandle` | OS may reuse PIDs after the process exits. |
| `ProcessHandle.Info` | Snapshot of process metadata | `command()`, `arguments()`, `startInstant()`, etc. may be absent. |
| `ProcessHandle.children()` / `descendants()` | Snapshot of child/descendant handles | Not atomic process-tree job control. |

`ProcessBuilder.startPipeline(...)` also arrived in Java 9 for chained process pipelines; in production you must monitor every `Process` and its stderr. This lesson focuses on a single child process to master timeouts and stream draining first.

## 4. Safe Execution Strategy

```text
[Prepare program + args]
           |
           v
[Start child] ---- error ----> [Record IOException]
           |
           v
[Close unused stdin; start stdout/stderr collectors immediately]
           |
           v
[waitFor(timeout)]
      |             |
   true           false
      |             |
      v             v
[Read exit code]  [Mark TIMEOUT]
      |             |
      |          destroy()
      |             |
      |          waitFor(grace)
      |             |
      |          if still alive: destroyForcibly() + waitFor(...)
      |             |
      +------+------+
             |
             v
[Await collectors with timeout; retain bounded output in RAM]
             |
             v
[Close resources, return result with explicit status]
```

Outcomes should distinguish **at least** three states:

- **SUCCESS:** finished before deadline **and** exit code is 0 **and** output matches expectations.
- **NON_ZERO_EXIT:** finished before deadline with non-zero exit code; this is not a timeout.
- **TIMEOUT:** deadline expired before termination; exit codes produced by killing the process are **OS-dependent** and must not be treated as business exit codes.

Additional states include **START_FAILED**, **OUTPUT_FAILED**, **INTERRUPTED**, or **CLEANUP_FAILED**. A subprocess can exit 0 while producing invalid output; production callers should validate output semantics too, not just exit code.

## 5. Standalone Lab: Java Parent Monitoring a Java Child

This example re-invokes `ProcessMonitorDemo` itself in child mode, eliminating OS-dependent commands like `sleep`, `ping`, `cmd.exe`, or `sh`. It verifies two cases:

- Normal child: prints to stdout and stderr, then exits within deadline.
- Slow child: prints initial output, then sleeps past the timeout; parent flags timeout, terminates it, and waits for shutdown.

Techniques demonstrated:

1. Resolve `java` from `java.home/bin` to avoid picking up an unintended JDK on `PATH`.
2. Pass an explicit **argument list** to `ProcessBuilder`.
3. Merge stdout and stderr so **one** reader drains everything.
4. Run the reader on an `ExecutorService`, **drain until EOF**, yet retain only **the first 4,096 bytes** to bound RAM regardless of output volume.
5. Call `waitFor(timeout)`, then `destroy`, and if still alive, `destroyForcibly` plus another wait.
6. Call `Future.get(timeout)` so collecting output never hangs forever.
7. Handle `InterruptedException` by killing the child, restoring the interrupt flag, and propagating the failure.

Create `ProcessMonitorDemo.java`:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ProcessMonitorDemo {
    record Result(boolean finished, int exitCode, String output) {}

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("--child")) {
            System.out.println("OUT: started");
            System.err.println("ERR: diagnostic");
            System.out.flush();
            System.err.flush();
            Thread.sleep(Long.parseLong(args[1]));
            System.out.println("OUT: finished");
            return;
        }

        Result normal = runChild(0, 5000);
        Result slow = runChild(5000, 300);

        System.out.println("normal: " +
                (normal.finished() && normal.exitCode() == 0 ? "EXIT_0" : "FAILED"));
        System.out.println("normal-output-ok: " +
                (normal.output().contains("OUT: started")
                        && normal.output().contains("ERR: diagnostic")
                        && normal.output().contains("OUT: finished")));
        System.out.println("slow: " + (!slow.finished() ? "TIMEOUT" : "UNEXPECTED_EXIT"));
        System.out.println("slow-output-ok: " +
                (slow.output().contains("OUT: started")
                        && slow.output().contains("ERR: diagnostic")));
    }

    static Result runChild(long childSleepMillis, long timeoutMillis) throws Exception {
        String java = Path.of(System.getProperty("java.home"), "bin",
                System.getProperty("os.name").startsWith("Windows")
                        ? "java.exe" : "java").toString();

        Process process = new ProcessBuilder(
                java, "-cp", System.getProperty("java.class.path"),
                ProcessMonitorDemo.class.getName(), "--child",
                Long.toString(childSleepMillis))
                .redirectErrorStream(true)
                .start();

        process.getOutputStream().close(); // Child does not read stdin.
        ExecutorService readers = Executors.newSingleThreadExecutor();
        Future<String> output = readers.submit(
                () -> readBounded(process.getInputStream(), 4096));

        try {
            boolean finished = process.waitFor(timeoutMillis, TimeUnit.MILLISECONDS);
            if (!finished) {
                process.destroy();
                if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
                    process.destroyForcibly();
                    if (!process.waitFor(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Child still alive");
                    }
                }
            }
            String text = output.get(2, TimeUnit.SECONDS);
            return new Result(finished, process.exitValue(), text);
        } catch (InterruptedException ex) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
            }
            readers.shutdownNow();
        }
    }

    static String readBounded(InputStream input, int limit) throws IOException {
        try (InputStream in = input) {
            ByteArrayOutputStream kept = new ByteArrayOutputStream();
            byte[] buffer = new byte[1024];
            int count;
            while ((count = in.read(buffer)) != -1) {
                int allowed = Math.min(count, limit - kept.size());
                if (allowed > 0) {
                    kept.write(buffer, 0, allowed);
                }
            }
            return kept.toString(StandardCharsets.UTF_8);
        }
    }
}
```

Compile and run from the directory containing `ProcessMonitorDemo.java`:

```bash
javac --release 17 ProcessMonitorDemo.java
java ProcessMonitorDemo
```

**Actual stdout verified on OpenJDK 24 (Windows):**

```text
normal: EXIT_0
normal-output-ok: true
slow: TIMEOUT
slow-output-ok: true
```

Under extreme CPU contention, starting a new JVM can take longer than 300 ms; if so, the slow child might time out **before printing its initial lines**, causing `slow-output-ok` to print `false`. That reflects **the timing budget**, not a syntax error. On slower CI machines, raise timeouts accordingly—for example 15 s for `normal`, 1 s timeout and 10 s child sleep for `slow`. In production systems, derive thresholds from realistic latency budgets and SLAs rather than lab defaults.

### Interpreting results and what the code guarantees

- `normal.finished() == true` means the child exited within `waitFor`'s window; `exitCode() == 0` marks success per this example's convention.
- `slow.finished() == false` means the initial deadline expired; **afterward**, the code must still terminate the child and wait for exit before reading `exitValue()`.
- `redirectErrorStream(true)` routes `"ERR: diagnostic"` into `getInputStream()`. No separate stderr stream remains to drain.
- `readBounded(...)` **keeps draining the pipe until EOF** even after `kept` reaches 4,096 bytes. Dropping extra bytes avoids OOM without letting the child stall on a full pipe.
- The collector uses `Future<String>`, which can throw `ExecutionException` or `TimeoutException`; to stay concise, the demo propagates exceptions out of `main`. Production code should capture `OUTPUT_FAILED` status and log the cause cleanly.
- This demo keeps **the first 4,096 bytes** without returning a `truncated` flag; real systems should track `bytesSeen`/`truncated` so operators know output was clipped. Slicing by raw **byte count** can split a multi-byte UTF-8 character; for Unicode logs, use streaming decoding or trim at code-point boundaries.
- `runChild` terminates only **the direct child process**. If the child spawns grandchildren, this demo makes **no** guarantee of killing the tree; see the process-tree discussion below.

**Additional exceptions to handle in production:** `IOException` on start/read; `InterruptedException` while waiting; `ExecutionException` or `TimeoutException` awaiting reader futures; a forcibly terminated child lingering briefly in the OS; or unclosed output pipes inherited by grandchild processes.

## 6. Why You Must Not Read Output Sequentially After `waitFor()`

Deadlock-prone pattern:

```java
// ANTI-EXAMPLE: illustrates a pattern that can deadlock.
Process p = new ProcessBuilder("some-tool").start();
int exit = p.waitFor();           // Can hang forever if stdout/stderr buffers fill.
byte[] out = p.getInputStream().readAllBytes();
```

If the parent waits for exit before draining output, the child blocks on `write`. And if the tool writes to both stdout and stderr, draining only **one** pipe can still deadlock on the other.

### Option A — merge stdout and stderr

```java
Process p = new ProcessBuilder("tool", "--option")
        .redirectErrorStream(true)
        .start();
```

Then continuously drain `p.getInputStream()` on a reader thread. Pros: simple, needs only one collector; cons: loses stdout vs. stderr separation, and interleaved lines may not match exact `print` order due to stream buffering.

**Note:** when `redirectErrorStream(true)` is set, `Process.getErrorStream()` becomes a **null input stream** per API contract (reads immediately return EOF), and any explicit `redirectError(...)` configuration is ignored at launch.

### Option B — two concurrent readers

When stdout and stderr must stay separate, keep default `redirectErrorStream(false)` and run **two** concurrent reader tasks:

```java
// Illustrative snippet inside a method where process has already started.
ExecutorService io = Executors.newFixedThreadPool(2);
Future<String> stdout = io.submit(
        () -> readBounded(process.getInputStream(), 4096));
Future<String> stderr = io.submit(
        () -> readBounded(process.getErrorStream(), 4096));
```

Here `readBounded` is the method defined in `ProcessMonitorDemo`. After monitoring/terminating the process, retrieve both futures **with a timeout**, handle exceptions, and shut down the pool. Both tasks must run concurrently; using a **single-threaded** executor that drains stdout completely before starting stderr can deadlock if stderr fills up.

### Option C — redirect to files

```java
// Illustrative snippet; validate file paths beforehand.
ProcessBuilder pb = new ProcessBuilder("tool", "--option");
pb.redirectOutput(ProcessBuilder.Redirect.to(
        java.nio.file.Path.of("child.stdout.log").toFile()));
pb.redirectError(ProcessBuilder.Redirect.to(
        java.nio.file.Path.of("child.stderr.log").toFile()));
Process p = pb.start();
```

Useful for large outputs you don't want buffered in RAM. `Redirect.to(file)` overwrites the file; `Redirect.appendTo(file)` appends. Watch write permissions, disk quotas, log rotation, untrusted paths, and cleanup of sensitive data. Once redirected away from pipes, `getInputStream()`/`getErrorStream()` no longer provide the output for reader threads.

**`inheritIO()`** is convenient for interactive CLIs: the child shares the parent's stdin/stdout/stderr directly. Simple, yet unsuitable when you need to capture or size-bound logs separately.

## 7. `ProcessHandle`: Non-Blocking Monitoring Since Java 9

`ProcessHandle` along with `Process.onExit()` / `ProcessHandle.onExit()` provides process metadata inspection and asynchronous exit notifications:

```java
// Illustrative snippet; process is a live java.lang.Process.
ProcessHandle handle = process.toHandle();
long pid = handle.pid();

handle.info().command().ifPresent(cmd ->
        System.out.println("Executable: " + cmd));

java.util.concurrent.CompletableFuture<Process> done = process.onExit();
done.thenAccept(ended ->
        System.out.println("Exit code: " + ended.exitValue()));
```

Explanation:

- `process.onExit()` returns a `CompletableFuture<Process>` that completes **when the process exits**, even if its **exit code is non-zero**. It does not complete exceptionally on non-zero exit codes; the application must inspect `exitValue()`.
- `handle.onExit()` returns `CompletableFuture<ProcessHandle>`; `ProcessHandle` itself does not expose exit codes. Whenever you **already hold the `Process`** from `ProcessBuilder.start()` and need the exit code, `Process.onExit()` is usually more convenient.
- `thenAccept` runs when the future completes; to run callbacks on a specific pool rather than the completion thread, use `thenAcceptAsync(..., executor)`.
- **Canceling the future does not kill the child:** `done.cancel(true)`, `future.orTimeout(...)`, or a `future.get(...)` timeout **never automatically calls `destroy()`** on the OS process. Timeout handlers must explicitly terminate the process.
- The future completes when **the process exits**, yet buffered bytes may still remain in stdout/stderr pipes to drain. **`onExit()` does not replace draining output**.
- `process.isAlive() == false` may become observable **before** `onExit` callbacks execute; never write logic assuming both happen at the exact same instant.

### Inspecting snapshot metadata

```java
// Illustrative snippet inside a method holding Process p.
ProcessHandle handle = p.toHandle();
ProcessHandle.Info info = handle.info();
info.command().ifPresent(System.out::println);
info.startInstant().ifPresent(System.out::println);
info.totalCpuDuration().ifPresent(System.out::println);
```

These attributes are **point-in-time snapshots** wrapped in `Optional` because OS restrictions or permissions may withhold them. Never treat command lines or arguments as security-authoritative, and sanitize logs because arguments may contain secrets.

### `children()` and `descendants()` are not complete job control

```java
// Illustrative snippet: snapshot descendants while parent is alive.
java.util.List<ProcessHandle> descendants;
try (java.util.stream.Stream<ProcessHandle> children =
        process.toHandle().descendants()) {
    descendants = children.toList();
}
```

`descendants()` is merely a **point-in-time snapshot**. A process may fork additional children or exit immediately afterward, and PIDs can be recycled. `process.destroyForcibly()` targets **that process**, without guaranteeing automatic termination of all descendants.

For tools that spawn sub-processes (build tools, shell scripts, browser drivers), true **job-level** timeout enforcement requires OS-level mechanisms such as process groups/sessions, Windows Job Objects, containers/cgroups, or a dedicated supervisor. Looping over a `descendants()` snapshot to kill processes does not substitute for atomic job control.

## 8. Treating Timeouts as an Overall Time Budget

`waitFor(5, TimeUnit.SECONDS)` bounds **only that single wait call**; process startup, draining output, shutting down readers, and forced termination can push total elapsed time higher.

For jobs with strict end-to-end deadlines, measure elapsed time using a **monotonic clock**:

```java
// Illustrative snippet at the start of the overall job.
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(10);

// Before each potentially blocking phase:
long elapsed = System.nanoTime() - startedAt;
long remaining = Math.max(0L, timeoutNanos - elapsed);
if (remaining == 0L) {
    // Budget exhausted: transition to termination and cleanup.
}
```

This is an illustrative snippet, **not a complete scheduler**: decide explicitly whether cleanup reserves its own grace budget or counts inside the SLA. `System.nanoTime()` measures **elapsed durations** accurately; never use `System.currentTimeMillis()` for relative deadlines because wall-clock time can jump.

A complete timeout policy covers at least:

- Execution time limit (clearly stating whether measurement starts before or after `start()`).
- **Graceful termination** wait limit after timeout.
- **Forced termination/reaping** wait limit and handling if the process remains alive.
- **Output collector** wait limit and handling if readers stall or truncate.
- If the child can fork, **process-group** lifetime controls at the OS layer.

**Never call an unbounded `onExit().get()` assuming `cancel(true)` cleans everything up.** The future and the OS process are separate resources.

## 9. Errors, Interruption, and Cleanup

### Distinguishing failure modes

| Scenario | Signal | Handling |
| --- | --- | --- |
| Executable missing or lacks execute permission | `ProcessBuilder.start()` throws `IOException` | Check path, permissions, working dir; do not blindly retry. |
| Child exits with non-zero code | `waitFor(...) == true`, `exitValue() != 0` | Report `NON_ZERO_EXIT`; preserve relevant stderr. |
| Child runs past deadline | `waitFor(...) == false` | Mark `TIMEOUT`, `destroy`, grace wait, `destroyForcibly`, wait again. |
| Waiting thread is canceled/interrupted | `InterruptedException` | Terminate child, restore interrupt status, clean up cleanly. |
| Output reader fails | `Future.get()` throws `ExecutionException` | Inspect underlying `IOException`/charset/permission cause; do not report success. |
| Output collection times out | `TimeoutException` from `Future.get(timeout, unit)` | Mark `OUTPUT_FAILED`, close/stop readers, and check for grandchild processes holding pipes open. |
| Output buffer fills up | Child blocks on write | Start collectors immediately; keep draining past capture byte limit. |
| Child lingers briefly after `destroyForcibly()` | `isAlive()` may stay `true` momentarily | Wait again and report an error if termination still fails. |

Production details to get right:

- **Never swallow `InterruptedException`** and treat the job as successful. Clean up the child and typically restore the interrupt flag with `Thread.currentThread().interrupt()` before propagating or exiting.
- `destroy()` semantics differ between Windows and Unix. You can inspect `supportsNormalTermination()` if needed, yet still implement both timeout and forced-kill paths.
- Call `exitValue()` only after confirming the process terminated; never read it immediately after a timeout before killing and reaping.
- `readBounded` limits **retained memory**, not how much output the child generates (which still consumes CPU/I/O). Enforce output quotas, throttling, or early termination if excessive output is an issue.
- If a child exits yet readers never see EOF, a grandchild process likely inherited the stdout/stderr file descriptors/handles. Killing only the direct child is insufficient in that case.
- `shutdownNow()` **requests** thread interruption; blocking native I/O does not always unblock immediately on interrupt. Proper stream closing and process-group termination are needed for deterministic cleanup.
- Never close stdout/stderr from another thread while a reader is actively reading unless executing a carefully coordinated teardown sequence.

## 10. Security When Invoking External Commands

`ProcessBuilder` passes executables and arguments structurally, yet **does not automatically solve all command security risks**.

### Never turn untrusted input into a shell command string

```java
// STRUCTURALLY SAFE ARGUMENT PASSING: fileName is a single argument.
new ProcessBuilder("tool", "--input", fileName).start();
```

Even with discrete arguments, **validate argument values semantically**: check whether the path is authorized, guard against values starting with `-` being parsed as tool flags (pass `--` end-of-options markers where supported), and restrict host/file targets.

```java
// RISKY: if userInput participates in constructing a shell string.
new ProcessBuilder("sh", "-c", "tool --input " + userInput).start();
```

In the second snippet, the shell re-parses the entire string, enabling command injection. `ProcessBuilder` does not escape strings passed to `sh -c` or `cmd /c`. Unless shell features are strictly required (with platform-specific escaping and strict validation), invoke the target executable directly.

### Additional controls

- **Executable path:** use trusted absolute or configured paths to avoid hijacked binaries in `PATH`.
- **Working directory:** set `ProcessBuilder.directory(...)` explicitly and validate paths stay within allowed directories.
- **Environment:** `pb.environment()` copies the parent's environment by default. Strip unnecessary or sensitive variables; secrets passed via environment variables can leak to child processes or logs.
- **Stdin/stdout/stderr:** never log tokens, passwords, certificates, private keys, PII, or unbounded raw output.
- **Resource quotas:** enforce CPU, memory, file-descriptor, and process-count limits at the OS/container layer for untrusted tools; Java timeouts cover only part of the risk.
- **Concurrency:** cap concurrent subprocesses with a semaphore, queue, or bounded executor; too many processes and reader threads can exhaust system resources.

## 11. Testing and Observability in Real Applications

Write independent automated tests covering:

1. **Success:** child exits `0`; stdout and stderr captured accurately within log limits.
2. **Non-zero exit:** child exits non-zero; never misclassified as timeout.
3. **Timeout:** child outlives deadline; marked `TIMEOUT`, and child is verified dead after teardown.
4. **Heavy output:** child writes more than both OS pipe capacity **and** capture limit; no deadlock, bounded memory, `truncated` flag set.
5. **Two separate streams:** child floods **both stdout and stderr**; both collectors drain concurrently without stalling.
6. **Interruption:** waiting thread interrupted; child cleaned up and interrupt status handled per design.
7. **Grandchild spawning:** job-level timeout leaves no orphaned grandchild processes.
8. **Startup failure:** missing binary or denied permission; collectors are not leaked when `start()` fails.
9. **Unicode logs:** multi-byte UTF-8 output spanning buffer boundaries does not corrupt decoding.
10. **Resource leaks:** run many jobs sequentially and confirm thread counts, file handles, and process counts remain steady.

### Operational metadata to collect

Useful fields: internal job ID, sanitized executable name, PID, start/end timestamps, duration, exit code (if terminated), `timedOut`, stdout/stderr byte counts, `truncated`, cleanup reason, and log location. `ProcessHandle.Info` fields may be empty depending on OS permissions; never treat missing optional metadata as a security error or abnormal process state.

**Never log raw full command lines indiscriminately**: arguments can hold access tokens or passwords. Maintain a logging allowlist and redact secrets per policy.

### Exercises

1. Modify the child in the lab to call `System.exit(7)`. What distinguishes `NON_ZERO_EXIT` from `TIMEOUT`?
2. Have the child write 1 MB to stdout. Why does `readBounded(..., 4096)` still prevent deadlock, and how would you add a `truncated` flag?
3. Remove `redirectErrorStream(true)` and have the child write heavily to both stdout and stderr. How do you wire two independent reader threads safely?
4. Replace `waitFor(300, MILLISECONDS)` with `process.onExit().get(300, MILLISECONDS)`. When `get` throws `TimeoutException`, what must you do **in addition to** handling the future?
5. A child spawns a grandchild and exits immediately. Why does `ProcessHandle.descendants()` not guarantee you control the entire job?
6. Why can reading `exitValue()` right after `destroyForcibly()` fail? What condition must you wait for first?
7. If an API request has a 2-second deadline, does `waitFor(2s)` plus a 500 ms graceful cleanup stay within that end-to-end deadline?

**Guidance:** A non-zero exit code simply means the child terminated with a failure code; timeout means exceeding the time budget. `readBounded` **keeps draining** after the capture buffer fills. `CompletableFuture` timeouts do not terminate OS processes. Managing process trees requires OS job-control primitives, and every phase must fit inside the overall time budget.

## 12. Current Authoritative References

- [Oracle Java SE 26 — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): configuring executables/args, stdin/stdout/stderr, redirection, and pipelines.
- [Oracle Java SE 26 — `Process`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): `waitFor`, `onExit`, `destroy`, `destroyForcibly`, exit codes, and stream handling.
- [Oracle Java SE 26 — `ProcessHandle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html): PIDs, liveness, `Info`, `onExit`, children/descendants.
- [Oracle Java SE 17 — `Process`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Process.html): compatibility baseline for the practice example.
- [Oracle Java SE 17 — `ProcessBuilder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ProcessBuilder.html): launching children and handling output with stable APIs.
- [Oracle Java SE 26 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): asynchronous composition; future timeouts/cancellations are independent of OS process lifecycles.

**Key takeaway:** When invoking subprocesses, control **both the process and its pipes**. Start draining output before waiting, separate exit codes from timeouts, bound retained log bytes in memory, and treat `onExit` as an exit notification—not an auto-kill timer. For tools spawning process trees, add OS-level job management.
