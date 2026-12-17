# Buffering, Slow Readers, and Broken Pipes

A pipeline like `producer | consumer` looks like a stream of data flowing straight from one command to another. In reality, data passes through **buffers**, the writer and reader can run at different speeds, and the reader can **close the pipe before the writer finishes**. Consequently, three very different phenomena are easily confused: **delayed output due to buffering**, **writer pausing due to a slow reader**, and **writer failing because no reader remains**.

For example, `yes | head -n 1` normally prints just one line and stops quickly. However, `yes` may be terminated by the **SIGPIPE** signal on Unix because `head` took enough data and closed the read end. With `pipefail` enabled, the entire pipeline's status can be **non-zero**, even though the user saw the exact single line expected. Conversely, a `grep` in the middle of a pipeline can make data appear slowly because it **holds results inside its own buffer**, even when the downstream reader is not slow at all.

In the **Pipelines and Command Chaining** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains the path of data, blocking conditions, pipe closure, and exit-code control. The goal is to master shells, I/O streams, quoting, processes, Bash, and PowerShell to write automation scripts that are **testable, do not hide errors, and do not depend on guesses about program speed**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **application buffers** (user-space buffering) from the **OS kernel pipe buffer**.
- Explain why a **slow consumer** makes the producer wait when the pipe buffer fills (*backpressure*).
- Distinguish a **temporarily empty pipe** from **EOF** when all write ends have closed.
- Distinguish a **slowly reading consumer** from a **consumer closing its read end**, which leads to `SIGPIPE` or `EPIPE` on the producer side.
- Inspect the exit code of each Bash command via `PIPESTATUS` and understand the impact of `pipefail`, `&&`, `||`, and `set -e`.
- Choose ways to reduce latency via `fflush`, `stdbuf`, or program flags **when actually supported**.
- Identify hangs caused by keeping write ends open, failing to read stdout/stderr concurrently, or waiting on a process that cannot finish yet.
- Distinguish Bash/CMD byte/process pipelines from PowerShell **object pipelines**; understand the limits of those comparisons.

## 2. A Pipeline Is Not a "Sequential Command Chain"

In Bash/POSIX `sh`:

```bash
printf 'b\na\nc\n' | sort
```

The shell connects the **stdout** of the left command to the **stdin** of the right command via a pipe and launches the components per the shell's implementation. `sort` reads the lines, sorts them, and prints the result; the two pipeline components **can overlap in execution time** rather than waiting for the left command to exit before starting the right one.

```text
                  Process / command A
                  stdout (fd 1)
                        │ write()
                        ▼
             ┌─────────────────────┐
             │ Pipe in kernel      │
             │ Bounded buffer      │
             └─────────────────────┘
                        │ read()
                        ▼
                  Process / command B
                  stdin (fd 0)
```

**Important characteristics:**

1. A typical pipe transfers an **ordered byte stream**, not "each write call is an independent record".
2. A pipe has **finite capacity**; the exact size depends on the OS, configuration, and API—never hardcode a number.
3. `read`/`write` can return **fewer bytes than requested**; programs must handle this properly.
4. Calling `printf`, `write`, `read`, or printing to the terminal does not mean all data has reached the final consumer.
5. In `A | B | C`, each link between two components can have its own **buffer and close state**.

A pipeline also has each program's **stderr** stream. In Bash, `|` by default connects the left side's **stdout** and **does not automatically connect stderr**; stderr can still go to the terminal or be redirected separately.

## 3. Two Buffer Layers Easily Confused

When a program uses a standard I/O library such as stdio, the path can have **two buffering layers**:

```text
  Writing program                                   Reading program
┌────────────────────┐                           ┌────────────────────┐
│ Data processing    │                           │ Data processing    │
│                    │                           │                    │
│ User-space buffer  │                           │ User-space buffer  │
│ (if library uses)  │                           │ (if library uses)  │
└─────────┬──────────┘                           └──────────▲─────────┘
          │ write()                                         │ read()
          ▼                                                 │
     ┌──────────────────── Kernel pipe buffer ──────────────┘
     │          has finite capacity
     └───────────────────────────────────────────────────────
```

| Layer | Who manages it? | When is data forwarded? |
| --- | --- | --- |
| **Application/library buffer** | Code or runtime (C stdio, Python, Java, etc.) | When full, on explicit flush, normal exit, or library rules |
| **Kernel pipe buffer** | Operating system | When reader calls `read` and data exists; when full, writer may block |
| **Consumer or display-layer buffer** | Receiving program and UI system | When consumer processes/flushes/formats data; can add further delay |

**Example:** the producer `printf`s data into its application buffer without flushing. The kernel **has no bytes yet** to deliver to the consumer; `read` in the consumer blocks. Increasing the kernel pipe size will not fix that cause.

Conversely, the producer may have `write()`n successfully to the pipe, while the consumer is busy processing line by line and reading slowly. Once the pipe fills, the producer **cannot write infinitely** without experiencing backpressure.

