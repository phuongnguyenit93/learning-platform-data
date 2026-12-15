# Avoiding stdout and stderr Buffer Exhaustion Causing Mutual Blocking

When Java launches a child process with `ProcessBuilder`, the JVM typically connects the child process's three standard channels to three streams in `Process`: stdin, stdout, and stderr. If the child program writes more data than the operating system pipe's capacity, the write operation can block until the parent process reads some data. If the parent process is meanwhile waiting for the child process to terminate or reading the other stream, both can wait on each other indefinitely.

This is a common deadlock bug when invoking compilers, command-line tools, scripts, data-processing programs, or child processes that emit heavy logs. The solution is to **consume stdout and stderr concurrently for the entire time the process runs**, or configure redirection so no pipes are created that the parent must read manually. Do not wait on `waitFor()` before handling output.

## 1. The Three Process Streams Seen from Java's Perspective

The method names can be confusing because they are named from the perspective of the Java process managing `Process`:

| Method | Actual data | Data direction |
|---|---|---|
| `process.getOutputStream()` | Child process's stdin | Parent Java writes → child process reads |
| `process.getInputStream()` | Child process's stdout | Child process writes → parent Java reads |
| `process.getErrorStream()` | Child process's stderr | Child process writes → parent Java reads |

With the default `ProcessBuilder` configuration, stdout and stderr are connected to two separate pipes. Pipes have a finite capacity managed by the operating system; the exact capacity depends on the platform and configuration, so never assume a fixed number.

```mermaid
flowchart LR
    subgraph Parent[Parent Java process]
      IN[process.getOutputStream]
      OUT[process.getInputStream]
      ERR[process.getErrorStream]
    end
    subgraph Child[Child Process]
      CIN[stdin]
      COUT[stdout]
      CERR[stderr]
    end
    IN -->|parent writes pipe| CIN
    COUT -->|parent must read pipe| OUT
    CERR -->|parent must read pipe| ERR
```

When a pipe is full, the process writing to the pipe blocks until a reader frees up space. Java does not automatically read stdout or stderr on behalf of the application when the streams are connected to pipes.

## 2. Why Can waitFor() Cause a Deadlock?

### 2.1. Waiting for the Process Before Reading Output

The following snippet looks reasonable but is unsafe:

```java
Process process = new ProcessBuilder("some-command", "--verbose").start();

int exitCode = process.waitFor();
String output = new String(
        process.getInputStream().readAllBytes(),
        StandardCharsets.UTF_8);
```

If the child program writes enough stdout, the stdout pipe fills up. The child program blocks in its write operation and cannot terminate. The parent Java thread is inside `waitFor()` so it is not reading the pipe; it keeps waiting for the child process to terminate. Both sides wait on each other and neither makes progress.

### 2.2. Reading All of stdout Before Reading stderr

Reading only one stream first is also insufficient:

```java
String stdout = new String(
        process.getInputStream().readAllBytes(),
        StandardCharsets.UTF_8);

String stderr = new String(
        process.getErrorStream().readAllBytes(),
        StandardCharsets.UTF_8);

int exitCode = process.waitFor();
```

Suppose the child process writes a lot of stderr before closing stdout. The stderr pipe fills up, causing the child process to stop writing. The parent thread is waiting for stdout EOF and has not read stderr yet. The child process cannot proceed to close stdout; the parent thread cannot observe stdout EOF; deadlock occurs again.

### 2.3. Mutual Waiting Cycle

```mermaid
flowchart TD
    P[Parent Java reads stdout or calls waitFor] -->|stderr not read yet| E[stderr pipe fills up]
    E -->|write blocked| C[Child process cannot terminate]
    C -->|parent keeps waiting| P
```

The problem is not `waitFor()` itself. The problem is that the parent is not consuming the pipes while the child can still write to them. `waitFor()` is only safe when output is being drained concurrently or has been redirected away from pipes managed by the parent.

## 3. Basic Approach: Reading stdout and stderr Concurrently

Create two separate read tasks, one for each stream. Then the parent thread waits for the process to terminate and collects results from both read tasks.

On JDK 21 and later, you can use a virtual thread executor. Virtual threads have been an official API since JDK 21 and do not require preview on JDK 26:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

Process process = new ProcessBuilder("some-command", "--verbose").start();

