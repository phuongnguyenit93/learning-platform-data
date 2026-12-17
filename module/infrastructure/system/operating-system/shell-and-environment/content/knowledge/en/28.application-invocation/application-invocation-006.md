# Avoiding Deadlocks from Unread Output Buffers

> **Chapter:** Application Invocation  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — mastering shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and invoking external programs from applications.  
> **Focus:** A parent process launches an external command with pipes for `stdout`/`stderr` yet fails to read them in time. Once a pipe fills, the child process can block on `write`; if the parent is calling `wait` or writing to `stdin`, the entire system stops making progress. This lesson explains the causes, concurrent reading patterns, and timeout, capacity-limit, and cleanup strategies across runtimes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **process**, **file descriptor/handle**, **pipe**, **OS kernel buffer**, **library buffer**, and **terminal**.
2. Explain why `stdout`/`stderr` pipes have **finite capacity**, causing a child's write call to block when no space remains.
3. Recognize deadlocks caused by calling `waitFor()`/`WaitForExit()` before the parent reads output, or by reading `stdout` and `stderr` **sequentially**.
4. Distinguish **deadlock**, **normal backpressure**, **starvation**, **buffering delaying output appearance**, **a genuinely slow child**, and **waiting for EOF on `stdin`**.
5. Pick safe APIs: Python `subprocess.run`/`communicate()`; Java `ProcessBuilder` with redirection or draining; Node.js `spawn`; .NET `ProcessStartInfo` with asynchronous reading.
6. Manage `stdout` and `stderr` **concurrently** or merge intentionally; never neglect one stream thinking "I only use `stdout`".
7. Close `stdin` to signal EOF when the protocol requires it; understand how bidirectional pipelines can form circular waits.
8. Verify exit codes, timeouts, cancellation, memory limits, output security, and child process cleanup.
9. Reproduce hang conditions **safely** using dummy data and timeouts without impacting real processes.
10. Produce a checklist before integrating external commands into CLIs, services, CI, or concurrent request handlers.

**Scope:** This lesson covers **program runtimes in general**, not a single language. Examples in Java, Python, Node.js, and .NET are **different expressions of the exact same OS pipe problem**, not different deadlock mechanisms. Never run unbounded hang experiments on production machines.

## 2. Big Picture: Parent Calling Child and I/O Streams

An application calling an external program typically creates three standard channels:

~~~text
                     Parent process (application)
                   +---------------------------+
  input to child <-| writes to child's stdin   |
                   |                           |
  child output  --->| reads child's stdout     |
  child errors  --->| reads child's stderr     |
                   | waits for child to exit   |
                   +---------------------------+
                           |    |    |
                    stdin  |    |    | stderr
                           v    ^    ^
                   +---------------------------+
                   | Child process (command)   |
                   | reads stdin               |
                   | writes stdout and stderr  |
                   | exits, returns exit code  |
                   +---------------------------+
~~~

In practice, each channel has **two ends**, a **kernel buffer**, potentially runtime library stream wrappers, and its own lifecycle. When the parent redirects output to read (capture) it, the child's `stdout`/`stderr` no longer automatically go to a terminal; **the parent must consume** those bytes or redirect them elsewhere.

### 2.1. `stdout`, `stderr`, and `stdin` Serve Different Roles

| Stream | Typical Direction | Example Data | Risk When Mishandled |
|---|---|---|---|
| `stdin` (fd 0 on POSIX) | Parent → child | Config text, requests, binary payloads | Child waits for input/EOF; parent waits for child. |
| `stdout` (fd 1) | Child → parent | Parseable results, JSON, logs | Pipe fills if parent does not read. |
| `stderr` (fd 2) | Child → parent | Warnings, progress, diagnostics | Pipe fills even if parent reads `stdout`. |

Never assume a child **only** writes `stdout`. Many CLI tools write progress or ordinary notices to `stderr`, and log volume can spike sharply on errors.

### 2.2. Pipes Can Block Writes

Simplifying a unidirectional pipe:

~~~text
child write(stdout) -> [ kernel pipe buffer ] -> parent read(stdout)
                         finite capacity

When pipe has space: child can write more.
When pipe is full: blocking write waits for reader to free space.
When reader never reads: child can get stuck in write.
~~~

Actual pipe capacity **depends on the operating system, version, flags, runtime, and how the pipe is created**; do not rely on a fixed number like "64 KiB on every machine". A `write` may also complete partially, return an error, or run non-blocking depending on API/flags. This lesson focuses on **blocking pipes** created by standard process APIs.

### 2.3. Kernel Buffers Differ from Application Buffers

The **kernel pipe buffer** holds bytes between processes. In addition, the child may use `stdio` buffering (C), `print` buffering (Python), `BufferedWriter` (Java), logging queues, or other libraries.

Consequently, two distinct phenomena occur:

- **Output has not appeared because the child hasn't flushed:** bytes remain inside the **child's** buffer; the pipe is not necessarily full.
- **Child is blocked because the pipe is full:** bytes were pushed by the child until the kernel accepts no more; **the parent must read**, change redirection, or address a slow consumer.

Passing an "unbuffered output" flag helps output show up sooner, yet **does not fix a deadlock caused by the parent failing to read the pipe**.

## 3. Classic Circular Wait: Wait First, Read Later

### 3.1. A Sequence That Looks Reasonable Yet Is Dangerous

~~~text
Parent:
    start child
    wait for child to exit
    read all stdout
    read all stderr

Child:
    write lots of stdout
    ...
    exit
~~~

If the `stdout` pipe fills before the child can `exit`:

~~~text
Parent waits for child to exit
       ^               |
       |               v
Child waits for pipe space to write
       ^               |
       |               v
Parent hasn't read pipe because it's waiting
~~~

This is a **circular wait with zero progress**. The parent plans to read after the child exits, while the child cannot exit because it is waiting for the parent to read.

### 3.2. Necessary Conditions for Deadlock to Occur

Calling `waitFor()` before reading does not **always** hang. If output is smaller than the pipe capacity, or the child redirects itself to a file, it can complete normally. Whether deadlock triggers depends on **data volume, write patterns, reader state, and scheduling timing**—making bugs notoriously prone to appearing only in CI/production under heavier output.

### 3.3. A Design Flaw Not Fixed by Enlarging Pipe Size

Increasing pipe capacity (where the OS allows) only **shifts the threshold where hanging begins**. Once data exceeds the new limit, the parent still isn't reading and the circular wait returns. The right fix is **reading while the process runs** or **redirecting output to an appropriate sink**.

### 3.4. Why Timeouts Do Not Automatically Fix the Root Cause

Timeouts keep the system from waiting forever and allow **controlled error reporting**; they do not magically free pipe capacity. If a timeout merely makes the parent stop waiting without **canceling and reaping the child**, the child process may remain stuck, holding resources or orphaned.

Complete timeout handling must address: **cancel/kill policy, closing streams, waiting for process exit (reaping), and recording failure status**.

## 4. Second Trap: Reading All of `stdout` Before Reading `stderr`

### 4.1. Sequential Reading Can Form a New Circular Wait

Even when the parent decides to read output **before waiting**, the following order remains dangerous:

~~~text
Parent:
    start child
    read stdout until EOF
    read stderr until EOF
    wait

Child:
    write a lot to stderr
    write to stdout
    exit
~~~

Once the `stderr` pipe fills, the child stalls inside its `stderr` write, never reaching its `stdout` write or exit. Meanwhile, the parent reads `stdout` **until EOF**, which arrives only when every `stdout` writer closes—and the child is still alive. Thus:

~~~text
Parent wants stdout EOF
           |
           v
Child must exit/close stdout
           |
           v
Child is blocked writing stderr
           |
           v
Parent must read stderr to free space
           |
           +---- Parent isn't reading stderr yet (still waiting for stdout EOF)
~~~

**Conclusion:** Reading `stdout` first and `stderr` afterward **is not** a general solution. You must read **both channels concurrently**, merge them intentionally, or redirect one/both away from pipes.

### 4.2. The Reverse Direction Can Also Deadlock

Reading `stderr` to EOF and then reading `stdout` can likewise hang if `stdout` fills before the child closes `stderr`. There is no rule saying "`stderr` is always small so it's safe"; when errors strike, `stderr` can be enormous.

### 4.3. Bugs Often Stay Hidden on Small Local Tests

If a program prints only a few lines, neither pipe fills and everything appears normal. When CI enables verbose/debug logging, data crosses the buffer limit and hangs. The advice is not "wait until logs grow to fix it", but **design concurrent draining from the start**.

### 4.4. `ReadToEnd` Can Also Block

A `ReadToEnd()` API waits for **EOF**, not "read currently available bytes and return immediately". Calling `ReadToEnd(stdout)` before consuming `stderr` can hang just as above. Never confuse "continuous reading" with "reading multiple streams concurrently".

## 5. Third Trap: `stdin` and `stdout` Waiting on Each Other

### 5.1. Interactive Protocols Can Deadlock Bidirectionally

Suppose the parent plans to write all input before reading any output:

~~~text
Parent:
    write huge input to child stdin
    close stdin
    read stdout

Child:
    read small input block
    produce a lot of stdout
    read next input block
~~~

If `stdout` fills up, the child blocks writing `stdout` and stops reading `stdin`. The parent keeps writing `stdin` until **the `stdin` pipe also fills**, and blocks. Each waits for the other to consume:

~~~text
Parent write(stdin)  -- blocked: child not reading
     ^                                      |
     |                                      v
Child write(stdout) -- blocked: parent not reading
~~~

The fix is **running the input producer and output consumers concurrently**, or using an API like `communicate` that multiplexes all pipes instead of ordering bidirectional I/O sequentially.

### 5.2. Failing to Close `stdin` Leaves the Child Waiting for EOF

Some programs read until **end-of-file** before computing results—such as text filters reading full input. If the parent opens a `stdin` pipe and never **closes the writer** after sending data, the child can wait forever:

~~~text
Parent: sends "hello" then waits
Child:  read(...) waits for more input or EOF
Parent: hasn't closed stdin
~~~

This can be a **protocol/EOF wait**, without `stdout` ever filling up. When designing an API, specify whether messages end via **EOF**, newline, payload length, or a dedicated marker.

### 5.3. EOF Differs from a Newline

Sending `\n` lets line-oriented programs process one request, yet **does not** replace EOF for programs reading until end-of-stream. Conversely, closing `stdin` prematurely prevents a multi-request program from accepting further data.