### 3.1. Buffering does not mean "network lag"

Even on a single machine with no network, a pipeline can still display late because an application library buffers stdout. When run directly on a terminal, a command may output line by line; when the same command sits in a pipeline, it may emit in chunks.

This is the difference between **stdout going to a terminal** and **stdout going to a pipe/file**. No proxy, HTTP, socket, or network is needed to see this behavior.

### 3.2. Never assume one `write()` matches one `read()`

Suppose A writes:

```text
alpha\n
beta\n
```

The consumer may read both lines in one call, half a line on the first read, or varying chunks depending on read size, buffer state, and scheduling. When processing **lines**, the consumer must scan for newline characters and reassemble fragments; when processing **binary records**, explicit framing must be defined.

A pipe does not promise "each line is one message" simply because the producer used `printf '%s\n'`.

## 4. Slow Readers: How Does Backpressure Work?

Suppose program A writes faster than program B reads:

```text
Time 1: [A writes]     >>> PIPE: [..........] >>> [B reads slowly]
Time 2: [A writes]     >>> PIPE: [########..] >>> [B reads slowly]
Time 3: [A waits]          PIPE: [##########] >>> [B still reads]
Time 4: [A writes on]      PIPE: [######....] >>> [B freed space]
```

With a **blocking** pipe (standard for typical CLIs), when the buffer is full, the write call can **block** until B reads some data or another condition occurs such as the read end closing. Consequently, the amount of unread data in the pipe does not grow without bound.

This mechanism is called **backpressure**: the receiver's pace pushes back on the sender. Backpressure does not by itself prove a program has a bug.

### 4.1. A finite Bash example that creates no files

```bash
# Example prints only 5 lines; consumer intentionally processes slowly.
producer() {
  local n
  for n in 1 2 3 4 5; do
    printf 'item-%s\n' "$n"
  done
}

slow_consumer() {
  local line
  while IFS= read -r line; do
    printf 'Received: <%s>\n' "$line"
    sleep 0.3
  done
}

producer | slow_consumer
```

This runs in **Bash** using `sleep`. With only five lines, the data volume is tiny so the pipe probably never fills; this demonstrates a **slow consumer**, not proof that the producer blocked on a full pipe. With larger streams, the producer can block when unconsumed data exceeds pipe capacity.

Do not treat the runtime of these five lines as a real performance benchmark. Speed depends on CPU, I/O, the application, and how the consumer reads.

### 4.2. A slow reader vs. a stopped reader

| State | Read end still open? | What does producer typically see? |
| --- | --- | --- |
| Fast consumer | Yes | Continues writing per system capacity |
| Slow consumer | Yes | Buffer may fill and producer **blocks** |
| Consumer temporarily not reading | Yes | Producer may block; does not automatically get `SIGPIPE` |
| Consumer closed **all** read ends | No | Next write may hit `SIGPIPE` or `EPIPE` on Unix |

**An open read end** is the deciding factor: a sleeping or computing consumer that still holds the read FD open will not make the kernel report "no readers left" just because it has not called `read` yet.

### 4.3. Backpressure bounds resource consumption; it does not make apps faster

When B is slow due to queries, computation, or disk writes, A may be forced to run at B's pace. Inserting a `cat` process in between does not remove the bottleneck; it can even add another data-copying step.

To optimize, determine whether **the consumer is processing slowly**, **the producer is delaying flushes**, or **the kernel pipe is full**. Three distinct problems require three distinct solutions.

## 5. Why Does Program Stdout Sometimes Not Appear Immediately?

Many C stdio libraries use these buffering modes:

| Mode | Meaning | Where commonly seen |
| --- | --- | --- |
| **Unbuffered** | Sends data through the library immediately on write | Some diagnostic streams, per runtime choice |
| **Line-buffered** | Flushes buffered data on newline | Some stdout streams connected to a terminal |
| **Fully/block-buffered** | Accumulates data until buffer is full or flushed | Many stdout streams connected to pipes/files |

This is **runtime/library behavior**, not a rule Bash forces onto every program. Programs written in Go, Rust, Java, Python, or calling OS APIs directly can behave differently.

Flow illustration:

```text
Run directly:  app -> terminal
  app may flush on newline => lines appear early

In a pipe:     app | filter
  app may batch many lines => filter receives in bursts
```

Even when the producer terminates every line with `\n`, **a newline does not guarantee immediate bytes at the reader** if the producer's buffer does not auto-flush on newline.

### 5.1. Identifying application-layer buffering

When a stream "arrives late", ask:

1. Is the producer **actually generating data** steadily, or computing everything and emitting a big batch at the end?
2. Does the producer **flush stdout**?
3. Does the producer switch buffering modes when stdout is not a terminal?
4. Is an intermediate step like `grep`, `awk`, formatter, or logger **buffering output**?
5. Is the consumer reading slowly or **waiting for enough records** before printing?

