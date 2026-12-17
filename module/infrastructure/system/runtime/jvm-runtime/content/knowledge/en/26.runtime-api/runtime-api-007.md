# ProcessBuilder and Managing I/O Streams When Running External Programs

## Lesson Objectives

Java applications sometimes need to invoke external programs to convert files, compress data, run system tools, execute controlled scripts, or integrate a native utility. Java provides `ProcessBuilder` to configure and launch processes, while `Process` represents the child process and its three standard streams: stdin, stdout, and stderr.

Launching the program is only the first step. The parent process and child process communicate through finite-capacity pipes. If the parent waits for the child to finish without reading output, the child may block when the pipe fills up. If the parent reads stdout until EOF before reading stderr, the child may block on stderr and never close stdout. If the parent writes large amounts of stdin without draining output, both sides may wait on each other. These are common deadlock bugs when using `ProcessBuilder`.

This lesson covers process lifecycle, mapping of the three standard streams, concurrent stdout/stderr draining, sending stdin and EOF, output redirection, capture size limits, timeouts, interruption handling, exit codes, and child process cleanup. It also addresses charsets, security when constructing commands, working directories, environments, and observing failures in production.

After this lesson, you will be able to:

- Spawn processes using `ProcessBuilder` with separate executable and arguments.
- Configure working directory, environment, and redirection.
- Understand the mapping of stdin, stdout, and stderr via the `Process` API.
- Explain pipe backpressure and deadlock patterns caused by sequential reads/writes.
- Drain stdout and stderr concurrently without unbounded heap growth.
- Send input to a child process and close stdin to signal EOF.
- Wait for processes with timeouts, read exit codes, and handle interruption.
- Terminate a process along with its descendants according to policy.
- Choose between in-memory capture, file output, `inheritIO`, and redirection.
- Handle charsets, binary output, launch failures, and sensitive data.
- Design a resource-bounded, observable wrapper for running external programs.

## 1. ProcessBuilder and Process

### 1.1. Role of ProcessBuilder

`ProcessBuilder` describes how to launch a new process. It holds:

- Command: executable and argument list.
- Working directory.
- Environment variables.
- How stdin, stdout, and stderr are connected.
- Configuration for merging stderr into stdout.

Calling `start()` asks the operating system to create a process and returns a `Process` object. Each `start()` spawns a new process; modifying the builder afterward does not alter an already running process.

Create a separate `ProcessBuilder` per invocation if calls differ in command, environment, or redirection. `ProcessBuilder` holds mutable state; do not share one builder and mutate it concurrently across threads.

### 1.2. Passing commands as an argument list

Standard approach:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/grep",
    "-n",
    "ERROR",
    "/var/log/app.log"
);

Process process = builder.start();
~~~

Each element in the list is a distinct argument. Spaces inside an argument are preserved without manually adding shell-style quotes.

`ProcessBuilder` does not run commands through a shell automatically. For example, it does not expand wildcards, pipes, redirects, or environment variables using shell syntax. If pipelines or shell expressions are needed, invoke the shell explicitly and handle OS-specific quoting carefully.

Avoid concatenating untrusted input into a command string passed to a shell. Use an executable allowlist and pass separate arguments to reduce command injection risks.

### 1.3. Differences from Runtime.exec

`Runtime.exec` provides overloads accepting a `String` or `String[]` and also spawns a process. `ProcessBuilder` is usually more suitable when explicit configuration is needed:

- Working directory.
- Environment.
- Redirection.
- Merging stderr/stdout.
- Controlled reuse of builder configuration.

Do not rely on splitting a command string on whitespace to build arguments. Paths or parameters can contain spaces, quotes, and special characters.

### 1.4. Launch can fail

`start()` can throw `IOException` if:

- The executable does not exist.
- The file lacks execute permissions.
- The working directory is invalid.
- The OS refuses process creation due to resource limits.
- The executable is not found on `PATH`.
- Redirect configuration or target files are invalid.

`SecurityException` can also occur in restricted security environments. Handle launch errors separately from process exit codes: if `start` fails, there is no child process to wait on for an exit code.

## 2. Configuring Working Directory and Environment

### 2.1. Working directory

By default, a child usually inherits the parent process's current working directory. It can be set explicitly:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/opt/tools/converter",
    "--input",
    "input.dat"
);

builder.directory(new File("/srv/app/jobs/job-42"));
Process process = builder.start();
~~~

The working directory affects:

- Relative paths.
- Configuration files searched by the external program.
- Log and output files.
- Scripts referencing other files.
- Program behavior dependent on current directory.

In services, do not rely on an accidental launcher working directory. Set `directory` explicitly and verify permissions.

### 2.2. Environment variables

A builder inherits the parent process's environment by default. It can be read and modified:

~~~java
Map<String, String> env = builder.environment();
env.put("LANG", "C.UTF-8");
env.put("APP_MODE", "batch");
~~~

Use `env.clear()` only when intentionally constructing a minimal environment. Clearing the entire environment can remove `PATH`, `HOME`, system root, locale, or variables required by the executable.

Avoid placing secrets on the command line when safer alternatives exist. Command lines can appear in process listings, diagnostic reports, or audit logs. Environments can also be exposed via admin tools; apply appropriate permissions and policies.

### 2.3. Environment is not a sandbox

Restricting the environment does not isolate a process. A child typically runs under the parent's OS privileges and can read/write resources permitted to that user.

If running untrusted tools, use a sandbox or container, a dedicated user, filesystem/network policies, and OS-level resource limits. `ProcessBuilder` configures launch mechanics, not comprehensive security isolation.

## 3. The Three Standard Streams of Process

### 3.1. API mapping

A `Process` object provides three streams whose names are easy to confuse:

| API | Data Direction from Java Parent's View | Meaning |
|---|---|---|
| `process.getOutputStream()` | Parent writes to | Child's stdin |
| `process.getInputStream()` | Parent reads from | Child's stdout |
| `process.getErrorStream()` | Parent reads from | Child's stderr |

Names are from the Java process's perspective:

- `Process`'s `OutputStream` is where the parent sends data out.
- `Process`'s `InputStream` is where the parent receives data from the child.

Verify this mapping before writing code. Reading the wrong stream can cause hangs or missed errors.

### 3.2. stdin

`getOutputStream()` connects to the child's standard input when stdin is configured as `PIPE`.

The parent can send bytes:

~~~java
try (OutputStream childInput = process.getOutputStream()) {
    childInput.write("hello\n".getBytes(StandardCharsets.UTF_8));
    childInput.flush();
}
~~~

Closing the stream signals to the child that the parent has finished sending input, delivering EOF on subsequent reads. Many commands only finish processing after seeing EOF.

If stdin is not closed, the child may wait indefinitely for more data and never exit even after the parent finishes writing.

### 3.3. stdout

`getInputStream()` reads the child's standard output. Data may be:

- Text.
- JSON/XML.
- Binary data.
- Progress output.
- Streaming data.

Do not assume stdout is always UTF-8 or always text. If output is binary, handle it as raw bytes. If text, know the child program's charset.

### 3.4. stderr

`getErrorStream()` reads the child's standard error. Many programs write warnings, diagnostics, and error messages to stderr; some also write progress or status updates there.

Exit code and stderr are distinct signals. A process may return exit code 0 while still writing warnings to stderr, or return a non-zero exit code with an empty stderr.

### 3.5. Closing streams

Once communication is no longer needed:

- Close stdin to deliver EOF.
- Drain stdout/stderr to EOF or close once the process has exited and output is no longer needed.
- Close streams in `finally`/try-with-resources.
- Do not leave reader tasks alive forever after the process has been terminated.

If stdout/stderr are redirected to files or `inheritIO`, the corresponding streams from `Process` may contain no readable data. Check redirect configuration before calling stream APIs.

## 4. Finite Pipe Capacity and Backpressure

### 4.1. Pipes are not infinite buffers

When stdout/stderr are connected via `PIPE`, the OS provides a finite buffer. If the child writes faster than the parent reads, the buffer fills up. The child's write call then blocks until the parent reads some data.

This is normal pipe backpressure. Problems arise when the parent stops reading because it is waiting for another action from the child.

### 4.2. Deadlock: waiting for process before reading output

Broken pattern:

~~~java
Process process = new ProcessBuilder("verbose-tool").start();

int exitCode = process.waitFor(); // Can deadlock
String output = new String(
    process.getInputStream().readAllBytes(),
    StandardCharsets.UTF_8
);
~~~

If the child writes heavily to stdout or stderr, the pipe can fill. The child blocks on write and cannot exit. Meanwhile, the parent waits for the child to exit and never reads the pipe. Both wait on each other.

The fix is to start draining output immediately after starting the process, before `waitFor`.