### 5.4. Half-Close Makes Sense in Appropriate Protocols

On a process's `stdin` pipe, **closing the write end** tells the child no more input is coming. You do not close the `stdout`/`stderr` read ends at that point: the parent normally needs to **keep reading output** until the child finishes.

Typical sequence:

~~~text
1. Start process.
2. Start draining stdout/stderr.
3. Feed stdin (if needed).
4. Close stdin once finished, signaling EOF.
5. Await process completion and drain completion.
6. Evaluate exit status; release handles.
~~~

If the child can emit substantial output **before** reading further input, ensure step 2 runs before or concurrently with step 3.

## 6. Deadlock, Starvation, Buffering, and Timeout: Do Not Misdiagnose

| Symptom | Likely Root Cause | Distinguishing Sign | Remediation |
|---|---|---|---|
| Child won't exit, `stdout` pipe full | Circular wait from parent waiting for exit | Parent is waiting; child blocked in `write` | Drain output while running. |
| Parent reads `stdout` for EOF, `stderr` full | Circular wait between two streams | One reader active, other stream unread | Drain concurrently or merge/redirect. |
| Parent writing `stdin`, child writing `stdout` | Bidirectional circular wait | Both writes blocked | Read/write concurrently or use `communicate`. |
| Child waiting to read input | Protocol missing EOF/delimiter | Child blocked in `read`, parent hasn't closed | Terminate input per protocol. |
| Output arrives very late yet child runs | Child buffer hasn't flushed | Appears on exit or flush | Adjust flushing, `-u` if supported by tool. |
| Child processes big data and progresses | Genuinely long operation | CPU/I/O progress rises; output isn't sole proof | Appropriate timeout and progress/metrics. |
| Parent consumes stream slower than child | Normal backpressure | Producer slows yet consumer keeps reading | Rate control; bounded queues. |
| Child hung on own lock/network | Unrelated to pipes | Thread dump / different syscall state | Debug the actual resource and enforce timeout. |

**Deadlock** means zero progress because parties wait on one another; **backpressure** is valid flow control when a slow consumer is still reading. When a system stalls, investigate both rather than labeling every long wait a "deadlock".

### 6.1. A Timeout Does Not Identify the Cause

A 30-second timeout could be caused by a full pipe, slow network, lock, child awaiting input, or tool missing on `PATH`. Error reports should attach the **sanitized/safe command**, deadline, process state, **bounded** captured `stdout`/`stderr`, and verifiable causes—avoiding raw secrets.

### 6.2. Why Small Output Is No Guarantee of Safety

Not all outputs are lines of text. A program may write binary data, images, archives, or protobuf blocks. A single large write can exceed pipe capacity. Designs must remain safe under **unpredictable output sizes**.

### 6.3. When a Child Spawns Grandchildren

If the child spawns a grandchild that keeps **`stdout`/`stderr` pipe write ends** open, the parent may not see EOF even after the direct child exits. This is not always a full-pipe deadlock: a live writer keeps read-to-EOF waiting. Manage **process trees, handle inheritance**, and close unneeded handles.

## 7. Choose the I/O Model Before Calling a Process

| Need | Suitable Pattern | Things to Watch |
|---|---|---|
| Want output directly on terminal | Inherit `stdout`/`stderr`, no capture pipes | Logs display live; no data captured to parse. |
| Only care about exit code | Inherit/redirect `stdout`+`stderr` to sink | Never create a `PIPE` and leave it unread. |
| Small output, known bound | Capture `stdout`+`stderr` concurrently | Watch memory and timeouts. |
| Large output needing incremental parse | Streaming consumers for both `stdout`/`stderr` | Prevent unbounded queue/memory growth; enforce backpressure. |
| Need large log file | Redirect directly to an authorized file | Overwrite/append/quota/cleanup rules. |
| Want one unified log channel | Merge `stderr` into `stdout` if API allows | Loses stream separation and some semantics. |
| Protocol with large `stdin` | Feed `stdin` and drain outputs concurrently | Close/half-close `stdin` on time. |
| Calling untrusted tool | Sandbox, timeout, bounded capture, least privilege | Never invoke a shell with untrusted strings. |

### 7.1. "Consume Output" Does Not Mean "Keep Everything in RAM"

A reader can consume output by writing to a file, sending to a backpressured logger, parsing chunks incrementally, or **intentionally discarding bytes** after checking they aren't needed. Calling `ReadToEndAsync()` and storing a 10 GB string avoids pipe deadlock yet causes **out-of-memory**.

### 7.2. Avoid Unbounded Global Shared Buffers

Concurrent readers might push data into an unbounded `List`, queue, or `StringBuilder`. If the downstream consumer is slow, memory grows even though pipes are drained. Production designs should define:

- Byte/record caps for retained output.
- Policy upon exceeding cap: cancel child, spill to disk, sample, or truncate with a marker.
- Binary/UTF-8 text policy and decoder handling for partial multibyte sequences.
- Sanitization for logs containing secrets or ANSI control characters.

### 7.3. Reading Both Streams Trades Off Ordering

When reading `stdout` and `stderr` from **two separate pipes** on two threads/tasks, no exact timestamp or cross-stream total ordering is guaranteed for emitted bytes. Merging `stderr` into `stdout` at the OS layer before reading gives a single channel, yet child buffering and lost source distinction still apply. Never promise "exact `stdout`/`stderr` interleaving order" after capturing separately and concatenating arrays afterward.

## 8. Java `ProcessBuilder`: Mistake of `waitFor` Before Reading

### 8.1. Unsafe Pattern: Child May Write Large Output

~~~java
// BAD PATTERN ONLY: do not run if child command prints substantial output.
Process process = new ProcessBuilder("some-command", "--verbose").start();

int exitCode = process.waitFor();         // Can hang here.
byte[] out = process.getInputStream().readAllBytes();
byte[] err = process.getErrorStream().readAllBytes();
~~~

`waitFor()` waits for the process to exit, yet the child may be **unable to exit** because `stdout` or `stderr` pipes are full. Calling `readAllBytes()` **after** `waitFor()` cannot help an already blocked child.

Do not confuse `getInputStream()` with child `stdin`. From the **parent's** perspective, `getInputStream()` reads the child's **`stdout`**; `getOutputStream()` writes to the child's **`stdin`**.

### 8.2. Second Mistake: Draining `stdout` Before Draining `stderr`

~~~java
// BAD PATTERN ONLY if stderr can be large:
Process process = new ProcessBuilder("some-command").start();

byte[] out = process.getInputStream().readAllBytes(); // Waits for stdout EOF.
byte[] err = process.getErrorStream().readAllBytes(); // stderr not read yet.
int exitCode = process.waitFor();
~~~

If the child writes heavily to `stderr`, it can block before closing `stdout`, leaving `readAllBytes(stdout)` stuck forever. **Swapping the two streams does not solve the problem.**

### 8.3. When Display Only Is Needed: `inheritIO`

~~~java
Process process = new ProcessBuilder("java", "-version")
        .inheritIO()
        .start();

int exitCode = process.waitFor();
System.out.println("exit=" + exitCode);
~~~

`inheritIO()` attaches the child's standard streams to the parent's streams, avoiding capture pipes that Java code must drain. This example runs `java -version` in an environment with Java installed and performs no destructive actions.

**Caution:** If the parent's own `stdout`/`stderr` is itself a pipe that a supervisor **is not reading**, backpressure simply shifts one level up. Inherit is not a "zero-pipe guarantee"; it only avoids forgetting to drain pipes created by this call.

### 8.4. Redirecting Each Stream Individually

~~~java
ProcessBuilder pb = new ProcessBuilder("java", "-version");
pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
pb.redirectError(ProcessBuilder.Redirect.INHERIT);

Process process = pb.start();
int exit = process.waitFor();
~~~

`Redirect.DISCARD` (Java 9+) discards `stdout`; `stderr` follows the parent's `stderr`. Discard data only when it is **not needed for verification**. A process can return exit code `0` yet fail to create expected output; the application must still verify postconditions.

### 8.5. `ProcessBuilder` Redirection Modes

| Mechanism | Meaning | Risks / Trade-offs |
|---|---|---|
| `Redirect.PIPE` (default) | Java parent gets streams to read/write | **Must** consume output and manage `stdin`. |
| `Redirect.INHERIT` | Shares parent's streams | Parent/supervisor must handle its own I/O. |
| `Redirect.DISCARD` | Discards output | Loses logs/results if needed later. |
| `redirectOutput(file)` | Output goes straight to file | Must manage paths, permissions, quotas, overwrites. |
| `redirectError(file)` | `stderr` goes straight to file | Avoid accidentally overwriting critical logs. |
| `redirectErrorStream(true)` | Merges `stderr` into `stdout` | One stream to read; loses separation. |

### 8.6. Merging `stderr` into `stdout` When Separation Is Unneeded

Java 11+ example:

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

class OneMergedStream {
    public static void main(String[] args) throws Exception {
        ProcessBuilder pb = new ProcessBuilder("java", "-version");
        pb.redirectErrorStream(true);
        Process child = pb.start();

        // Send no input; signal EOF if child tries to read stdin.
        child.getOutputStream().close();

        // Read immediately while child runs, before waitFor.
        try (InputStream merged = child.getInputStream()) {
            merged.transferTo(System.out);
        }

        int exit = child.waitFor();
        System.out.println("exit=" + exit);
    }
}
~~~

Because `redirectErrorStream(true)` is set **before `start()`**, both streams merge. `child.getErrorStream()` is no longer an independent source of useful `stderr` data.

**Limitation:** The merged stream may be binary or unbounded; `transferTo(System.out)` passes raw bytes, yet if **parent `stdout` blocks**, slow-consumer stalling still occurs downstream. Never merge when `stderr` must be parsed separately.

### 8.7. Do Not Misorder Setup and `start`

~~~java
ProcessBuilder pb = new ProcessBuilder("java", "-version");
pb.redirectErrorStream(true);  // Before start.
Process child = pb.start();
~~~

Configuring `ProcessBuilder` after `start()` **does not rewire pipes of an already-started process**. Similarly, calling `pb.directory(...)` after startup does not alter the running child's CWD.

## 9. Java: Draining `stdout` and `stderr` with Two Concurrent Threads