`sort` is an example of a command that usually must **collect and process enough data** before producing full sorted results. If `sort` has not printed anything yet, the cause is not necessarily a stdout buffering bug; it may simply be the logic waiting for EOF to sort.

### 5.2. Flushing is the writer's responsibility

In programs you develop, if real-time progress updates are needed, call your runtime's flush API where appropriate. **Flushing at the producer** is different from trying to force a consumer to print early before it has received any bytes.

For external tools, check for flags **supported by the tool itself** rather than assuming every program obeys the same environment variable or flag.

## 6. `stdbuf`, Line Buffering, and Their Limitations

On Linux systems with **GNU coreutils**, `stdbuf` can adjust buffering for certain programs using a compatible stdio library:

```bash
# View help only if the tool exists.
command -v stdbuf
stdbuf --help
```

An illustrative idea:

```bash
# If grep supports --line-buffered (typically GNU grep):
some_producer | grep --line-buffered 'ERROR' | some_consumer
```

`some_producer` and `some_consumer` are placeholder names. `grep --line-buffered` tells `grep` to flush stdout more frequently per line; this is a **feature of certain grep implementations**, not a mandatory POSIX flag.

Using `stdbuf`:

```bash
# GNU stdbuf: -oL sets stdout to line-buffered when compatible.
some_producer | stdbuf -oL grep 'ERROR' | some_consumer
```

**Limitations you must know:**

- `stdbuf` is **not available on all macOS, Windows, BusyBox, or minimal containers**.
- It is mainly useful for programs using **C stdio** in a way `stdbuf`'s mechanism can intercept.
- If a program manages its own buffer, uses custom I/O APIs, or bypasses stdio, `stdbuf` may **have no effect**.
- Changing buffering for **one stage** does not fix delays in another stage or logic waiting for EOF.
- Line buffering typically depends on **newlines**. Data without newlines can remain buffered.

For Python apps (if Python is installed), `python -u` or `PYTHONUNBUFFERED` can be used, but that mechanism is **Python-specific** and does not apply automatically to Bash or other external programs. This lesson does not require installing or running Python to understand the mechanism.

### 6.1. Why not use a pseudo-terminal for every pipeline?

Some tools change buffering when they detect stdout is a **TTY**. Forcing execution under a pseudo-terminal can make data appear sooner, yet it can also alter **display formatting, color codes, signals, echo, newlines**, and interactive behavior. Therefore, pseudo-terminals are not the default fix for machine-data pipelines.

For structured data, prefer explicit flush configuration or clean protocols from the emitting program.

## 7. An Empty Pipe Is Not Necessarily EOF

A consumer calls `read()` when the pipe currently has no bytes:

- If **at least one write end is still open**, `read()` on a blocking pipe normally **waits** until data arrives or state changes.
- If **all write ends are closed** and the buffer is empty, `read()` returns **`0` bytes**, signifying **EOF**.
- If buffered bytes remain in the pipe, the consumer can read those bytes **before** receiving EOF, even if all writers have closed.

```text
        Writer still open                   All writers closed
        ┌───────────────┐                   ┌───────────────┐
        │ empty pipe    │                   │ empty pipe    │
        └───────┬───────┘                   └───────┬───────┘
                │ read()                            │ read()
                ▼                                   ▼
         Waits for data                       EOF (0 bytes)
```

This is why a consumer "sitting idle" does not prove the pipeline is deadlocked. It may be **waiting for input** the producer has not emitted yet, or a duplicate write descriptor remains open so EOF is never signaled.

### 7.1. Why can leaving an extra write end open hang a program?

Suppose the main producer exited, yet a **child process still holds a copy of the pipe's write FD** open. The kernel still sees a live writer; the consumer waiting for EOF can **keep waiting** even though you think the data stream finished.

In code that spawns subprocesses or manually creates pipes, close **unused** pipe ends in every process. For ordinary shell pipelines, Bash handles most FD wiring and closing, though programs that fork/spawn children themselves can still leak open FDs unintentionally.

## 8. Reader Closed: `SIGPIPE` and `EPIPE` on Unix

Opposite to a slow consumer, a consumer may **intentionally exit early**, closing the pipe's read end before the producer finishes writing. Example:

```bash
yes sample | head -n 2
```

On Unix systems with `yes` and `head`, `yes` generates data continuously; `head -n 2` needs only **two lines** and exits. With no process holding the read end open, the producer's next write to the pipe can trigger:

- **`SIGPIPE` signal**: by default on Unix, terminates the writing process.
- If the signal is ignored or handled appropriately, the `write()` call can fail with **`EPIPE`** (*Broken pipe*).

```text
             yes sample       |        head -n 2
          writes continuously |        reads 2 lines
                              ▼
                         ┌────────┐
                         │  PIPE  │
                         └────────┘
                              │
                          head exits
                       (read end closed)
                              │
                              ▼
                yes writes on → SIGPIPE/EPIPE
```

This situation is **very different** from a full pipe caused by a slow consumer. A full pipe with **a reader present** makes the writer wait; **no reader remaining** is what causes broken-pipe errors when the writer keeps writing.