### 4.3. Deadlock: reading stdout then stderr sequentially

Broken pattern:

~~~java
String stdout = readAll(process.getInputStream());
String stderr = readAll(process.getErrorStream());
int exitCode = process.waitFor();
~~~

Suppose the child writes heavily to stderr while the parent waits for stdout to reach EOF. If the stderr pipe fills, the child blocks and cannot close stdout. The parent keeps waiting for EOF on stdout. Deadlock occurs.

Read both streams concurrently, or merge stderr into stdout if separating sources is unnecessary.

### 4.4. Deadlock when parent writes stdin

The parent may write a large input payload while the child simultaneously writes to stdout/stderr. If the parent focuses solely on writing with no readers running, output pipes can fill. The child blocks writing and stops reading stdin; the parent blocks writing stdin.

Therefore, if bidirectional traffic can be large, start readers for stdout and stderr before writing input.

### 4.5. Three solutions

1. **Concurrent draining:** use two reader tasks to read stdout and stderr in parallel.
2. **Redirection:** write output to files or use `inheritIO` so the parent does not need to drain pipes.
3. **Merge stderr:** use `redirectErrorStream(true)` if losing the stdout/stderr distinction is acceptable.

Do not pick a shortcut relying solely on short output if the external program can change behavior based on input or version.

## 5. Reading stdout and stderr Concurrently

### 5.1. Using ExecutorService

Two independent tasks can be used:

~~~java
ExecutorService readers = Executors.newFixedThreadPool(2);

CompletableFuture<Captured> stdoutFuture =
    CompletableFuture.supplyAsync(
        () -> drain(process.getInputStream(), MAX_CAPTURE_BYTES),
        readers
    );

CompletableFuture<Captured> stderrFuture =
    CompletableFuture.supplyAsync(
        () -> drain(process.getErrorStream(), MAX_CAPTURE_BYTES),
        readers
    );
~~~

Both readers start almost immediately after process creation. The parent can send stdin and wait for the process while output continues draining.

Ensure the pool has enough workers for every pipe being read. When running many processes concurrently, do not spawn unbounded two-thread pools per process; use a bounded executor with capacity planning.

### 5.2. Do not buffer unbounded output on the heap

`readAllBytes()` is convenient but loads all output into a single byte array. If the child can emit gigabytes or unbounded output, this can spike heap usage or trigger `OutOfMemoryError`.

Options:

- Cap the number of bytes retained in memory.
- Stream output to a file.
- Feed data through a streaming parser.
- Keep a prefix/tail summary alongside total bytes read.
- Apply quotas and retention policies to output files.

When capping capture, keep reading and discarding bytes past the limit. Stopping reads immediately at the cap fills the pipe and can block the child.

### 5.3. Example bounded drain

~~~java
static final class Captured {
    final byte[] prefix;
    final long totalBytes;

    Captured(byte[] prefix, long totalBytes) {
        this.prefix = prefix;
        this.totalBytes = totalBytes;
    }

    boolean truncated() {
        return totalBytes > prefix.length;
    }
}

static Captured drain(InputStream input, int maxBytes)
        throws IOException {
    ByteArrayOutputStream kept =
        new ByteArrayOutputStream(Math.min(maxBytes, 8192));
    byte[] buffer = new byte[8192];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        total += count;

        int remaining = maxBytes - kept.size();
        if (remaining > 0) {
            kept.write(buffer, 0, Math.min(count, remaining));
        }
        // Bytes beyond the cap are still read and discarded so the pipe does not fill.
    }

    return new Captured(kept.toByteArray(), total);
}
~~~

This class retains up to the first `maxBytes` while still draining until EOF. The `totalBytes` metadata shows whether output was truncated.

In production, set separate caps for stdout and stderr, record truncation, and avoid dumping sensitive content into shared logs.

### 5.4. Redirecting directly to files

When output is large or must be preserved intact:

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/tool",
    "--export"
);

builder.redirectOutput(new File("/secure/jobs/output.bin"));
builder.redirectError(new File("/secure/jobs/tool.err"));

Process process = builder.start();
~~~

The OS/JVM directs output to files per the redirect. The parent does not need to drain those pipes. Check disk space, permissions, file rotation/retention, and disk-full behavior.

### 5.5. Merging stderr into stdout

~~~java
ProcessBuilder builder = new ProcessBuilder("tool", "--run");
builder.redirectErrorStream(true);