try (var readers = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<byte[]> stdoutFuture = readers.submit(
            () -> process.getInputStream().readAllBytes());
    Future<byte[]> stderrFuture = readers.submit(
            () -> process.getErrorStream().readAllBytes());

    int exitCode = process.waitFor();
    byte[] stdoutBytes = stdoutFuture.get();
    byte[] stderrBytes = stderrFuture.get();

    String stdout = new String(stdoutBytes, StandardCharsets.UTF_8);
    String stderr = new String(stderrBytes, StandardCharsets.UTF_8);

    System.out.println("exit=" + exitCode);
    System.out.println("stdout=" + stdout);
    System.err.println("stderr=" + stderr);
}
```

Both readers start running right after `start()`, so both pipes are consumed concurrently while the child process is active. When the child process terminates, both readers read to EOF and `Future.get()` returns the results.

`Executors.newVirtualThreadPerTaskExecutor()` is well suited for two small blocking I/O tasks. If the application must support JDK versions older than JDK 21, you can use `Executors.newFixedThreadPool(2)` with two reader threads; the key principle is having at least one independent reader for every pipe the child process can write to concurrently.

## 4. Example with Timeout and Exit Code Checking

In real applications, you should not wait indefinitely on a child process. The following example reads both streams in parallel, sets a timeout on the process, and retrieves results only after the readers have received EOF:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

record ProcessResult(int exitCode, byte[] stdout, byte[] stderr, boolean timedOut) {}

static ProcessResult runCommand(List<String> command, Duration timeout)
        throws IOException, InterruptedException, ExecutionException {

    Process process = new ProcessBuilder(command).start();

    try (var readers = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<byte[]> stdoutFuture = readers.submit(
                () -> process.getInputStream().readAllBytes());
        Future<byte[]> stderrFuture = readers.submit(
                () -> process.getErrorStream().readAllBytes());

        try {
            boolean finished = process.waitFor(
                    timeout.toMillis(), TimeUnit.MILLISECONDS);

            if (!finished) {
                process.destroy();
                if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
                    process.destroyForcibly();
                    process.waitFor();
                }
            }

            byte[] stdout = stdoutFuture.get();
            byte[] stderr = stderrFuture.get();

            return new ProcessResult(
                    process.exitValue(), stdout, stderr, !finished);
        } catch (InterruptedException ex) {
            process.destroyForcibly();
            throw ex;
        } catch (ExecutionException ex) {
            process.destroyForcibly();
            throw ex;
        }
    }
}
```

The example assumes the command runs a single process without leaving grandchild processes holding stdout/stderr open. If the command spawns process descendants, you must manage the entire process tree; `Process.destroyForcibly()` only targets the process represented by `Process` and does not guarantee terminating all child/grandchild processes automatically. A descendant still holding the write end of a pipe can prevent the reader from receiving EOF even after the parent process has exited.

`waitFor(timeout, unit)` returns `false` when time runs out and the process has not terminated. The pattern above requests stopping the process, waits briefly, and then uses `destroyForcibly()` if needed. When the managing thread is interrupted, it requests stopping the process and propagates `InterruptedException` so the caller can decide the cancellation policy.

If you need to ensure the entire process tree stops, you can take a snapshot from `process.descendants()` and request stopping those `ProcessHandle` instances before terminating the root process. On Linux/macOS, complex commands may require managing process groups; on Windows, Job Objects or the deployment environment's process-tree management may be required. Do not assume `destroyForcibly()` on the root process automatically cleans up every descendant.

## 5. Do Not Hold All Output on the Heap

`readAllBytes()` solves deadlocks from full pipes, but stores all data in a single `byte[]`. If a command generates unbounded logs or outputs large files, this approach can spike heap usage or cause `OutOfMemoryError`.

For large output, drain directly to files using two concurrent tasks:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

Process process = new ProcessBuilder("data-export", "--all").start();
Path stdoutFile = Path.of("logs", "export.stdout.log");
Path stderrFile = Path.of("logs", "export.stderr.log");
Files.createDirectories(stdoutFile.getParent());

try (var readers = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<?> stdoutCopy = readers.submit(() -> {
        try (InputStream in = process.getInputStream();
             OutputStream out = Files.newOutputStream(stdoutFile)) {
            in.transferTo(out);
        }
        return null;
    });

    Future<?> stderrCopy = readers.submit(() -> {
        try (InputStream in = process.getErrorStream();
             OutputStream out = Files.newOutputStream(stderrFile)) {
            in.transferTo(out);
        }
        return null;
    });

    int exitCode = process.waitFor();
    stdoutCopy.get();
    stderrCopy.get();
    System.out.println("exit=" + exitCode);
}
```

The readers still consume the pipes continuously, but data is written to disk instead of held on the heap. You must control disk usage, write permissions, and log rotation/deletion policies. If an output file can grow without bound, redirecting to a file does not solve storage capacity; quotas, child-side output limits, or bounded storage mechanisms are required.

If you only need to keep an initial portion of output to display errors, you can store up to the first N bytes, **but you must still continue reading and discarding the remainder up to EOF**. Stopping reading as soon as the buffer hits its limit will cause the pipe to fill up again and reintroduce the deadlock.

## 6. When You Do Not Need to Separate stdout and stderr

If the application only needs a single combined log stream, enable `redirectErrorStream(true)`:

```java
ProcessBuilder builder = new ProcessBuilder("some-command", "--verbose");
builder.redirectErrorStream(true);