### 8.1. `head` stopping early does not always mean a broken pipeline

When you want only the first two lines, `head` is doing its job. The producer receiving `SIGPIPE` can be a **normal consequence of the consumer intentionally stopping reads**, not a data error.

Still, never assume **every `SIGPIPE` is harmless**. A consumer might close early due to a **real error** (cannot write file, malformed input, out of memory, killed); the producer would still receive `SIGPIPE`. Inspect **the status and stderr of both sides**, as well as the pipeline's goal.

### 8.2. Why do small samples sometimes not trigger `SIGPIPE`?

```bash
printf 'a\nb\nc\n' | head -n 1
```

This command normally prints `a`. Yet `printf` may **finish writing all data into the pipe buffer** before `head` closes the read end. In that case, the producer already succeeded and **does not receive `SIGPIPE`**.

Therefore, do not write tests expecting the producer to **always return `141`** simply because `head -n 1` follows it. Whether the signal occurs depends on write timing, data size, buffer size, and when the reader closes.

### 8.3. When output passes through multiple stages

```bash
some_producer | filter_one | head -n 1
```

`head` closes the read end of the pipe between `filter_one` and `head`. `filter_one` may hit `SIGPIPE` on its next write; consequently it stops reading the pipe between `some_producer` and `filter_one`, which can cause `some_producer` to **also** hit `SIGPIPE`.

Errors can **propagate backward up a pipeline**. When diagnosing, do not look solely at the last program's exit code.

## 9. Bash: Default Pipeline Exit Status

In Bash, when **`pipefail` is off**, the exit status of a normal pipeline is the status of the **last command** (excluding negation with `!`):

```bash
false | true
printf 'Pipeline status: %s\n' "$?"
```

Output:

```text
Pipeline status: 0
```

`false` failed (normally returning `1`) yet `true` is the last command and succeeded. Thus, **a `0` pipeline code does not prove every component succeeded**.

In `yes | head -n 2`, the default pipeline status is normally `head`'s code, so it can be `0` even if `yes` died from `SIGPIPE`.

### 9.1. Inspecting each stage with `PIPESTATUS`

Bash provides the special array **`PIPESTATUS`**, containing the exit status of each command in the most recently executed pipeline:

```bash
# Use a subshell so the example does not alter outer state.
(
  false | true

  # Capture immediately: the next command updates PIPESTATUS.
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Left command: %s; right command: %s\n' \
    "${statuses[0]}" "${statuses[1]}"
)
```

Result:

```text
Left command: 1; right command: 0
```

**Watch the ordering:** even a following `printf` or `echo` modifies `PIPESTATUS`. Save the **entire array in one assignment right after the pipeline** before doing anything else.

With three components:

```bash
(
  false | true | true
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Statuses: %s\n' "${statuses[*]}"
)
```

Normally prints `1 0 0`. Per-element statuses pinpoint **which command** failed rather than only knowing the last command succeeded.

### 9.2. `SIGPIPE` is commonly reported as `141` on Linux

In Bash/Linux, the status of **a process terminated by a signal** is commonly represented as `128 + signal number`. `SIGPIPE` usually has signal number `13`, yielding `141`.

```bash
(
  yes x | head -n 1
  statuses=( "${PIPESTATUS[@]}" )
  printf 'Producer and consumer statuses: %s\n' "${statuses[*]}"
)
```

You **may** see `141 0`, yet never assume it is fixed across every OS, shell, utility build, or schedule. A producer might handle `EPIPE` itself, print a message, or return a different error code. Check along with **error messages and application expectations**.

## 10. `pipefail`: When a Failure at One Stage Affects the Whole Pipeline

Bash supports the option:

```bash
set -o pipefail
```

When enabled, the pipeline status is the non-zero code of the **rightmost failing component**, or `0` if every component succeeds. It no longer takes just the last command's code by default.