Process process = builder.start();
InputStream combined = process.getInputStream();
~~~

When merged, stderr goes into the same stream as stdout. The parent only needs one reader. In exchange, there is no reliable metadata indicating whether each line came from stdout or stderr.

If logs require classification or a parser requires clean stdout, keep both streams separate and drain them in parallel.

### 5.6. Inheriting console

~~~java
Process process = new ProcessBuilder("tool", "--interactive")
    .inheritIO()
    .start();
~~~

`inheritIO` connects the child's standard streams to the Java process's streams. This fits interactive commands or tools whose output can go straight to the console.

When using `inheritIO`, the parent can no longer capture output via `Process` streams as with `PIPE`.

## 6. Sending stdin Properly

### 6.1. Send input then close

~~~java
try (OutputStream childInput = process.getOutputStream()) {
    childInput.write(requestBytes);
    childInput.flush();
} // close sends EOF
~~~

Closing the stream is part of the protocol. If the child reads stdin until EOF, leaving it open causes the child to wait forever.

### 6.2. Charset for stdin

If the child expects UTF-8:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
childInput.write(bytes);
~~~

Do not rely on the JVM's default charset if the protocol mandates a specific encoding. Default charsets can vary across OS, locale, and runtime version.

### 6.3. Interactive protocols

Some child processes exchange multiple rounds:

1. Parent writes a message.
2. Parent flushes.
3. Child responds on stdout/stderr.
4. Parent reads response up to a delimiter or frame boundary.
5. Parent sends the next message.
6. Finally, parent sends EOF or a shutdown command.

Do not use read-until-EOF for multi-round protocols because the child closes stdout only when exiting. Define explicit framing: newline, length prefix, delimiter, or custom protocol.

### 6.4. Bounding stdin

Do not send unbounded data without backpressure. If input is streamed from a network or file, apply size limits, timeouts, and cancellation. The child may read slowly or ignore input.

If the parent sends large input, run output drainers concurrently to avoid bidirectional deadlocks.

## 7. Redirection and Choosing Output Destinations

| Configuration | Behavior | When Suitable |
|---|---|---|
| Default `PIPE` | Parent reads/writes via Process streams | Need to process output/input in Java |
| `redirectOutput(file)` | stdout written to file | Large output, must preserve intact |
| `redirectError(file)` | stderr written to file | Want separated diagnostics |
| `redirectErrorStream(true)` | stderr merged into stdout | Source separation unnecessary |
| `inheritIO()` | Child uses parent's console streams | Interactive commands or direct output |
| `redirectOutput(DISCARD)` | Discards stdout on supporting JDKs | Output unnecessary |
| `redirectInput(file)` | stdin read from file | Input already stored on disk |

### 7.1. Append vs overwrite

`Redirect.appendTo` appends to a log file whereas `Redirect.to` writes a new file per the API. Check file rotation and permissions. Do not append infinitely to the same file across every run.

### 7.2. Redirection and Process streams

If stdout is redirected to a file, `process.getInputStream()` is no longer a pipe carrying output. By `Process` contract, the corresponding stream may be a null input stream. Likewise, when stdin is redirected from a file, `getOutputStream` is no longer a pipe writing to the child.

Never both redirect a stream and attempt to drain it as if it were still `PIPE`.

### 7.3. ProcessBuilder.Redirect.DISCARD

On supporting JDKs, `DISCARD` drops unneeded output. On older JDKs, redirect to the null device or use a discarding reader depending on OS/configuration.

Discarding output is only safe when diagnostics are guaranteed unnecessary for failure investigation.

## 8. Waiting for Process and Reading Exit Code

### 8.1. waitFor

`process.waitFor()` waits for the child to exit and returns the exit code. If the waiting thread is interrupted, the method throws `InterruptedException`.

`process.exitValue()` is valid only after the process exits; if still running, it throws `IllegalThreadStateException`.

### 8.2. Timeout

Never wait indefinitely on a command that could hang:

~~~java
boolean finished = process.waitFor(30, TimeUnit.SECONDS);

if (!finished) {
    process.destroy();
    if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
        process.destroyForcibly();
        process.waitFor();
    }
}
~~~

This timeout only bounds the process wait in this snippet. Reader tasks, file I/O, and cleanup also require dedicated timeouts/policies.

After the process is terminated, wait for reader tasks to finish and retrieve final data. If the child had descendants keeping the pipe open, readers might not receive EOF even after the root process exits.