When you need **separate `stdout`/`stderr`**, launch parallel readers before waiting on the child. The Java 11+ example below counts bytes without storing large logs in RAM:

~~~java
import java.io.InputStream;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class DrainBothStreams {
    static long drain(InputStream in) throws Exception {
        byte[] buffer = new byte[8192];
        long count = 0;
        try (InputStream stream = in) {
            int n;
            while ((n = stream.read(buffer)) != -1) {
                count += n;
            }
        }
        return count;
    }

    public static void main(String[] args) throws Exception {
        Process process = new ProcessBuilder("java", "-version").start();
        process.getOutputStream().close();

        ExecutorService readers = Executors.newFixedThreadPool(2);
        Future<Long> stdout = readers.submit(
            () -> drain(process.getInputStream())
        );
        Future<Long> stderr = readers.submit(
            () -> drain(process.getErrorStream())
        );

        try {
            if (!process.waitFor(10, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
                throw new IllegalStateException("child timed out");
            }

            // Both readers ran while the child wrote data.
            System.out.println("stdout-bytes=" + stdout.get());
            System.out.println("stderr-bytes=" + stderr.get());
            System.out.println("exit=" + process.exitValue());
        } finally {
            readers.shutdownNow();
        }
    }
}
~~~

This starts two independent readers as soon as the process starts and applies a timeout **to the process**. It demonstrates the core pattern; production code must add **deadlines on `Future`s**, closing streams on timeout, thread exception handling, **descendant process** management, and concurrency bounds on processes/readers.

### 9.1. Why Is Reading into a Byte Counter Still Useful?

When the goal is simply **preventing the child from blocking**, a reader can consume and count bytes without keeping all data. In practice, `stderr` often retains a bounded tail/head for diagnostics while `stdout` is parsed record-by-record into a consumer.

### 9.2. Other Risks of the Two-Thread Model

- Launching thousands of concurrent processes can spawn **thousands of threads**, exhausting resources.
- Reader threads can block on a slow downstream sink (logger/network).
- `Future.get()` can still wait indefinitely if **a grandchild holds the pipe writer open** after the direct child exits.
- If a reader throws an exception, detect and propagate it instead of silently treating empty `stdout` as success.
- For UTF-8 output, individual `read()` calls do not align with code-point boundaries; decoders must handle split multibyte sequences across chunks.

### 9.3. Alternative: Redirect Both Streams Directly to Files

If a tool produces large output and logs must be saved, redirect **before `start()`**:

~~~java
// Configuration sample only; create fresh paths inside an authorized workspace.
ProcessBuilder pb = new ProcessBuilder("some-command", "--verbose");
pb.redirectOutput(stdoutLogFile);
pb.redirectError(stderrLogFile);
Process child = pb.start();
int code = child.waitFor();
~~~

Here `stdoutLogFile`/`stderrLogFile` are `java.io.File` instances created beforehand in real code. Never assume files exist or can be overwritten safely. OS/file descriptors can still block on a full/slow disk, yet the circular wait from an unread Java parent **capture pipe** is eliminated.

## 10. Python `subprocess`: Why `communicate()` Is Safer Than `wait()`

### 10.1. Bad Pattern: `wait` Before Reading `PIPE`

~~~python
import subprocess
import sys

# BAD ILLUSTRATION; do not run variants without timeouts.
process = subprocess.Popen(
    [sys.executable, "-c",
     "import sys; sys.stdout.buffer.write(b'X' * 1000000)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
process.wait()                  # Can wait forever because stdout fills up.
output = process.stdout.read()  # Never reaches this line.
~~~

Python documentation warns that `Popen.wait()` with `stdout=PIPE` or `stderr=PIPE` can deadlock if the child produces enough output. The flaw is **combining `wait` with unread pipes**.

### 10.2. Appropriate API for Short Commands: `subprocess.run`

~~~python
import subprocess
import sys

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; sys.stdout.write('ok\\n'); sys.stderr.write('note\\n')",
    ],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=False,
)

print("stdout:", result.stdout.strip())
print("stderr:", result.stderr.strip())
print("exit:", result.returncode)
~~~

Output:

~~~text
stdout: ok
stderr: note
exit: 0
~~~

`subprocess.run` manages I/O exchange and waits for completion. With `capture_output=True`, both `stdout` and `stderr` are collected. `timeout` caps execution time once the process starts (on some platforms initial process creation may not interrupt immediately).

### 10.3. `check=True` Does Not Replace Draining

~~~python
result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    capture_output=True,
    text=True,
    timeout=5,
    check=False,
)
print(result.returncode)  # 7
~~~

With `check=True`, `run` raises `subprocess.CalledProcessError` on nonzero exit codes. Exit-code classification happens **after** properly consuming output.

### 10.4. `capture_output` Holds All Data in RAM

`run(capture_output=True)` is unsuitable for commands emitting gigabytes or unbounded output. It solves pipe reading, yet can **exhaust parent RAM**. For large outputs, choose file redirection or bounded streaming consumers.

### 10.5. When Only the Exit Code Is Needed: Do Not Create Capture `PIPE`s

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('visible through parent stdout')"],
    stdin=subprocess.DEVNULL,
    stdout=None,              # Inherit stdout.
    stderr=None,              # Inherit stderr.
    timeout=5,
    check=False,
)
print("exit:", result.returncode)
~~~

With `stdout=None` and `stderr=None`, the child shares the parent's standard streams. If **display is unneeded**, use `stdout=subprocess.DEVNULL` and `stderr=subprocess.DEVNULL` intentionally. Note that an upstream supervisor could still stall on the parent's own `stdout`.

## 11. Python `Popen.communicate`: `stdin`, `stdout`, and `stderr` in One Transaction

### 11.1. `communicate` Manages Input and Both Output Pipes

~~~python
import subprocess
import sys

child_code = (
    "import sys; "
    "data = sys.stdin.read(); "
    "sys.stderr.write('received\\n'); "
    "sys.stdout.write(data.upper())"
)

process = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

try:
    out, err = process.communicate(input="xin chao\n", timeout=5)
except subprocess.TimeoutExpired:
    process.kill()              # Kill only the lab-created child.
    out, err = process.communicate()
    raise

print("stdout:", out.strip())
print("stderr:", err.strip())
print("exit:", process.returncode)
~~~

Output:

~~~text
stdout: XIN CHAO
stderr: received
exit: 0
~~~

`communicate()` writes input, reads `stdout` and `stderr`, closes input at the right moment, and waits for process exit. Python documentation recommends it over calling `stdin.write()`, `stdout.read()`, and `stderr.read()` sequentially.

### 11.2. `TimeoutExpired` Does Not Mean the Child Was Killed

With `Popen.communicate(timeout=...)`, when time expires Python **does not kill the child automatically**. The caller must apply a `kill` or `terminate` policy and then call `communicate()` again to finish draining output and reaping the process. If the child spawned grandchildren, OS-appropriate process-group/job-object cancellation may be needed; never kill unrelated processes outside scope.

### 11.3. Do Not Use `communicate` for Multi-Request Protocols

`communicate(input=...)` is built to send input once and finish; do not use it for interactive prompt–response exchanges like a full-duplex socket. For interactive protocols, use an event loop/threads, explicit framing (newline/length/EOF), timeouts, and concurrent drains.

### 11.4. Do Not Write Huge `stdin` Before `communicate`

~~~python
# BAD PATTERN if input is large and child also writes output:
# process.stdin.write(huge_input)
# process.stdin.flush()
# out, err = process.communicate()
~~~

`write` can block before `communicate` gets a chance to drain output. For finite input, pass it directly via `communicate(input=payload)`.

### 11.5. Text Decoding and Binary Data

With `text=True` and `encoding="utf-8"`, Python decodes `stdout`/`stderr` bytes into strings. If the tool emits bytes in another code page, `UnicodeDecodeError` or corrupted text occurs. That is not a deadlock; when raw data is needed, stay in binary mode and decode per the tool's contract.

### 11.6. Merging Both Streams When Separation Is Unneeded

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c",
     "import sys; print('data'); print('warning', file=sys.stderr)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    timeout=5,
)
print(result.stdout)
~~~

Output becomes **one stream** combining data and diagnostics; exact order depends on child buffering/scheduling. `result.stderr` holds no useful separate data once merged.

### 11.7. Simply Close `stdin` on Time If the Child Awaits EOF

If a tool needs no input, `stdin=subprocess.DEVNULL` delivers EOF immediately. If it needs one-shot input, use `communicate(input=...)`; if it uses a long-lived request/response protocol, send and stop per protocol. Never send a newline to fake EOF when the tool reads until end-of-stream.

### 11.8. Large Binary Output and File Redirection

~~~python
import subprocess
import sys

# Example only inside a fresh lab directory where the target file does not exist.
# Never run against critical paths.
with open("lab_stdout.bin", "xb") as output_file:
    result = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.stdout.buffer.write(b'example-data')"],
        stdout=output_file,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        timeout=5,
        check=False,
    )
~~~

`"xb"` creates a new file in exclusive binary mode, avoiding accidental overwrites. For large outputs, direct redirection keeps everything out of RAM. In real code, also enforce quotas/disk-full handling and log retention; `stdout` is not piped into Python variables, so no unread capture pipe is left behind.

## 12. Node.js `child_process`: `spawn` and Two Readable Streams

### 12.1. `spawn` Creates Streams, Yet Consumers Must Be Registered

`child_process.spawn()` returns a `ChildProcess`. Depending on `stdio`, `stdout`/`stderr` can be Node readable streams backed by pipes. Without consumers on `child.stdout` or `child.stderr`, the child process can block on writes.

~~~javascript
const { spawn } = require("node:child_process");

const source = [
  "process.stdout.write('out\\n');",
  "process.stderr.write('err\\n');"
].join("");

const child = spawn(process.execPath, ["-e", source], {
  stdio: ["ignore", "pipe", "pipe"],
  shell: false
});

child.stdout.on("data", chunk => {
  process.stdout.write("stdout-bytes=" + chunk.length + "\n");
});
child.stderr.on("data", chunk => {
  process.stdout.write("stderr-bytes=" + chunk.length + "\n");
});
child.on("error", err => {
  process.stderr.write("spawn failed: " + err.message + "\n");
});
child.on("close", (code, signal) => {
  process.stdout.write("exit-code=" + code + ", signal=" + signal + "\n");
});
~~~