Example **isolated in a subshell**:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'With pipefail, pipeline returns %s\n' "$status"
)
```

The result is `1`. Now consider an early-stopping consumer:

```bash
(
  set -o pipefail

  yes x | head -n 1
  status=$?

  printf 'Pipeline exit code: %s\n' "$status"
)
```

`head` may succeed while `yes` hits `SIGPIPE`, so the pipeline status **can be non-zero**. If a script enables `set -e` together with `pipefail`, such a pipeline can also cause the script to **exit early** unless placed inside a status-checking construct.

### 10.1. `pipefail` is not "the stricter, the better"

`pipefail` helps when every component is **expected to process all data** and an intermediate failure must fail the whole workflow, e.g.:

```bash
producer | transform | save_result
```

Yet if **a consumer is intentionally designed to read a little data and close the pipe**, a producer exit code from `SIGPIPE` can be a known side effect. Treating every non-zero code as a business failure will trigger unnecessary alerts or CI failures.

**Right approach:** decide whether the pipeline requires the producer to **finish everything**. For intentional early-stopping consumers, check why it stopped and inspect stage statuses, handling expected SIGPIPE **specifically** rather than unconditionally ignoring all errors.

### 10.2. Do not hide all errors with `|| true`

```bash
# EASILY HIDES REAL ERRORS:
some_producer | head -n 1 || true
```

This ignores severe failures in `some_producer`, `head`, or the environment. Even if `head` fails to launch, `|| true` makes the next branch treat it as success.

When workflows require reliable error monitoring, use **targeted checks on the consumer, producer, and known conditions**. Do not add `|| true` merely to make CI reports green.

## 11. Command Chaining: `&&`, `||`, `;` Depend on Pipeline Status

Bash chaining operators act on the **exit status of the command or pipeline on the left**:

| Syntax | Main rule |
| --- | --- |
| `A ; B` | Run B after A, regardless of whether A succeeds or fails |
| `A && B` | Run B **only if** A has a success status (`0`) |
| `A || B` | Run B **only if** A fails (non-zero status) |
| `A | B` | Connect A's stdout to B's stdin; overall status follows pipeline rules |

**Default example:**

```bash
false | true && printf 'Success branch ran\n'
```

Because the last command of the pipeline is `true`, the `&&` branch usually **runs**, even though the left command `false` failed.

**With `pipefail` example:**

```bash
(
  set -o pipefail
  false | true && printf 'Not printed\n'
  printf 'Following line still runs\n'
)
```

Because the pipeline fails under `pipefail`, the right side of `&&` is **skipped**. The subsequent `printf` still runs because it is a separate statement and `set -e` is not enabled here.

### 11.1. An early-closed pipeline can flip `&&`'s decision

```bash
(
  set -o pipefail
  yes sample | head -n 1 && printf 'Completed\n'
)
```

You may see one `sample` line yet **not see** `Completed` if `yes` hit `SIGPIPE` and `pipefail` returned non-zero. Under default mode without `pipefail`, the same statement can run the `&&` branch because `head` succeeded.

This shows that **chaining control state depends on the pipeline's error policy**, not just on whether data was displayed.

### 11.2. `set -e` does not replace error-handling design

In Bash, `set -e` (*errexit*) has many contextual exceptions, such as commands used in `if`/`while` conditions, `&&`/`||` lists, and pipeline components. Combining `set -e`, `pipefail`, functions, and subshells makes exact interpretation far subtler than "any non-zero stops the script".

For business error handling, write explicitly:

```bash
if some_command; then
  printf 'Success\n'
else
  status=$?
  printf 'Failed, code %s\n' "$status" >&2
fi
```

`some_command` is only an illustrative name. Do not write `if ! some_command; then status=$?` thinking `$?` holds the original code, because `!` inverts the status.

## 12. Producer Finishes and Consumer Awaits EOF

Consumers do not always read line by line and print right away. Some tools need to **know that no more data is coming**:

```bash
printf 'c\na\nb\n' | sort
```

`sort` usually waits until all input is read before emitting full sorted results. If the producer **keeps stdout open indefinitely**, the consumer can wait forever even after reading many lines.

Conceptual illustration:

```text
Producer finishes writing expected data
        │
        ├── yet keeps the pipe open
        ▼
Consumer needs EOF to finish processing
        │
        └── still waiting, no final output printed yet
```

The fix is not necessarily "speeding up buffers". You may need to **close the write end properly** or change the protocol so the consumer knows when a batch of data is complete.

### 12.1. `read` on a pipe does not know when data will arrive

```bash
printf 'one\ntwo\n' | while IFS= read -r line; do
  printf 'Read <%s>\n' "$line"
done
```

When the pipe has no data yet while a writer remains open, `read` waits. Once writers close and remaining data is read, `read` receives EOF and the loop ends.

For text streams, if the producer ends with a **final line lacking a newline**, a standard `while read` loop may skip the last line when `read` returns EOF status. When the final line must be preserved, use `|| [[ -n $line ]]` as a dedicated line-reading technique.

## 13. Multi-Stage Pipelines: Where Is Data Being Held?

Consider a pipeline:

```bash
producer | filter | formatter | consumer
```

Delay can occur at one or more stages:

```text
producer --[pipe A]--> filter --[pipe B]--> formatter --[pipe C]--> consumer
    │                    │                   │                   │
    └─ app buffer        └─ process/flush    └─ format/flush     └─ slow read
```

To locate the bottleneck:

1. Test the **producer independently** in a safe environment: is data generated at the expected pace?
2. Add stages **one at a time** to find which step introduces delay.
3. Check whether that stage **reads continuously**, **flushes stdout**, or **must wait for EOF**.
4. If the consumer is killed or stops early, check whether upstream stages receive `SIGPIPE` or report `Broken pipe`.
5. Inspect exit statuses and stderr of **all stages**, not just the final displayed output.

Do not log sensitive output lines when you only need latency diagnostics. Logging timestamps or record counts **without secret data** is often enough to spot which stage receives and emits data slowly.

## 14. When Both Stdout and Stderr Are Piped: Deadlock Risk

A common bug in process-orchestrating applications:

1. The parent app spawns a child process and **redirects both stdout and stderr** into two separate pipes.
2. The parent **reads only stdout** until completion, ignoring stderr.
3. The child writes lots of stderr; the stderr pipe fills so **the child blocks on `write()`**.
4. The child cannot continue writing/closing stdout; the parent keeps waiting for stdout or child exit.

```text
                ┌───────────────┐
                │ Child process │
                ├───────────────┤