### 8.3. Exit codes

The exit code is returned by the child per program and OS conventions. By common convention, `0` denotes success and non-zero denotes error, though exact meanings require checking the specific tool's documentation.

Do not over-interpret a single numeric code. Record command/version, exit code, stdout/stderr, and timeout status for full context.

### 8.4. onExit

Since JDK 9, `Process` provides `onExit()`, returning a `CompletableFuture` when the process terminates. It can compose lifecycle actions asynchronously:

~~~java
process.onExit().thenAccept(
    finishedProcess ->
        System.out.println(finishedProcess.exitValue())
);
~~~

`onExit` does not drain stdout/stderr automatically. If pipes are unread, the child may still block and the future will not complete.

### 8.5. ProcessHandle

Since JDK 9, `ProcessHandle` provides process details such as PID, `startInstant`, command, arguments, and descendants if supported by OS/runtime. This is useful for recording process identity and cleanup.

Do not treat PID as a permanent identity; the OS can reuse PIDs after a process exits.

## 9. Stopping Processes and Handling Descendants

### 9.1. destroy and destroyForcibly

- `destroy()` requests process termination per OS/runtime semantics.
- `destroyForcibly()` requests forcible termination.
- `isAlive()` checks whether the process is still alive.
- `waitFor(timeout, unit)` reports whether the process exited within the deadline.

`destroy` does not guarantee immediate exit. The process may handle signals, delay, or fail to exit gracefully. Use `destroyForcibly` when timeout policy requires it.

### 9.2. Child processes may spawn descendants

A command may spawn subprocesses. Stopping the root process does not always stop the entire process tree.

JDK 9+ provides:

~~~java
process.descendants()
    .forEach(ProcessHandle::destroy);
~~~

This requests termination of descendants observed at traversal time. Races exist if the child continues spawning processes; the process tree can change during cleanup.

### 9.3. Ordered termination

A best-effort sequence:

1. Take a snapshot of descendants.
2. Request descendants to terminate.
3. Request the root process to terminate.
4. Wait a grace period.
5. Forcibly terminate survivors if policy allows.
6. Verify the process tree has exited or record remaining survivors.

For strict process-tree control, use OS process groups, job objects, or containers rather than relying solely on a `ProcessHandle` snapshot. Details vary across Linux, Windows, and other platforms.

### 9.4. Interruption

When the thread managing the process is interrupted:

- Stop or clean up the child per policy.
- Close stdin so the child is not left waiting for input.
- Ensure reader tasks are not leaked.
- Restore the interrupt flag via `Thread.currentThread().interrupt()` before returning/throwing if `InterruptedException` was caught.
- Do not swallow interruption and keep waiting indefinitely.

Interruption is the caller's cancellation signal; propagate it across the entire process lifecycle.

## 10. Comprehensive Example: Concurrent Draining and Bounded Output