One `data` event can contain part of a write or multiple child writes. **Chunk boundaries are not message boundaries**; never assume each event equals one line. When decoding UTF-8 across chunks, use a streaming decoder so multibyte characters split across chunks stay intact.

### 12.2. `close` and `exit` Are Not Identical

Node's `exit` event indicates the process ended; `close` fires after associated stdio streams close. Use `close` when you need stream lifecycles finished; if spawning fails, `error` may fire followed by `close`. Promise wrappers must guard against resolving/rejecting twice.

### 12.3. No Capture Needed: `inherit`

~~~javascript
const { spawn } = require("node:child_process");
const child = spawn(process.execPath, ["-e", "console.log('hello')"], {
  stdio: "inherit",
  shell: false
});
~~~

`stdio: "inherit"` wires output to the parent. If the parent itself writes to an unread CI pipe, backpressure simply moves **one layer up**.

### 12.4. `exec`, `execFile`, and `maxBuffer`

Callback-mode `child_process.exec()` or `execFile()` normally **buffers output in memory**. `maxBuffer` sets a ceiling, killing the child with an error if exceeded. For continuous/large output, use `spawn` and streaming consumers.

`exec()` also runs through a shell, risking command injection with untrusted input. When shell syntax is unnecessary, use `spawn(executable, args, {shell: false})` with separate `argv`.

### 12.5. Downstream Backpressure

If a `data` listener writes to a slow logger/network sink, Node's internal queues can grow without bound. Use `stream.pipeline()` or `pause()`, `resume()`, and `drain` per stream contracts. Do not trade pipe deadlock for memory exhaustion.

### 12.6. Ending `stdin` per Protocol

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(process.execPath, [
  "-e",
  "process.stdin.on('data', c => process.stdout.write(c));"
], { stdio: ["pipe", "pipe", "pipe"] });

child.stdout.on("data", chunk => process.stdout.write(chunk));
child.stderr.on("data", chunk => process.stderr.write(chunk));
child.stdin.end("hello\n");  // Send input then EOF.
~~~

Readers are attached before the parent sends input. For large input, `child.stdin.write()` can return `false`: wait for `drain` or use `pipeline` rather than writing in a loop ignoring backpressure.

### 12.7. Child Buffering Is Separate

If the child uses line/block buffering, Node cannot force the child to flush just by attaching `data` listeners. Some programs expose unbuffered options (like Python `-u`), yet those **do not replace draining pipes**.

## 13. .NET `Process`: Redirect Both Streams and Read Asynchronously

### 13.1. Bad Pattern in C#

~~~csharp
// BAD PATTERN when child writes large output.
using var process = new System.Diagnostics.Process();
process.StartInfo.FileName = "some-command";
process.StartInfo.UseShellExecute = false;
process.StartInfo.RedirectStandardOutput = true;
process.StartInfo.RedirectStandardError = true;

process.Start();
process.WaitForExit();  // Child can block on a full pipe.
string stdout = process.StandardOutput.ReadToEnd();
string stderr = process.StandardError.ReadToEnd();
~~~

.NET documentation explicitly warns about the relationship between redirected streams, `ReadToEnd()`, and `WaitForExit()`. Never make the child wait for pipe space while the parent waits for the child.

### 13.2. .NET 6+ Pattern: Reading Both Streams While the Child Runs

~~~csharp
using System;
using System.Diagnostics;
using System.Threading.Tasks;

var startInfo = new ProcessStartInfo
{
    FileName = "dotnet",
    UseShellExecute = false,
    RedirectStandardInput = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    CreateNoWindow = true
};
startInfo.ArgumentList.Add("--info");

using var process = new Process { StartInfo = startInfo };
if (!process.Start()) throw new InvalidOperationException("Start failed");

Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = process.StandardError.ReadToEndAsync();

await process.WaitForExitAsync();

string stdout = await stdoutTask;
string stderr = await stderrTask;
Console.WriteLine($"exit={process.ExitCode}");
Console.WriteLine($"stdout-chars={stdout.Length}");
Console.WriteLine($"stderr-chars={stderr.Length}");
~~~

Both `ReadToEndAsync()` calls start **before** `WaitForExitAsync()`, so `stdout` and `stderr` drain concurrently. This example requires the .NET SDK/runtime providing `dotnet --info` and modifies no data.

**Limitation:** `ReadToEndAsync()` still retains all output in strings. `WaitForExitAsync()` above also has no timeout; production code needs timeouts/cancellation, memory bounds, and child termination policies.

### 13.3. Reading Both Streams Without Awaiting Readers Is Incomplete

If the parent does not `await` the reader tasks, it can miss reader exceptions or return before output finishes processing. Usually you must complete **both readers** and check process status before declaring success.

### 13.4. Line-Oriented Pattern: `BeginOutputReadLine` / `BeginErrorReadLine`

In .NET Framework and modern .NET, you can attach `OutputDataReceived` and `ErrorDataReceived` handlers and call `BeginOutputReadLine()` and `BeginErrorReadLine()` before `WaitForExit()`. Callbacks must be thread-safe and never block long.

This is a **line-based** solution, unsuitable for binary output, extremely long single lines, or protocols without newlines. Choose byte-oriented stream readers when exact data preservation is needed.

### 13.5. `UseShellExecute` Must Be `false`

To redirect `stdout`/`stderr` via `ProcessStartInfo`, set `UseShellExecute = false`. Enabling `UseShellExecute` alongside redirection triggers a configuration error right at start—**different from a pipe deadlock**.

### 13.6. Timeouts in .NET 6+

~~~csharp
using System;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;