stdout pipe ───►│               │──► Parent waiting for stdout/exit
stderr pipe ───►│ write blocked │    Parent not reading stderr
                └───────────────┘
                         ▲
                    stderr full
```

This can be a **read-order deadlock**, not just "the program is running slowly". It occurs in code using `subprocess`, `ProcessStartInfo`, process-spawning libraries, or CI environments depending on orchestration.

### 14.1. Proper handling

- **Read both stdout and stderr concurrently**, or use high-level APIs designed to drain both streams without blocking; consult the specific API documentation.
- If business rules allow, **merge** stderr and stdout into one stream, accepting the loss of error-source separation and exact cross-stream ordering.
- Avoid **waiting for process exit** before draining output if that stops the child from writing further.
- Do not leave extra pipe ends open after the relevant process completes.
- Add sensible timeouts for finite tasks and safe cancellation, remembering that timeouts **do not fix the root cause of a deadlock**.

In Bash, `producer 2>&1 | consumer` connects **both stdout and stderr** of the producer into the pipeline (because `2>&1` is on the producer), yet it also feeds error logs into data. Never merge blindly when the consumer requires strictly formatted input.

## 15. PowerShell: Object Pipelines Are Not Unix Pipes

In PowerShell, the syntax:

```powershell
1, 2, 3 | ForEach-Object {
    "Processed: $_"
}
```

passes **objects** through PowerShell's pipeline rather than merely placing native processes on a kernel byte-stream pipe.

### 15.1. Slow receivers in PowerShell pipelines

```powershell
1..5 | ForEach-Object {
    Start-Sleep -Milliseconds 300
    "Received item $_"
}
```

This is a finite example that writes no files. `ForEach-Object` processes each item slowly, so the total pipeline takes corresponding time. This slowness comes from **per-object processing**, not a full Windows kernel pipe buffer.

Some cmdlets like `Sort-Object` must **collect enough data to sort** before returning results; late output is intentional algorithm design, not unflushed stdout.

### 15.2. Early-stopping receivers in PowerShell

```powershell
1..10 | Select-Object -First 2
```

`Select-Object -First 2` needs only the first two items; the PowerShell engine can **stop requesting items from upstream stages** once the limit is reached. This behavior is not strictly identical to `head` closing a file descriptor in a native Unix pipeline.

Do not assume PowerShell will always yield `SIGPIPE`, `EPIPE`, or exit code `141` when a cmdlet stops early. If a stage is a **native program**, byte transfer, object conversion, and status depend on PowerShell version, OS, and native invocation behavior.

### 15.3. `$?`, `$LASTEXITCODE`, and the error stream

In PowerShell:

- `$?` represents the success status of the **most recently executed command or pipeline** per PowerShell rules.
- `$LASTEXITCODE` typically records the exit code of the **most recent native program** or relevant script, not a per-stage array like Bash `PIPESTATUS`.
- Cmdlets emit **non-terminating errors** on the error stream; pipeline and orchestration status must be interpreted according to PowerShell rather than directly applying Bash's `pipefail`.
- PowerShell 7 has `&&`/`||` chain operators; **Windows PowerShell 5.1 lacks that syntax**. In supporting versions, whether they run the right side depends on PowerShell's success state.

Explicit handling example:

```powershell
Get-Item -LiteralPath './file-khong-ton-tai.txt' -ErrorAction SilentlyContinue |
    Out-Null

# Careful: subsequent commands also overwrite $?; do not inspect too late.
```

With a native program, invoke it and check `$LASTEXITCODE` **immediately after the command** (before calling another native program), combined with error-stream handling as needed. When every step must succeed, write explicit step checks/conditions instead of assuming an object pipeline has Bash error semantics.

## 16. CMD/Windows: Pipes and Error Codes Are Not Unix `SIGPIPE`

CMD supports familiar symbols:

```bat
REM Simple pipeline example on Windows
echo one | findstr "one"