The following example demonstrates parallel stdout/stderr reading, sending stdin, setting timeouts, and retaining at most a bounded amount of output on the heap. It uses `ProcessHandle` and thus requires JDK 9 or newer; Java syntax can be adapted for your project's version.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public final class ExternalCommand {
    private static final int MAX_CAPTURE = 1024 * 1024;

    static final class Captured {
        final byte[] bytes;
        final long totalBytes;

        Captured(byte[] bytes, long totalBytes) {
            this.bytes = bytes;
            this.totalBytes = totalBytes;
        }

        boolean truncated() {
            return totalBytes > bytes.length;
        }

        String utf8() {
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }

    static Captured drain(InputStream input) throws IOException {
        ByteArrayOutputStream kept =
            new ByteArrayOutputStream(8192);
        byte[] buffer = new byte[8192];
        long total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            total += count;
            int remaining = MAX_CAPTURE - kept.size();

            if (remaining > 0) {
                kept.write(buffer, 0, Math.min(count, remaining));
            }
            // Keep reading even after reaching the cap so the child does not block.
        }

        return new Captured(kept.toByteArray(), total);
    }

    static Captured drainUnchecked(InputStream input) {
        try {
            return drain(input);
        } catch (IOException e) {
            throw new CompletionException(e);
        }
    }

    static void terminateTree(Process process)
            throws InterruptedException {
        List<ProcessHandle> children =
            process.descendants().collect(Collectors.toList());

        Collections.reverse(children);
        children.forEach(ProcessHandle::destroy);
        process.destroy();

        if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
            children.stream()
                .filter(ProcessHandle::isAlive)
                .forEach(ProcessHandle::destroyForcibly);
            process.destroyForcibly();
            process.waitFor();
        }
    }

    public static void main(String[] args) throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/example-tool",
            "--mode",
            "transform"
        );

        builder.directory(new File("/srv/app/work"));
        builder.redirectErrorStream(false);
        builder.environment().put("LANG", "C.UTF-8");

        ExecutorService readers = Executors.newFixedThreadPool(2);
        Process process = null;

        try {
            process = builder.start();

            // Start draining both pipes right after start.
            Process child = process;
            CompletableFuture<Captured> stdout =
                CompletableFuture.supplyAsync(
                    () -> drainUnchecked(child.getInputStream()),
                    readers
                );

            CompletableFuture<Captured> stderr =
                CompletableFuture.supplyAsync(
                    () -> drainUnchecked(child.getErrorStream()),
                    readers
                );

            // Close stdin after sending so the child sees EOF.
            try (OutputStream input = process.getOutputStream()) {
                input.write("input payload\n"
                    .getBytes(StandardCharsets.UTF_8));
                input.flush();
            }

            boolean finished =
                process.waitFor(30, TimeUnit.SECONDS);

            if (!finished) {
                terminateTree(process);
                throw new IllegalStateException(
                    "External command timed out"
                );
            }

            int exitCode = process.exitValue();

            Captured out = stdout.get(5, TimeUnit.SECONDS);
            Captured err = stderr.get(5, TimeUnit.SECONDS);

            System.out.println("exitCode=" + exitCode);
            System.out.println("stdoutBytes=" + out.totalBytes
                + " truncated=" + out.truncated());
            System.out.println("stderrBytes=" + err.totalBytes
                + " truncated=" + err.truncated());

            // Only decode text if the tool guarantees UTF-8 output.
            System.out.println(out.utf8());
            System.err.println(err.utf8());

            if (exitCode != 0) {
                throw new IllegalStateException(
                    "External command failed with exit code "
                    + exitCode
                );
            }
        } catch (InterruptedException e) {
            if (process != null && process.isAlive()) {
                terminateTree(process);
            }
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            if (process != null) {
                try {
                    process.getOutputStream().close();
                } catch (IOException ignored) {
                    // Process may have already closed the pipe.
                }
            }
            readers.shutdown();
            if (!readers.awaitTermination(5, TimeUnit.SECONDS)) {
                readers.shutdownNow();
            }
        }
    }
}
~~~

This example illustrates key principles, but a production wrapper must add policies for:

- Output files or streaming when output exceeds the cap.
- Timeouts for reader tasks and cleanup.
- Process descendants spawned after the snapshot.
- Bounded logging and masking sensitive data.
- Allowlisting executable paths, arguments, and environment.
- Checking file permissions, disk quotas, and resource limits.
- Handling failures when the process exits while the parent is writing stdin.
- Handling state if forcible termination fails.

Do not treat this example as a complete process management library without adapting it to your OS and the specific command's contract.

## 11. Choosing Output Handling by Use Case

| Use Case | Approach |
|---|---|
| Command returns small JSON | Drain concurrently, cap output, decode explicit charset |
| Command exports a large file | Redirect stdout to file |
| Tool needs to display live logs | `inheritIO` or redirect to log file |
| Need to separate warnings/errors | Keep stdout and stderr separate, drain in parallel |
| Diagnostics unneeded | Redirect `DISCARD` if supported by JDK |
| Tool takes large input | Stream stdin, close promptly, drain output concurrently |
| Multi-round interactive tool | Define framing/protocol and per-step timeouts |
| Multi-command pipeline | Use `ProcessBuilder.startPipeline` on supporting JDKs or manage each process |
| Long-running command | Timeouts, cancellation, and process-tree cleanup |
| Sensitive output | Restricted file permissions, never log verbatim |

### 11.1. Pipelines

JDK 9+ provides `ProcessBuilder.startPipeline` for a pipeline of `ProcessBuilder`s. Stdout of an earlier process connects to stdin of the next via pipes.

Understand clearly:

- Which process emits stderr and how each process's stderr is collected.
- Each process's exit code.
- Which process failed first.
- How to close the pipeline and terminate all processes.
- Backpressure between stages.

Do not assume a pipeline succeeded just because the final process exited with 0; inspect stage results per your contract.

## 12. Charset, Newlines, and Binary Data