Process process = builder.start();
try (var readers = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<byte[]> outputFuture = readers.submit(
            () -> process.getInputStream().readAllBytes());

    int exitCode = process.waitFor();
    byte[] output = outputFuture.get();
}
```

The child process's stderr is merged into stdout before being sent to Java. Only one pipe then needs to be drained; `getErrorStream()` returns an empty stream because stderr has been merged. This reduces the number of readers and keeps error lines alongside output, though stdout and stderr data can no longer be distinguished after merging.

Do not merge if the application needs to classify output to parse data and log errors separately, or needs to process stdout as a machine-readable protocol while reserving stderr for diagnostic messages.

## 7. Redirecting Output to Avoid Creating Pipes in Parent Java

If you do not need to read output directly in the program, you can delegate redirection to `ProcessBuilder`:

```java
Process process = new ProcessBuilder("some-command", "--verbose")
        .redirectOutput(ProcessBuilder.Redirect.to(Path.of("stdout.log").toFile()))
        .redirectError(ProcessBuilder.Redirect.to(Path.of("stderr.log").toFile()))
        .start();

int exitCode = process.waitFor();
```

Or let the child process directly use the stdin/stdout/stderr of the parent Java process:

```java
Process process = new ProcessBuilder("some-command", "--verbose")
        .inheritIO()
        .start();

int exitCode = process.waitFor();
```

If output does not need to be retained, you can use `ProcessBuilder.Redirect.DISCARD` for stdout and stderr on modern JDKs. When output is redirected to file, inherited, or discarded, parent Java no longer has to drain the corresponding pipes; `waitFor()` will not deadlock from full stdout/stderr pipes on `Process`.

Note: redirecting to a file can overwrite an existing file when using `Redirect.to()`. Use `Redirect.appendTo()` when appending logs. `inheritIO()` directs output to the parent process's console/log; external monitoring systems must still be capable of consuming that output.

## 8. Do Not Forget the Child Process's stdin

Deadlocks or indefinite waiting can also occur on the input side. If the child process reads stdin until EOF but parent Java does not close `process.getOutputStream()`, the child may wait forever even after the parent has finished writing data.

```java
Process process = new ProcessBuilder("some-command", "--read-stdin").start();

try (var childStdin = process.getOutputStream()) {
    childStdin.write("input data\n".getBytes(StandardCharsets.UTF_8));
    // Closing the stream sends EOF so the child knows input is finished.
}

// If the child can write output, stdout and stderr must still be drained concurrently.
```

Closing stdin only sends EOF to the child; it does not handle stdout/stderr. If the child both reads stdin and writes large output, the application still needs to arrange the writer and two readers concurrently to avoid creating another wait cycle.

## 9. Choosing a Strategy Based on Requirements

| Requirement | Recommended approach | Trade-off |
|---|---|---|
| Need to parse stdout and keep stderr separate | Two readers running concurrently | Costs two read tasks, requires lifecycle coordination |
| Need to store large output | Two readers streaming to two files | Must manage disk capacity and file permissions |
| Only need a combined log | `redirectErrorStream(true)` and drain one stream | Loses distinction between stdout and stderr |
| Do not need to read output in Java | `redirectOutput`, `redirectError`, `inheritIO`, or `DISCARD` | No direct data in `Process` to parse |
| Command has uncertain runtime | `waitFor(timeout, unit)` and process stop policy | Must handle timeouts and descendants |
| Child reads input until EOF | Close `process.getOutputStream()` after finishing writing | Does not replace draining output |

## 10. Checklist When Invoking External Processes

- [ ] Determine whether stdout/stderr are pipes, files, inherited, or discarded.
- [ ] If stdout and stderr are pipes, start readers for both immediately after `start()`.
- [ ] Do not call `waitFor()` before readers start consuming data.
- [ ] Do not sequentially read stdout then stderr if the child can write to both streams.
- [ ] For large output, stream to files or a bounded buffer; if discarding the excess, still read until EOF.
- [ ] Set a timeout for processes that might hang; stop the process and check state after timeout.
- [ ] If the command spawns process descendants, manage the entire process tree because descendants can keep pipes open.
- [ ] Close the child's stdin after finishing sending data to transmit EOF if required by the protocol.
- [ ] Check the exit code and handle stream reading errors via `Future.get()`.
- [ ] When merging stderr into stdout, ensure the application does not need to distinguish the two types of data.

Virtual threads from JDK 21 make creating readers for stdout and stderr low-cost, but do not automatically solve pipe deadlocks. What remains decisive is consuming every pipe the child process can write to throughout the time the process runs, and properly managing the lifecycle of both the process and its readers.

## References

- [Java SE 26 API: Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html)
- [Java SE 26 API: ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE 26 API: ProcessHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessHandle.html)
- [Java SE 26 API: ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