REM && runs the next command only if the previous succeeded per errorlevel
echo done && echo next
```

`|` connects data between the two sides (and may spawn sub command processors when handling internal commands). CMD also has `&`, `&&`, `||` to chain commands, yet status evaluation and variable/output scoping differ from Bash.

**Important notes:**

- CMD has no `set -o pipefail` option or Bash `PIPESTATUS` array.
- Pipe read/write errors in native Windows programs are reported via **Windows APIs/exit codes**, not the Unix `SIGPIPE = 13` model.
- On Windows, `echo`, `findstr`, `more`, and other tools have different newline/encoding rules from Unix utilities; do not judge display output to assume identical byte streams.
- When writing batch scripts, check `ERRORLEVEL` according to context and the actual program; never infer a producer's exit code from a pipeline solely via the tail command.

To pass binary or structured data between native processes, check the protocol of each program, shell, and runtime rather than relying on a simple syntactic translation from Bash to CMD.

## 17. Designing Predictable Pipelines

A pipeline is far more reliable if you answer five questions before putting it into CI or a service:

| Question | Design decision |
| --- | --- |
| **Must the writer emit all data?** | If yes, the consumer must read to completion or use a coordinated stop protocol |
| **Is the receiver allowed to stop early?** | If yes, document how `SIGPIPE`/`EPIPE` and exit codes are handled |
| **Is near-real-time output needed?** | Check flush/buffering at every stage, not just pipe buffer size |
| **Are both stdout and stderr present?** | Decide split/merge and ensure pipes are drained to avoid deadlock |
| **Which stage's error must fail the job?** | Use `pipefail`/individual checks where appropriate while accounting for valid early exits |

### 17.1. When a consumer intentionally wants a small slice

If a pipeline is designed to grab **the first line**, the consumer closing the pipe early is intentional. Do not design a job so **every SIGPIPE causes failure**, yet do not **ignore every error** either.

With finite input, if you want to avoid closing the pipe early and accept reading all data, one option is:

```bash
printf 'one\ntwo\nthree\n' | sed -n '1p'
```

`sed -n '1p'` here prints the first line **yet still reads until EOF** because there is no `q` command to quit early. It avoids the consumer intentionally closing the pipe after line one, yet is **unsuitable for infinite streams**: the consumer would wait forever for the pipeline to finish. This is a **trade-off** between full consumption and early exit, not a universally optimal trick.

### 17.2. When a pipeline must process all data

```bash
(
  set -o pipefail
  printf 'b\na\nc\n' | sort | grep 'a'
  status=$?
  printf 'Pipeline status: %s\n' "$status"
)
```

This pipeline is **finite** and typical commands read all input. With standard Unix tools, `pipefail` exposes errors in earlier stages rather than looking only at `grep`.

When redirecting output to files, test with separate sample files first, check permissions and exit codes, and avoid overwriting the input file itself.

### 17.3. When debugging, bound data and time

With a continuous data source, never run a pipeline directly if you **do not know how to stop it**. On a Unix terminal, `Ctrl+C` normally sends SIGINT to the foreground process group; programs may handle signals differently. If using `timeout` (commonly in GNU coreutils), verify the tool exists and understand which process or process group it targets.

In routine diagnostics, prefer a **finite source of a few lines** or synthetic data to verify pipeline behavior before trying real streams.

## 18. Quick Diagnostic Table

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| Many lines appear only when producer ends | Producer or filter is **block-buffered**, or tool needs EOF | Identify slow stage; check flush/line-buffering options and logic |
| Producer pauses occasionally while consumer runs | Slow consumer causes **pipe to fill** | Measure consumer speed, data volume, processing capacity; check backpressure |
| Consumer hangs though producer "finished" | A **pipe write end is still open** | Check child processes/FDs and proper closing times |
| `yes \| head` prints right output yet `pipefail` fails | Head stopped early; producer may receive `SIGPIPE` | Capture `PIPESTATUS`, verify consumer and business requirements |
| `Broken pipe` error on stderr | Reader closed while producer still wrote | Check why reader closed; handle valid early exit or reader error |
| Pipeline reports success though first stage failed | Bash defaults to last stage status | Use `PIPESTATUS`, consider `pipefail` |
| Pipeline fails with `head` though desired output arrived | `pipefail` saw expected `SIGPIPE` | Define explicit success policy; don't blindly add `|| true` |
| Changing `stdbuf` has no effect | Runtime buffers itself, skips stdio, or another stage is slow | Verify tool and program compatibility |
| Pipeline with `sort` emits nothing before source closes | `sort` needs complete input/EOF | Use finite input or choose a streaming algorithm |
| Subprocess-spawning app hangs | Parent didn't drain stderr, pipe filled; or waited on exit too early | Read stdout/stderr concurrently, close unused FDs |
| PowerShell `Select-Object -First` stops early | Engine optimizes object pipeline stop | Don't assume SIGPIPE 141; inspect stage types and version |
| Errors appear on terminal, missing in pipe | Pipe connects stdout by default; stderr goes elsewhere | Redirect stderr deliberately like `2>&1` per shell |

## 19. Practice Exercises with Solutions

### Exercise 1 — Identifying which buffer holds data

A producer generates one line per second, yet the consumer receives all lines only after 20 seconds when the producer exits. The consumer reads very fast.

**Question:** Can you conclude the kernel pipe filled because the consumer was slow?

**Answer:** No. A fast consumer receiving everything in one burst points to **buffering in the producer or an intermediate stage**, or logic that emits output only on exit. Inspect stdout destination, flushes, and whether a program awaits EOF before concluding.

### Exercise 2 — How does a slow reader affect the writer?

A producer generates data continuously; a consumer reads only a small amount each second yet **keeps the read end open**.

**Question:** Once the pipe fills, will the producer immediately receive `SIGPIPE` or normally wait?

**Answer:** With a standard blocking pipe, the producer **waits** until space opens or state changes. `SIGPIPE`/`EPIPE` is tied to **no read ends remaining**, not simply a slow consumer.

### Exercise 3 — When does a consumer see EOF?

The main producer closes its write end, yet a child process still keeps a **duplicate write end** open, even though it writes nothing.

**Question:** Is the consumer guaranteed to receive EOF?

**Answer:** No. While any writer remains open, the consumer can keep waiting for data. EOF arrives only when **all write ends** are closed and all buffered data has been read.

### Exercise 4 — Predicting default exit code

```bash
false | true
printf '%s\n' "$?"
```

**Answer:** Normally prints `0` in default Bash because `true` is the last stage. That **does not prove** `false` succeeded.

### Exercise 5 — Predicting `pipefail`'s effect

```bash
(
  set -o pipefail
  false | true
  printf '%s\n' "$?"
)
```

**Answer:** Prints `1`. `pipefail` picks the failing status of the rightmost stage with a non-zero code; here the failing stage is `false`.

### Exercise 6 — Is `yes | head` necessarily a business failure?

```bash
yes item | head -n 1
```

**Question:** If one `item` line appears yet the producer terminated due to SIGPIPE, should the pipeline always be considered failed?

**Answer:** Cannot decide from SIGPIPE alone. If the goal is **read one line and stop**, early read closure can be normal. Still, verify the consumer **succeeded intentionally** rather than closing due to an error, and define an appropriate exit-code policy.

### Exercise 7 — When must `PIPESTATUS` be read?

```bash
false | true
echo 'debugging'
printf '%s\n' "${PIPESTATUS[*]}"
```

**Question:** Why does the final output no longer accurately reflect the first pipeline?

**Answer:** `echo` is a new command and updated `PIPESTATUS`. Better:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf '%s\n' "${codes[*]}"
```