### 12.1. Converting bytes to text

Process streams are byte streams. When converting to `String`, know the charset:

~~~java
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

Do not use `new String(bytes)` when the protocol requires a specific encoding, as that constructor uses the JVM default charset.

### 12.2. Child locale

Some commands choose encoding based on locale/environment. When supported by the tool, configure locale explicitly and consult its documentation. `LANG` alone does not guarantee identical behavior across all executables.

### 12.3. Newlines and framing

Output may use LF, CRLF, or custom delimiters. Do not assume one `read` corresponds to one line or one message. `InputStream` may return fewer bytes than requested; parsers must accumulate up to delimiters/frame boundaries.

### 12.4. Binary output

If the child produces images, archives, compressed streams, or binary protocols, do not decode as UTF-8. Write raw bytes verbatim or use an appropriate parser.

## 13. Security When Running External Programs

### 13.1. Allowlist executables

Permit only explicitly approved executables. Avoid taking arbitrary executable names from user requests.

Use absolute paths where the environment allows to prevent unexpected `PATH` resolution. Verify binary owner, permissions, and version.

### 13.2. Never build shell commands from input

Safer:

~~~java
new ProcessBuilder(
    "/usr/bin/convert",
    "--input",
    validatedInputPath,
    "--output",
    validatedOutputPath
);
~~~

Higher risk comes from building a shell string by directly concatenating input. Shell metacharacters, quotes, substitution, and redirection can alter command meaning.

If a shell must be used, pass a fixed script and validated arguments following OS-specific rules. Do not treat a generic quoting helper as safe across all shells.

### 13.3. Validate arguments and paths

Check:

- Values belong to allowlists/ranges.
- Paths remain inside the allowed workspace after normalization/resolution.
- No path traversal is permitted.
- File types and sizes are appropriate.
- Prevent option injection if the tool interprets arguments starting with a hyphen.
- Never allow user input to control the executable name.

### 13.4. Least privilege

Run children under a least-privileged user. Restrict filesystem, network, environment, and resource consumption via OS/container controls where needed.

`ProcessBuilder` does not automatically drop privileges to another user.

### 13.5. Secrets and output

Avoid passing secrets via the command line because process listings and diagnostics may capture them. Do not log unfiltered stdout/stderr if it could contain tokens, personal data, or file contents.

Set output file permissions, retention, and encryption according to data sensitivity.

## 14. Timeouts, Retries, and Resource Limits

### 14.1. Timeouts must cover the entire operation

An operation may include:

1. Time to start the process.
2. Time to send stdin.
3. Child execution time.
4. Time to drain stdout/stderr.
5. Time to clean up descendants.
6. File read/write time.

Establish an overall operation deadline rather than calling `waitFor(timeout)` alone and assuming every step is bounded.

### 14.2. Retries can duplicate side effects

If a command completed partial work before timing out, retrying can produce duplicate output or modify files twice. Retry only when the operation is idempotent or uses idempotency keys/transactional staging.

### 14.3. Limit concurrency

Each child consumes CPU, memory, file descriptors, threads, and I/O. Use a semaphore/bulkhead or bounded queue to limit concurrent processes.

Do not spawn unbounded new processes when commands slow down; doing so exhausts resources and creates retry storms.

### 14.4. Limit output and disk

Set caps on output capture, file quotas, and retention. When output exceeds the cap, keep draining while marking truncated or switching to a quota-bounded file.

Check free disk space and behavior on write failure. Disk full conditions can cause the child to block or exit with error.

### 14.5. Process leaks

An abandoned process can hold onto:

- CPU.
- Memory.
- File descriptors/handles.
- Pipes.
- Locks or file locks.
- Child processes.
- Temporary files.

Record PID, start time, command identity, owning request, and start/finish timestamps. Ensure cancellation and shutdown paths both clean up processes.

## 15. Observing and Diagnosing ProcessBuilder in Production

### 15.1. Metrics to record

- Running processes by command type.
- Start success/failure counts.
- Exit code distribution.
- Duration histogram.
- Timeout/cancellation counts.
- Output bytes and truncation counts.
- Reader failure counts.
- Surviving descendants after cleanup.
- CPU/memory usage if exposed by OS.

Do not use raw command lines as metric labels due to high cardinality and potential sensitive data.

### 15.2. Lifecycle logs

Log key milestones:

- Request/job ID.
- Executable identity and version.
- Sanitized arguments.
- Controlled working directory.
- Start timestamp and PID.
- Timeout deadline.
- Exit code or signal/termination outcome.
- stdout/stderr byte counts.
- Artifact path and checksum if needed.

Do not log secrets or full output by default.

### 15.3. Investigating a hung process

When a command does not exit:

1. Verify the process is alive with the matching PID/start time.
2. Check whether the process is using CPU or waiting.
3. Verify the parent is draining both stdout and stderr.
4. Check whether the child is waiting for stdin EOF.
5. Inspect file/lock/network operations the child is waiting on.
6. Check descendants.
7. Check output files/disk quotas.
8. Capture a JVM thread dump if reader/waiter threads are also stuck.
9. Use OS process inspection to view child state and open handles.

Never kill a process solely over a "still running" log line; verify timeout policy and side effects first.

### 15.4. JFR and thread dumps

JFR can show Java threads parking, blocking, or waiting on I/O inside the wrapper. Thread dumps can reveal:

- A thread blocked in `waitFor`.
- A reader thread blocked in `InputStream.read`.
- A stdin writer thread blocked in `OutputStream.write`.
- Executor workers exhausted or not shut down.

JFR/`ThreadMXBean` describe the JVM side; OS tools are necessary to understand the external child process.

## 16. Common Errors

| Error | Consequence | Fix |
|---|---|---|
| `waitFor` before draining output | Child blocks when pipe fills | Start readers first |
| Reading stdout then stderr | Deadlock when stderr pipe fills | Drain in parallel or merge |
| Not closing stdin | Child waits for EOF | Close output stream after writing input |
| `readAllBytes` on unbounded output | Heap spikes or OOME | Cap, stream, or redirect to file |
| Stopping reads at cap | Pipe fills and child blocks | Keep draining and discard excess bytes |
| Missing timeout | Process hangs forever | `waitFor(timeout)` and cleanup |
| Destroying only root process | Descendants stay running | `ProcessHandle`/OS process groups |
| Using default charset | Corrupted text encoding | Explicit charset per protocol |
| Building shell commands from input | Command injection | Executable allowlist and argument list |
| Ignoring exit code | Undetected command failures | Check exit status and diagnostics |
| Logging only stderr | Missing crucial stdout | Record both streams per policy |
| Undersized reader executor | Reader tasks starved | Size capacity to match pipes/processes |
| Retrying every timeout | Repeated side effects | Idempotency and retry policy |
| Missing cleanup on interrupt | Orphaned processes | Propagate cancellation and terminate |

## 17. ProcessBuilder Wrapper Design Checklist

- Is the executable on an allowlist with the expected version?
- Are arguments passed as separate elements?
- Is a shell genuinely needed?
- Is the working directory set explicitly?
- Is the environment minimal yet sufficient for the child?
- Are there any secrets in the command line or output?
- Are stdin/stdout/stderr mapped accurately?
- Does the child require EOF to finish input?
- Are stdout and stderr drained concurrently?
- Is output memory-bounded or redirected?
- When the capture cap is reached, do readers continue draining?
- Are charset and binary/text protocol specified?
- Does timeout cover write, wait, drain, and cleanup?
- Does interruption stop the process and reader tasks?
- Can descendants survive after the root process exits?
- Are both exit code and timeout status checked?
- Are concurrency and resource usage bounded?
- Do output files have quotas, permissions, and retention?
- Are PID/start time, duration, and output byte counts logged?
- Has it been tested on the exact OS/JDK and tool version?

## Key Takeaways

`ProcessBuilder` launches processes using an executable and argument list; `Process` exposes stdin via `getOutputStream`, stdout via `getInputStream`, and stderr via `getErrorStream`. These three streams typically use finite-capacity pipes. If the parent waits for the child before reading output, reads stdout before stderr, or writes large stdin without draining output, the processes can deadlock. Start stdout/stderr readers immediately after `start`, drain concurrently, and keep reading even past capture caps. Close stdin after sending input so the child receives EOF. Choose capture, file redirection, merging stderr, or `inheritIO` according to need; specify charsets explicitly and never decode binary data as text. Apply timeouts to the whole operation, check exit codes, handle interruption, and clean up descendants per policy. Use executable allowlists, argument lists, path validation, least privilege, output caps, and concurrency limits to protect the service. A reliable wrapper must manage the entire process lifecycle, all three standard streams, output volume, and operational evidence—not merely call `start` and `waitFor`.