using var process = new Process();
process.StartInfo = new ProcessStartInfo("dotnet")
{
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
process.StartInfo.ArgumentList.Add("--info");

process.Start();
Task<string> stdoutTask = process.StandardOutput.ReadToEndAsync();
Task<string> stderrTask = process.StandardError.ReadToEndAsync();

using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
try
{
    await process.WaitForExitAsync(cts.Token);
}
catch (OperationCanceledException) when (cts.IsCancellationRequested)
{
    if (!process.HasExited)
        process.Kill(entireProcessTree: true);
    await process.WaitForExitAsync();
    throw new TimeoutException("Child did not finish in time");
}
finally
{
    // If the process exits normally, reader tasks still must be awaited.
    // Production code needs error/descendant/stream-closing handling.
}
string output = await stdoutTask;
string errors = await stderrTask;
Console.WriteLine(process.ExitCode);
~~~

This is a **policy example**, not a complete library. Canceling the wait **does not** guarantee the child is killed. `Kill(entireProcessTree: true)` should only be used on **processes owned by the application**; descendant state, permissions, and stream handles still need target-OS verification. If another process holds the pipe writer open, reading to EOF may need separate reader deadlines/stream cancellation.

### 13.7. Do Not Let Logging Callbacks Slow Readers Far Behind the Child

If an `OutputDataReceived` callback performs synchronous network logging or waits on a lock held by the thread calling `WaitForExit()`, you can create **a new application-level circular wait**. Keep callbacks fast; offload logs to a bounded queue/consumer with explicit backpressure.

## 14. Shell Pipelines and Redirection: Resolvable at Launch Time

### 14.1. Shell Pipelines Normally Run Components Concurrently

In a POSIX shell:

~~~sh
printf '%s\n' 'one' 'two' 'three' | wc -l
~~~

The shell sets up pipes and runs producer/consumer so bytes flow from producer `stdout` to consumer `stdin`. While the consumer reads continuously, the producer may pause on slow consumption yet still makes progress. Still, the script must manage **pipeline exit status**, per-command `stderr`, and reader termination.

### 14.2. Use `/dev/null` When Output Is Definitely Unneeded

~~~sh
# Command example with tiny output only; touches no real data.
printf '%s\n' 'hello' > /dev/null
~~~

For a shell-launched child where **output does not need to be captured**, redirecting `stdout`/`stderr` to `/dev/null` on Unix or `NUL` in CMD avoids creating capture pipes needing readers in some invocation paths, at the cost of losing diagnostics; do not overuse it when debugging failures.

### 14.3. POSIX Redirection Is Order-Sensitive

~~~sh
# Syntax examples only; do not run over existing log files.
# command >run.log 2>&1
# command 2>&1 >run.log
~~~

The two lines **differ**:

- `>run.log 2>&1`: `stdout` redirects to the file first, then `stderr` duplicates `stdout`'s target.
- `2>&1 >run.log`: `stderr` copies `stdout`'s destination **before** `stdout` moves to the file; `stderr` may stay on the terminal/parent `stdout`.

Never point logs to paths that could overwrite important data. When capturing both streams separately, pick fresh paths, verify permissions/quotas, and redirect.

### 14.4. `tee` Is Not Immune to Backpressure

~~~sh
printf 'line1\nline2\n' | tee /dev/null | wc -l
~~~

`tee` reads input and writes to all its sinks. If one sink of `tee` (file, `stdout` pipe, network writer) is slow or blocked, the entire pipeline can slow/block. It does not magically create an infinite consumer keeping pace with any producer.

### 14.5. Early Consumer Exit and `SIGPIPE`

~~~sh
# Illustrative only; do not run unbounded producers without guards:
# yes data | head -n 1
~~~

When the reader closes a pipe early, a producer continuing to write can receive `SIGPIPE`/`EPIPE` on Unix instead of hanging forever. Hence a pipeline can finish with the producer returning an error code due to the closed pipe. Do not automatically treat "nonzero exit = corrupted data" when partial consumption is intentional; read the command contract and `pipefail` policy if using Bash.

### 14.6. Command Substitution Has Its Own Limits

~~~sh
result=$(printf '%s\n' 'hello')
printf 'captured=<%s>\n' "$result"
~~~

`$(command)` captures output into a shell variable; the shell consumes the pipe while running, yet large data can be **held in RAM**, command substitution **strips trailing newlines**, and shell variables cannot hold NULs as binary containers. Never use it to capture binary or unbounded data.

### 14.7. PowerShell: Object Pipelines and Native Streams

PowerShell pipelines between cmdlets normally pass **objects** per the engine, yet calling native programs still involves OS handles/pipes, encoding, and redirection. Simply writing:

~~~powershell
# Depends on tool and PowerShell version:
# & $tool @arguments | Out-Null
~~~

does not guarantee `stderr` is consumed or all errors handled properly. Capture `$LASTEXITCODE` immediately after the native tool and understand `$PSNativeCommandUseErrorActionPreference` in PowerShell 7 if enabled. When .NET/Java/Python/Node apps spawn a PowerShell child, the exact same pipe principles apply.

## 15. Buffers in Kernel, Runtime, and Logging: Multiple Bottlenecks

### 15.1. Two Buffers Can Coexist

~~~text
Application code -> C stdio/Python/Java buffer -> kernel pipe -> parent reader
                   ^                            ^
                   |                            |
              May not be flushed           May be full
~~~

If the parent sees no output from the child, distinguish:

1. Child **has not written** data yet.
2. Child wrote to **user-space buffer** but hasn't flushed.
3. Child is **blocked in `write`** because the kernel pipe is full.
4. Parent is draining, yet the **downstream consumer** is slow.
5. Child wrote to **`stderr`** while parent only reads `stdout`.

### 15.2. `isatty` Changes Program Behavior

Many programs use line buffering when writing to a TTY and block buffering when `stdout` is redirected to a pipe. Interactively, logs appear line by line; under a parent subprocess, logs may appear in blocks or only at exit.

Never try to fix a deadlock just by adding `flush()` in the child: flushing moves bytes into the pipe **sooner**, yet if the pipe is full and nobody reads, `flush()` itself becomes where the child blocks.

### 15.3. PTY Differs from `PIPE`

A pseudo-terminal (PTY) carries terminal semantics: line discipline, signals, echo, control-character processing, and window dimensions. Some apps require a TTY to enter interactive mode. A PTY **is not** a universal fix for deadlocks; it still must be read and flow-controlled, and can introduce ANSI progress/escape codes.

### 15.4. Logging Queues Can Also Cause Circular Waits

Scenario:
- Reader thread gets `stderr` and calls a synchronous logger.
- Logger acquires a lock or waits on the main thread.
- Main thread is waiting for the child to exit.
- Child writes `stderr`, filling the pipe because the reader is blocked on the logger.

**Reading `stdout`/`stderr` concurrently is not enough** if the downstream consumer blocks inside a wait cycle. Every sink must enforce backpressure/cancellation without holding shared locks too long.

## 16. Proper Lifetime: Start, Read, Close `stdin`, Await, Cleanup

### 16.1. Resilient Steps

~~~text
CONFIGURE
  - separate executable + argv
  - per-child cwd, env
  - stdout/stderr/stdin policy
       |
       v
START CHILD
       |
       v
START READERS (stdout/stderr)
       |
       v
FEED STDIN (if needed) + SIGNAL EOF WHEN DONE
       |
       v
WAIT WITH DEADLINE and cancellation
       |
       v
DRAIN READERS TO EOF (with deadline)
       |
       v
INSPECT EXIT CODE + OUTPUT CONTRACT
       |
       v
CLOSE HANDLES / FREE RESOURCES
~~~

This sequence can use an event loop or asynchronous tasks rather than threads, as long as **reading happens while the child can still write**, and after the child exits you still **await reader completion**.

### 16.2. Three Distinct Termination Outcomes

| Status | Meaning | Required Action |
|---|---|---|
| Child exit 0 | Direct program returned code 0 | Still verify output/application postconditions. |
| Child exit nonzero | Child reported nonzero status | Interpret per tool contract; retain bounded diagnostics. |
| Timeout/cancellation | Did not finish within deadline | Cancel/reap child, clean up readers, report distinct failure state. |

`exit=0` does not prove `stdout` **parsed cleanly**, output was not truncated, or result files were written properly; system success requires both **exit status and output validation**.

### 16.3. Reaping and Zombie Processes on Unix

After a child exits, the parent normally must call `wait()/waitpid()` or an equivalent process API to reap its status. On Unix, failing to reap leaves zombie entries; on Windows, close process/thread handles via runtime APIs. Never confuse **process exited** with **all resource handles closed**.

### 16.4. Process Trees and Descendants

Calling `kill()` on a direct child does not guarantee all grandchildren stop. A descendant still holding `stdout`/`stderr` write handles can prevent the parent reader from seeing EOF. Consider process groups/sessions (Unix) or job objects/process-tree handling (Windows), scoping stop actions strictly to **processes belonging to the application's workflow**.

### 16.5. Never Wait Unboundedly in Request-Handling Servers

A user request should never tie up a thread/worker forever just because an external tool hangs. Enforce appropriate time budgets, concurrency limits on child processes, resource quotas, cancellation on client disconnect, and observability across `start → drain → wait → cleanup`.

## 17. Timeouts, Cancellation, and Cleanup: Avoiding Half-Baked "Anti-Hang" Fixes

### 17.1. Distinguish Necessary Deadlines

A native-command workflow has multiple stages:

| Stage | Why It Can Stall | Deadline to Consider |
|---|---|---|
| Start process | OS, antivirus, network/container/launcher | Launch timeout/cancellation where API supports. |
| Write `stdin` | Child not reading, huge input | Write deadline and producer cancellation. |
| Read `stdout`/`stderr` | No EOF, slow logger, writer held open | Reader deadline; handle cancellation/closing. |
| Wait child | Child hung internally, network, full pipe | Process execution timeout. |
| Reap after kill | Descendants/OS not yet cleaned | Cleanup deadline and report remaining resources. |

A successful `waitFor(timeout)` only proves **the direct child exited**. A reader task waiting for EOF can still stall if another process holds the write end. A timeout **not applied across all stages** does not guarantee the request finishes on budget.

### 17.2. Timeouts Must Yield Explicit Application States

On expiration, distinguish:
- `TimedOut`: process did not complete within deadline.
- `Cancelled`: caller explicitly canceled.
- `ExitedNonzero`: process finished and reported failure.
- `OutputLimitExceeded`: data exceeded configured quota.
- `SpawnFailed`: invalid executable/permissions/working directory.

Never collapse all of these into a vague "command failed" message dropping the cause. Also avoid logging raw command lines containing tokens or user data.

### 17.3. Graceful Termination Before Forced Kill Where Appropriate

Some tools support cooperative shutdown via `stdin` EOF, signals, or protocols. You can:
1. Stop accepting new input.
2. Send stop request / close `stdin`.
3. Continue draining output for a short grace period.
4. Terminate the workflow's process/process tree if still running.
5. Reap, close handles, and report timeout/failure.

**There is no universal cross-OS signal:** `SIGTERM`/`SIGKILL` (Unix), `TerminateProcess` (Windows), and runtime APIs differ. Never issue kill commands against PIDs outside the test workflow.

### 17.4. Timeouts Do Not Prevent Memory Leaks or Disk Exhaustion

If the parent buffers output into an unbounded string, a child can trigger OOM **before** the deadline. If output is redirected to an uncapped file, it can fill the disk. Enforce **time limits, output limits, and resource quotas together**.

### 17.5. Never Block the Event Loop or UI Thread

In Node.js, UI frameworks, and async servers, calling synchronous blocking APIs on the event loop can freeze the very callbacks meant to drain output. In .NET, deadlocks occur when a thread blocks on `Task.Result` inside a synchronization context needed by the continuation. Use proper async patterns and never hold locks while awaiting children.

## 18. Managing Data Volume: Draining Does Not Mean Capturing Everything

### 18.1. Four Output Collection Policies

| Policy | How It Works | When to Use |
|---|---|---|
| **Capture bounded** | Retain at most N bytes; error/stop if exceeded. | Small results requiring parsing. |
| **Spill to file** | Stream chunks to a new file under quota. | Large logs needing forensics. |
| **Stream parse** | Process each record/chunk incrementally. | Large data, ETL/CLI streaming. |
| **Discard/inherit** | Parent does not retain results. | Only exit status needed or external console/log sink used. |

Retaining **the first N bytes** while draining and discarding the rest avoids pipe deadlock, yet **truncates the data**. Flag truncation explicitly and never parse truncated output as complete. If output is a monolithic JSON payload, truncation breaks it; **cancel the child or spill to a file** per contract.

### 18.2. Cap by Bytes, Not Naive "Line Counts"

A stream without newlines can span gigabytes; calling `ReadLine()` or buffering "one line" can force the app to allocate a massive string. For untrusted output, enforce a **byte cap** and use streaming parsers with bounded record lengths.

### 18.3. UTF-8 Data Can Split Across Chunks

A `read()` returning a byte array is not guaranteed to end on a UTF-8 code-point boundary. Decoding each chunk independently can produce spurious replacement characters `�`. Use stateful streaming decoders across chunks (Python incremental decoder, Node `StringDecoder`, .NET `Decoder`, Java `CharsetDecoder`).

### 18.4. Binary Data Must Not Pass Through Text APIs

If a tool emits PNGs, archives, protobufs, encrypted bytes, or streams with NULs, `text=True`/`ReadLine`/`StreamReader` can corrupt data or throw encoding errors. Use byte streams to keep bytes intact and decode only streams specified as text by the protocol.

### 18.5. Retain Diagnostics Without Leaking Secrets

When a command fails, the head/tail few hundred lines of `stderr` help diagnose it. Yet output can contain tokens, private file paths, command-line args, or sensitive data. Logs should:
- Cap size, line count, and retention time.
- Redact sensitive data before sharing.
- Record exit codes/statuses/timeouts and filtered diagnostics.
- Avoid printing the full environment or raw command line by default.

### 18.6. Separating `stdout` and `stderr` Preserves Semantics

If `stdout` is JSON and `stderr` is diagnostics, merging them creates a stream that **is no longer valid JSON**. In such cases, drain concurrently while **keeping the two channels separate**. Merge only when content has no conflicting protocol and losing channel provenance is acceptable.

## 19. Quoting, Security, and External Command Contracts

### 19.1. Pass `argv` as a List

APIs like `subprocess.run([exe, arg1, arg2])`, `new ProcessBuilder(exe, arg1, arg2)`, `spawn(exe, args)`, and `ProcessStartInfo.ArgumentList` separate **the executable name** from **each argument**. Avoid concatenating untrusted input into a shell command string for `sh -c`, `cmd /c`, or PowerShell `Invoke-Expression`.

### 19.2. Specify Working Directory and Environment Explicitly

A command may work in a terminal yet fail in a service because:
- `PATH` picks a different tool or misses the executable.
- `cwd`/working directory differs, breaking relative file paths.
- Child encoding/locale differs.
- Runner/service restricts or overrides environment variables.
- Child `stdin` is inherited from an unexpected source.

These factors can make the child **wait for input** or flood `stderr` with errors, indirectly filling pipes. When debugging, inspect the environment and command resolution of **the actual process**, not just the developer's terminal.

### 19.3. Never Use `shell=True` Just to Avoid Deadlocks

`shell=True` (Python) or `exec()` (Node) does not drain output for you; it adds an intermediate shell process and complicates escaping, signal handling, and process trees. Use a shell only when genuine pipeline/redirection syntax is required and inputs are controlled.

### 19.4. Never Treat "Didn't Hang" as "Succeeded"

A program can finish and exit `0` while producing invalid-schema output, truncated lines, or critical `stderr` warnings. Completion contracts should check:
1. No timeout/cancel/spawn failure.
2. Direct child and readers finished cleanly.
3. Exit code interpreted per tool.
4. Output data complete and well-formatted.
5. Desired files/side effects actually exist if required by workflow.

### 19.5. Do Not Automatically Retry Every Failed Command

If a command writes databases, transfers funds, uploads files, or mutates external state, a timeout **does not prove the command failed to complete its side effect**. Before retrying, verify idempotency and target system state. Never retry solely because "no `stdout` arrived" when pipes or networks are slow.

### 19.6. Use Dummy Data for Testing

The labs below spawn **short-lived child processes**, emit dummy repeated characters, apply timeouts, and count bytes. They run no destructive system commands, touch no real data files, and kill no processes outside lab scope.

## 20. Lab 1 (Python): Producing Output Exceeding Multiple Pipe Buffers and Draining Safely

**Goal:** Prove a parent can receive `stdout`/`stderr` far larger than a few lines **without hanging**, thanks to `communicate`. The lab uses only standard Python, spawns a child of itself, and writes no files.

### 20.1. Python 3 Code

~~~python
import subprocess
import sys

child_code = (
    "import sys\n"
    "sys.stdout.buffer.write(b'A' * 262144)\n"
    "sys.stdout.buffer.flush()\n"
    "sys.stderr.buffer.write(b'B' * 262144)\n"
    "sys.stderr.buffer.flush()\n"
)

child = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    stdout, stderr = child.communicate(timeout=10)
except subprocess.TimeoutExpired:
    child.kill()
    stdout, stderr = child.communicate()
    raise RuntimeError("lab child timed out")

print("stdout-bytes:", len(stdout))
print("stderr-bytes:", len(stderr))
print("exit:", child.returncode)
~~~

Expected output:

~~~text
stdout-bytes: 262144
stderr-bytes: 262144
exit: 0
~~~

In heavily constrained environments, processes may take longer or hit resource policies; check timeout/exit and do not scale data upward arbitrarily.

### 20.2. Analysis

1. Child produces 256 KiB on `stdout`, then 256 KiB on `stderr`.
2. Parent reads output exclusively via `communicate()`, never calling `wait()` beforehand.
3. Python services both `stdout` and `stderr` while the child writes, consuming both streams without classic circular wait.
4. `len(stdout)` and `len(stderr)` check actual **byte counts**, rather than trusting terminal display.
5. Timeout and `kill()` touch only the lab's child process.

**Limitation:** The example holds 512 KiB total output in RAM, suitable for demonstration. Never replace `262144` with gigabytes while still using `communicate()` or RAM will exhaust.

### 20.3. Thought Exercises (Do Not Run Unbounded Hanging Variants)

1. **Change to `stderr=subprocess.DEVNULL`.** Does the parent still receive 262,144 bytes from `stderr`? **No**; `stderr` is discarded.
2. **Change to `stderr=subprocess.STDOUT`.** What does captured `stdout` contain? **Both A and B**, merged per API behavior.
3. **Call `wait()` before `communicate()`.** Why is that unsafe? **The child can block when a pipe fills before exiting**.
4. **Read `stdout` to EOF and then read `stderr`.** Is it guaranteed not to hang? **No**, because `stderr` can fill first.
5. **Use `text=True`.** Is `len(stdout)` still a byte count? **No**, it is the decoded character count; distinguish them for non-ASCII data.

## 21. Lab 2 (Python): `stdin` Needs EOF, Parent Must Drain `stdout`

**Goal:** Verify a child process reads all input and returns results only after **EOF**; `communicate(input=...)` completes the write/read/close cycle properly. No network calls.

### 21.1. Code to Run

~~~python
import subprocess
import sys

child_code = (
    "import sys\n"
    "payload = sys.stdin.buffer.read()\n"
    "sys.stderr.write('input complete\\n')\n"
    "sys.stdout.write(str(len(payload)) + '\\n')\n"
)

child = subprocess.Popen(
    [sys.executable, "-c", child_code],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

payload = b"ABCD" * 100000

try:
    out, err = child.communicate(input=payload, timeout=10)
except subprocess.TimeoutExpired:
    child.kill()
    out, err = child.communicate()
    raise RuntimeError("lab child timed out")

print("received:", out.decode("ascii").strip())
print("status:", err.decode("ascii").strip())
print("exit:", child.returncode)
~~~

Expected output:

~~~text
received: 400000
status: input complete
exit: 0
~~~

### 21.2. Why Does This Lab Not Deadlock?

- Input is 400,000 bytes, potentially exceeding `stdin` pipe capacity in many environments.
- The child calls `read()` until EOF, so it must be notified no more bytes are coming.
- `communicate(input=payload)` feeds input and closes `stdin` at the right time.
- Concurrently, the parent collects `stdout`/`stderr` while the child runs.
- After exit, `communicate` returns outputs and `returncode` supplies exit status.

### 21.3. Changes to Avoid

Never reproduce an unbounded hang such as:

~~~python
# READ ONLY, DO NOT RUN:
# child.stdin.write(huge_input)   # May block.
# child.wait()                    # Never closes stdin for EOF.
# print(child.stdout.read())      # Never gets to read output.
~~~

Do not think adding `sleep(1)` between steps fixes this; this is a **stream synchronization and lifecycle** issue, not sleep timing.

### 21.4. Exercises

1. **Why can a newline not substitute for EOF here?** Because `sys.stdin.buffer.read()` waits for end-of-stream, not a single line.
2. **If the child does not read `stdin`, what can huge input cause?** The parent hits backpressure or blocks writing.
3. **If the parent's `stdout` reader does not run concurrently, where can the child block?** On `write`/`flush` to `stdout`.
4. **If the child returns code 7 after writing valid output, what happens?** I/O completes, yet **exit status is still 7**; the caller must obey the contract.

## 22. Lab 3 (Node.js): Streaming Counters, Deadlines, and `close` Event

**Goal:** Consume both streams, count bytes, and enforce a timeout so nothing hangs forever—without buffering full output in strings.

### 22.1. Node.js Code

~~~javascript
const { spawn } = require("node:child_process");

const source = [
  "process.stdout.write('X'.repeat(200000));",
  "process.stderr.write('Y'.repeat(200000));"
].join("");

const child = spawn(process.execPath, ["-e", source], {
  stdio: ["ignore", "pipe", "pipe"],
  shell: false
});

let stdoutBytes = 0;
let stderrBytes = 0;
let timedOut = false;

child.stdout.on("data", chunk => {
  stdoutBytes += chunk.length;
});
child.stderr.on("data", chunk => {
  stderrBytes += chunk.length;
});

const deadline = setTimeout(() => {
  timedOut = true;
  child.kill();             // Signals only the lab-spawned child.
}, 10000);

child.on("error", error => {
  process.stderr.write("spawn error: " + error.message + "\n");
});

child.on("close", (code, signal) => {
  clearTimeout(deadline);
  console.log("stdout-bytes:", stdoutBytes);
  console.log("stderr-bytes:", stderrBytes);
  console.log("exit:", code);
  console.log("timed-out:", timedOut);
  if (signal) console.log("signal:", signal);
});
~~~

In a normal Node environment with enough time, output is:

~~~text
stdout-bytes: 200000
stderr-bytes: 200000
exit: 0
timed-out: false
~~~

There is no guarantee on how many bytes each `data` event carries; the final total is what matters. If the runtime cannot find the executable, `error` also fires, so log it for diagnostics.

### 22.2. Why Not Concatenate Chunks with `+=`?

The lab only adds `chunk.length`—a byte count—so parent memory does not grow with output. Writing `text += chunk.toString()` for unbounded output still frees the pipe yet fills RAM; real apps must use output caps/streaming parsers.

### 22.3. Comprehension Checks

1. What risk arises if you omit `child.stderr.on("data", ...)`? **The `stderr` pipe has no consumer and can fill up**.
2. Can you use `stdio: "inherit"` and still read `child.stdout`? **Not via that pipe-capture model**.
3. Why use `close` to finalize results? It fires once associated stdio streams have closed.
4. If the child needs input, what must be added? Configure `stdin` as `pipe`, write with backpressure, and close `stdin` when done.
5. On deadline expiry, does `child.kill()` guarantee the entire process tree stopped? **No**, a process-tree policy is needed if the child spawns descendants.

## 23. Common Bugs When Calling Child Applications

### 23.1. "Hangs Only in CI, Runs Fine in My Terminal"

**Possible cause:** CI captures `stdout`/`stderr` via pipes, whereas an interactive terminal lets the child write straight to a TTY. Once verbose output grows large enough, the pipe fills. **Fix:** Inspect CI process stdio configuration; read both streams concurrently or redirect to a controlled sink.

### 23.2. "Java `waitFor()` Never Returns Yet the Process Still Exists"

**Possible cause:** The child is blocked inside `write` to `stdout`/`stderr`, or waiting on `stdin`/locks/network. **Fix:** Check readers and stream states; do not merely extend the timeout.

### 23.3. "Already Reading `stdout`, Still Hanging"

**Cause:** `stderr` isn't being drained; the child is blocked writing `stderr`. **Fix:** Drain **both** streams concurrently, merge intentionally, or redirect `stderr`.

### 23.4. "Reading `stderr` First Didn't Fix It Either"

**Cause:** `stdout` filled up instead; swapping sequential read order cannot break a circular wait. **Fix:** Read in parallel.

### 23.5. "`ReadToEnd` Waits Forever Despite Several Lines Already Printed"

**Cause:** `ReadToEnd()` waits for EOF, not just initial data. **Fix:** Check writer lifecycles and read the remaining stream.

### 23.6. "Child Produces Zero Output and Keeps Waiting"

**Possible cause:** The program is waiting on `stdin`/EOF or buffering output, not necessarily a full pipe. **Fix:** Check input protocol and close `stdin` properly; distinguish user-space buffering.

### 23.7. "Increasing Pipe Size Made the Bug Rarer"

**Cause:** Only raised the output threshold needed to fill the pipe. **Fix:** Drain streams instead of relying on pipe capacity.

### 23.8. "Adding `sleep` Stopped the Hang on My Machine"

**Cause:** Timing shift masked a race/deadlock. **Fix:** Fix I/O ordering with concurrent producer/consumer design and deadlines.

### 23.9. "Python `Popen.wait()` Never Returns with `stdout=PIPE`"

**Cause:** Output grew large while the parent did not drain. **Fix:** Use `subprocess.run` or `Popen.communicate` with timeouts for bounded outputs.

### 23.10. "Python `communicate` Avoided the Hang, Yet Parent Ran Out of RAM"

**Cause:** `communicate()` buffers all captured output. **Fix:** Redirect output safely to a new file or use a byte-capped streaming parser.

### 23.11. "Writing Large `stdin` Blocks Before Reading Starts"

**Cause:** Child is writing `stdout` while parent writes `stdin`; both pipes can fill. **Fix:** Feed and drain concurrently, or use `communicate(input=...)` for finite transactions.

### 23.12. "Sent a Newline Yet Child Still Waits"

**Cause:** Child reads until EOF, not a single line. **Fix:** Close the `stdin` write end when input completes, or use protocol framing.

### 23.13. "Closed `stdin` Yet Child Still Doesn't Exit"

**Possible cause:** Child is waiting on network/locks or blocked writing `stdout`/`stderr`, or uses another protocol. **Fix:** Inspect all streams, state, and timeouts.

### 23.14. "Node `spawn()` Runs, `stdout` Emits `data`, Yet `close` Never Arrives"

**Possible cause:** `stderr` isn't consumed, child is blocked, or a descendant holds pipe handles open. **Fix:** Drain `stderr` too and check process tree/EOF.

### 23.15. "Node `exec()` Throws `maxBuffer` Exceeded"

**Cause:** Output buffered in RAM exceeded `maxBuffer`. **Fix:** Switch to `spawn()` with bounded streaming for large outputs.

### 23.16. "A Node `data` Event Contains Two Lines or Half a Line"

**Cause:** OS streams deliver byte chunks without preserving app boundaries. **Fix:** Use a bounded stateful line parser or length-prefixed framing.

### 23.17. "Decoding Each Chunk as UTF-8 Corrupted Vietnamese Diacritics"

**Cause:** Multibyte sequences can split across read boundaries. **Fix:** Use an incremental/streaming decoder instead of decoding each chunk standalone.

### 23.18. "Process Reported `exit` Yet Output Still Arrived"

**Cause:** Final bytes were still in flight through streams/readers; `exit` differs from `close`. **Fix:** Wait for drain completion and stream `close` before finalizing results.

### 23.19. "Merging `stderr` into `stdout` Broke JSON Parsing"

**Cause:** JSON payload and diagnostics mixed. **Fix:** Keep `stdout` and `stderr` **separate** while reading them in parallel.

### 23.20. "I Need Exact Interleaved Timestamps Across Both Streams"

**Cause:** Separate capture does not preserve a unified total order. **Fix:** Have the tool emit timestamped/sequenced logs or merge at the writer layer if contract allows.

### 23.21. "Redirected Output to File and Filled the Disk"

**Cause:** Eliminated pipe deadlock yet introduced resource exhaustion. **Fix:** Disk quotas, rotation, retention, and output caps.

### 23.22. "`ReadLineAsync` Hung on an Extremely Long Line Without Newlines"

**Cause:** Line parsers buffer until newline/EOF. **Fix:** Bound record/byte lengths or parse in chunks.

### 23.23. "Timeout Exited the Wait Yet Child Process Kept Running"

**Cause:** Canceling the wait is not canceling the process. **Fix:** Terminate/kill per policy, reap the child, and close streams.

### 23.24. "Killed Child Yet Reader Still Waits for EOF"

**Possible cause:** A grandchild or another handle still holds the pipe write end open. **Fix:** Check descendants, handle inheritance, and enforce reader deadlines.

### 23.25. "High-Concurrency Service Spawned Too Many Gobbler Threads"

**Cause:** Two reader threads × concurrent children exceeded limits. **Fix:** Bound concurrency, use executors, or switch to bounded async I/O.

### 23.26. "Gobblers Were Running Yet It Still Hung"

**Possible cause:** Downstream logger/queue blocked the gobbler, or a reader errored and stopped draining. **Fix:** Bounded queues, non-blocking logging policies, and monitoring reader failures.

### 23.27. "Used `inheritIO` Yet Supervisor Still Hung"

**Cause:** Parent/supervisor's own `stdout` is an unread pipe. **Fix:** Trace I/O **across all layers**, not just within the current process.

### 23.28. "App Treated Any `stderr` Text as Failure"

**Cause:** Many tools write progress/warnings to `stderr` and exit `0`. **Fix:** Separate data, diagnostics, and exit code per tool contract.

### 23.29. "App Checked Only Exit Code `0`, Ignoring Truncated Output"

**Cause:** Exit code does not validate captured output completeness. **Fix:** Track output-limit status, schema/length validation, and postconditions.

### 23.30. "Hit Command Injection After Enabling `shell=True` for Convenience"

**Cause:** Command string with user input was re-parsed by a shell. **Fix:** Pass executable and `argv` array with `shell=False`/`UseShellExecute=false` when no shell is needed.

### 23.31. "Command Execution Error Masked by UTF-8 Decode Exception"

**Cause:** Tool bytes did not match the parent's chosen encoding. **Fix:** Capture raw bytes and decode per protocol or handle strict decode failures explicitly.

### 23.32. "No Errors in Logs Yet Main Process Never Exits"

**Possible cause:** Child/descendants hold handles, parent awaits readers, or requests stall in logger/network. **Fix:** Inspect process/handle state, thread dumps, and I/O deadlines.

### 23.33. "Had a Timeout, So I Tested with a 10 GB Payload"

**Cause:** Timeouts do not protect against memory/disk exhaustion happening before the deadline. **Fix:** Test with moderate payloads, separate quotas, and avoid unbounded-output processes.

### 23.34. "Task Exceptions Lost Using Fire-and-Forget Readers"

**Cause:** Parent awaited child without awaiting reader tasks. **Fix:** Observe completion and exceptions of **every** reader before reporting success.

### 23.35. "Command Reads `stdin` and Writes `stdout` While Parent Operates Sequentially"

**Cause:** Duplex protocols need concurrent input/output progress. **Fix:** Separate producer/consumers or use `communicate` for finite transactions.

## 24. Self-Check Questions

1. Why do `stdout`/`stderr` normally go through pipes instead of appearing directly on a terminal when called by an app?
2. Does a kernel pipe buffer have infinite capacity?
3. When a pipe is full, what does a blocking `write()` usually wait for?
4. Why can `waitFor()` before `read(stdout)` create a circular wait?
5. Does every `waitFor()` before reading output definitely deadlock?
6. Why does increasing pipe capacity only mask the bug without fixing the design?
7. Is reading `stdout` to EOF before reading `stderr` safe?
8. Why is reading `stderr` first also unsafe?
9. What does `ReadToEnd()` wait for before returning?
10. Why can a parent writing large `stdin` block waiting on a child writing `stdout`?
11. Does sending a newline always substitute for EOF?
12. When should the parent close the child's `stdin` write end?
13. Distinguish a kernel pipe buffer from a child's `stdio` buffer.
14. Why can Python/C output redirected to a pipe appear slower than on a TTY?
15. Does adding `flush()` in the child fix a parent that isn't draining the pipe?
16. What does `inheritIO()` mean in Java?
17. What trade-off does `ProcessBuilder.Redirect.DISCARD` make?
18. Why does `redirectErrorStream(true)` reduce the number of streams to read?
19. Why can merging `stderr` into `stdout` break JSON output?
20. In Java, should the two gobbler/readers start before or after `waitFor()`?
21. Why can a reader's `Future.get()` still block after the child exits?
22. Is Python `Popen.wait()` safe when `stdout=PIPE` and the parent does not read?
23. What deadlock does Python `subprocess.run(capture_output=True)` avoid?
24. Why is `capture_output=True` unsuitable for unbounded output?
25. Which streams does `Popen.communicate(input=...)` manage?
26. When `Popen.communicate(timeout=...)` expires, does Python kill the child automatically?
27. Why must you call `communicate()` again after killing the child on timeout?
28. Which listeners does Node `spawn()` with `stdio: ["ignore","pipe","pipe"]` need?
29. Does one `data` event in Node correspond to one child write or one line?
30. Are Node's `exit` and `close` events completely synonymous?
31. What risk does Node `exec()` carry for very large output?
32. Why must both `ReadToEndAsync()` calls start before waiting in .NET?
33. What value should `UseShellExecute` have when redirecting `stdout`/`stderr` via `ProcessStartInfo`?
34. When is `ReadLineAsync()` unsuitable for output?
35. Does a timeout automatically release child processes, descendants, and file handles?
36. When a parent only wants to keep up to N bytes of output, can it unconditionally stop reading the rest?
37. Why can decoding each UTF-8 chunk independently corrupt characters?
38. Why does exit code `0` not prove `stdout` is complete or schema-valid?
39. Must a child returning `stderr` text and exit `0` always be treated as failed?
40. What minimum conditions must be verified before reporting a child-invocation job succeeded?

## 25. Suggested Answers

1. Because the parent chose to capture/redirect standard streams; output is not routed to a terminal when `stdout`/`stderr` connect to pipes.
2. No, capacity is finite and depends on OS/runtime/configuration.
3. A reader must consume bytes to free space, or the write is interrupted/errors per API.
4. Parent waits for child exit; child waits for parent to read output to free pipe space; circular wait closes.
5. No; small outputs may not fill the pipe. It is a size/timing-dependent bug.
6. If a producer emits more than the new threshold, the circular wait reappears.
7. No; `stderr` may fill while the child has not closed `stdout`.
8. `stdout` may be the full channel if `stderr` is read first.
9. EOF—when no writer holds the stream open and all buffered bytes have been read.
10. Child stops reading `stdin` because it blocks writing `stdout`; parent writes `stdin` until full.
11. No; programs reading until EOF need `stdin` write end closed or an equivalent end-of-input mechanism.
12. Once all input per protocol is sent, to tell the child no further data remains.
13. Kernel buffer holds bytes between processes; child's `stdio`/user-space buffer may still be unflushed.
14. Some runtimes switch buffering when `isatty` is false; output flushes only per block, explicit flush, or exit.
15. No; flushing pushes bytes into the pipe, which still blocks if the parent isn't draining.
16. Connects the child's standard streams to the parent's streams without creating capture pipes Java code must drain.
17. Drops output, losing diagnostics/results if the application actually needs them.
18. Merges both channels into one output reader, at the cost of losing source distinction.
19. Diagnostics can mix into the parseable payload, leaving `stdout` no longer pure JSON.
20. Before `waitFor()`, right after `start()`; readers must be running while the child writes.
21. A descendant or another handle still holds the write end open so the reader sees no EOF, or the reader/logger is blocked.
22. Unsafe for sufficiently large output; use `communicate` or appropriate redirection.
23. Avoids blocking on unread `stdout`/`stderr` pipes by draining while the child runs.
24. Output accumulates in RAM, risking OOM.
25. Feeds `stdin` input, collects `stdout`, collects `stderr`, closes input appropriately, and waits on the child.
26. Not in `Popen.communicate`; caller must kill/reap the child.
27. To reap the process, consume remaining output, and close out the lifecycle cleanly.
28. Readers for both `stdout` and `stderr`, plus `error`/`close` handling.
29. No; stream chunks do not align with messages or lines.
30. No; `close` reflects that associated stdio streams have closed.
31. Callback buffers can exceed `maxBuffer` or consume lots of RAM; `exec` also invokes a shell.
32. So both pipes are drained while the child writes, avoiding sequential wait.
33. `false`.
34. When output is binary, lacks newlines, has huge lines, or uses other framing.
35. No; termination/reaping/closing/cancellation must be implemented explicitly with bounds.
36. No. Stopping reads can stall the child; either keep draining and discarding excess bytes or stop the child in a controlled way.
37. A UTF-8 code point can straddle two chunks; independent decoders emit replacements/errors.
38. The parent may have truncated output or misparsed it even though the process exited `0`.
39. No; many tools emit warnings/progress on `stderr`. Check the tool contract and exit status.
40. Verify spawn succeeded; no timeout/cancel; child and readers completed; valid exit status; output complete/well-formatted; side effects/postconditions met; no quota/security violations.

## 26. Safe External-Command Invocation Design Checklist

| Question Before Running a Child Process | Practical Rule |
|---|---|
| **Do you genuinely need to capture `stdout`?** | If not, inherit/redirect/discard per contract; never create an unread `PIPE`. |
| **Could output exceed a few KiB?** | Assume **yes** unless contractually guaranteed; design streaming/quotas. |
| **Could `stderr` emit heavy output?** | Yes. Read **concurrently** with `stdout`, or redirect/merge intentionally. |
| **Calling `wait` before draining?** | No. Start readers before waiting for child exit. |
| **Reading two streams sequentially?** | No, when both use pipes and output is not strictly bounded. |
| **Could `ReadToEnd` wait long for EOF?** | Yes; manage writer handles and the process tree. |
| **Does parent need to write `stdin`?** | Run producer concurrently with readers; respect backpressure. |
| **Does child need EOF to compute results?** | Close `stdin` after sending all input. |
| **Is input framed by newline or length?** | Follow the real protocol; never substitute newlines for EOF. |
| **Is output text or binary?** | Choose byte streams/encodings and parsers properly. |
| **Is output JSON/structured data?** | Keep `stderr` separate so `stdout` is not corrupted. |
| **Holding full output in memory?** | Set byte caps/streaming; never capture unboundedly. |
| **Logging over slow network/queue?** | Bounded queue, backpressure, cancellation. |
| **Need `stdout`/`stderr` ordering?** | Design timestamps/protocol or merge intentionally; two pipes lack guaranteed total order. |
| **Using Java `ProcessBuilder`?** | Inherit/redirect or drain both streams while child runs. |
| **Using Python `subprocess`?** | `run`/`communicate` for finite commands; streaming for large outputs. |
| **Using Node `spawn`?** | Read both `child.stdout` and `child.stderr`; handle `error`, `close`. |
| **Using .NET `Process`?** | `UseShellExecute=false`, read both streams async before waiting. |
| **Deadline for the child?** | Yes; distinguish timeout/cancellation/nonzero exit. |
| **Separate deadline for readers?** | Yes, if descendants can hold pipe writers. |
| **Does timeout kill the process?** | Not if it only cancels waiting; implement scoped stop/kill/reap. |
| **Possible inherited handles/descendants?** | Possibly; watch EOF and process-group/job-object policies. |
| **Exit code checked?** | Yes, per program contract. |
| **Output schema/completeness checked?** | Validate beyond exit code. |
| **Shell command string with user input?** | Avoid; pass executable/`argv` array. |
| **Working directory, `PATH`, locale explicit?** | Verify against the real running process and environment. |
| **Redirecting to files?** | Use permitted paths, avoid accidental overwrites, quotas/rotation. |
| **Sensitive info in output?** | Never dump raw logs; cap and redact. |
| **Retrying after timeout?** | Only if idempotent and postconditions are verified. |
| **Can the lab hang forever?** | No; use deadlines, dummy data, and touch only self-created children. |

### 26.1. Quick Selection Table by Language

| Runtime | Finite Output Needing Capture | Large / Streaming Output | Output Unneeded |
|---|---|---|---|
| Java | `redirectErrorStream(true)` + drain, or two readers | Two bounded stream consumers, or file redirect | `inheritIO()`, `Redirect.DISCARD` if suitable |
| Python | `subprocess.run(capture_output=True, timeout=...)` | `Popen` + readers/`asyncio`/file handles, bounded | `DEVNULL` or inherit |
| Node.js | `execFile` with finite `maxBuffer` | `spawn` + streams/`pipeline` | `stdio: "ignore"` / `"inherit"` |
| .NET | Two parallel `ReadToEndAsync()` for small output | Bounded chunked async readers | Omit redirection if inheriting |

No single API guarantees **safety against infinite data, hung processes, descendants, OOM, disk full, and security** on its own. Every workflow must enforce appropriate limits.

### 26.2. Pseudocode for Reliable Command Invocation

~~~text
function runCommand(executable, args, input?, deadline, maxOutputBytes):
    validateExecutableAndArguments()
    child = startWithExplicitStdioPolicy(executable, args)
    stdoutConsumer = startDrain(child.stdout, maxOutputBytes)
    stderrConsumer = startDrain(child.stderr, maxOutputBytes)
    stdinProducer = startFeedAndClose(child.stdin, input)
    try:
        await childExitAndReadersWithDeadline()
        if outputLimitExceeded: fail("too much output")
        if child.exitStatus is unacceptable: fail("command failed")
        if output is incomplete/invalid: fail("bad result")
        return parsedResult
    catch timeout/cancellation/error:
        stopOwnedChildProcessAndDescendantsAsAuthorized()
        finishOrCancelReadersAndProducer()
        recordSafeDiagnostics()
        raise appropriate failure
    finally:
        closeAllOwnedHandles()
~~~

This is **pseudocode** illustrating contracts, not a snippet to paste into Bash/PowerShell. It emphasizes that **feed, drain, and wait** must coordinate rather than executing blocking calls in arbitrary sequential order.

## 27. References

The official sources below help verify behavior for specific OS/runtime versions:

- [Linux man-pages — pipe(7)](https://man7.org/linux/man-pages/man7/pipe.7.html): pipe capacity, blocking/non-blocking behavior, EOF, `SIGPIPE`/`EPIPE`, and Linux specifics.
- [POSIX Shell Command Language — Redirection](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/V3_chap02.html#tag_18_07): how redirection and file descriptors apply.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `Popen.wait()` deadlock warning, `communicate()`, `run()`, timeouts, `DEVNULL`, and `STDOUT`.
- [Java SE — Process](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html): `waitFor()`, `getInputStream()`, `getErrorStream()`, `getOutputStream()`, and `destroyForcibly()`.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `inheritIO()`, `Redirect`, and `redirectErrorStream`.
- [Node.js — Child process](https://nodejs.org/api/child_process.html): `spawn`, `exec`, `execFile`, `stdio`, `maxBuffer`, and `close`/`exit` lifecycles.
- [Node.js — Stream](https://nodejs.org/api/stream.html): backpressure, `pipeline`, writable `drain`, readable streams.
- [Microsoft Learn — ProcessStartInfo.RedirectStandardOutput](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.redirectstandardoutput): deadlock notes when reading output and waiting on processes.
- [Microsoft Learn — Process.StandardError](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.standarderror): reading `stderr` and warnings on sequential output handling.
- [Microsoft Learn — Process.WaitForExitAsync](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.process.waitforexitasync): async waiting/cancellation per .NET version.
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection): PowerShell stream redirection and native command output.

**Applicability:** OSes and Java/Python/Node/.NET versions differ in APIs, buffering, and process-tree handling. Do not extrapolate a single Linux pipe capacity number to every OS. API documentation does not replace empirical measurement against the real process and deployment environment.

## 28. Summary

An application can invoke a completely valid external program and still **hang forever** if it creates `stdout=PIPE`/`stderr=PIPE` and waits for exit without reading. Because pipes have finite capacity, once the child writes enough bytes, write calls can block. If the parent waits for child exit, reads `stdout` to EOF before `stderr`, or writes `stdin` while the child stops reading, the system can enter a **circular wait with zero progress**.

**Core solution:** Decide the **stdio policy right at launch**; if creating capture pipes, **drain `stdout` and `stderr` while the child runs**, while feeding/closing `stdin` per protocol. Only then finalize waiting, read results, check exit status, and verify postconditions.

Java offers `ProcessBuilder.inheritIO`, redirection, and concurrent readers; Python offers `subprocess.run`/`Popen.communicate`; Node.js offers `spawn` and stream listeners; .NET offers redirected streams and asynchronous readers. Every approach still requires timeouts, output caps, cancellation, cleanup, process-tree handling, and security policies in production.

**Final takeaway:** **Never wait for a process to exit while holding an unread output pipe. Never read two output pipes sequentially if either can fill. Never write all of `stdin` before starting to read output when the protocol lets the child write back.** Structuring invocations as **feed + drain + await + validate + cleanup** is the foundation for integrating CLIs into applications safely and verifiably.