### Exercise 8 — Is delay from `sort` a buffering bug?

An unfinished stream is fed into `sort`, and you see no sorted output yet.

**Answer:** `sort` typically must read all input to establish total order across all data. This can be an **algorithmic requirement waiting for EOF**, not a buffering bug fixable with `stdbuf`.

### Exercise 9 — Two stdout/stderr pipes hanging a subprocess

A parent application reads only the child's stdout while the child writes heavy stderr and stalls.

**Question:** Is the better fix increasing pipe capacity or reading both streams?

**Answer:** **Reading both stdout and stderr concurrently**, using supporting APIs or safely coordinating streams, fixes the root cause. Increasing buffer size may only delay the hang.

### Exercise 10 — Does PowerShell behave like a Unix pipe by default?

```powershell
1..100 | Select-Object -First 1
```

**Question:** Can you conclude a Unix process received `SIGPIPE` and returned `141`?

**Answer:** No. This is a **PowerShell object pipeline**; `Select-Object` stopping upstream has its own mechanism. Do not mechanically apply Unix native-pipe SIGPIPE error models.

### Exercise 11 — Chaining commands using pipeline status

```bash
false | true && printf 'OK\n'
```

**Question:** Why can this print `OK`? What changes when `pipefail` is enabled?

**Answer:** By default Bash uses the last stage's status (`true` returns `0`), so the `&&` branch runs. With `pipefail`, the pipeline fails due to `false`, so the `&&` branch is skipped. The example highlights **chaining depends on status**, not merely printed output.

## 20. Key Takeaways

- **Pipes have finite buffers.** A slow reader can create *backpressure* making the writer pause; that does **not** mean the read end closed.
- **Application buffering differs from kernel pipe buffering.** Data may not have left the producer because the library hasn't flushed; `stdbuf`, line buffering, or flush APIs help only where supported by the program and environment.
- **EOF arrives only when all write ends have closed** and remaining data in the pipe has been read. While any writer remains open, the consumer can keep waiting even if no new data arrives.
- **`SIGPIPE`/`EPIPE` on Unix** occurs when a writer attempts to write with **no readers remaining**; `head` stopping early intentionally is common yet does not prove every broken-pipe error is harmless.
- **Bash defaults to the last stage's status**; `PIPESTATUS` exposes each stage, while `pipefail` can cause pipelines to report failure when the producer hits SIGPIPE. `&&`, `||`, and `set -e` follow that status determination.
- **PowerShell has object pipelines**, and CMD/Windows has its own process and error-code rules. Never assume `SIGPIPE = 141` for every pipeline on every system.
- **Safe stream design** requires knowing whether the consumer may stop early, properly draining/closing both stdout and stderr, and choosing an error policy matching business needs before placing pipelines in CI.
