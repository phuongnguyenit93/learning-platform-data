# Closing Descriptors and Resource Lifecycles

In the shell, `command > output.log` is often explained as "redirecting stdout to a file". Yet behind the `>` symbol lies a deeper concern: the operating system and process must **open, use, duplicate, and eventually close** access handles to resources. If a file descriptor (FD) is not closed at the right time, a script can keep a file or pipe open too long, preventing a reader from seeing EOF, exhausting an application's descriptors, or accidentally writing to an invalid channel.

This lesson belongs to the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The goal is to understand descriptors and resource lifecycles, practice closing syntax in Bash/POSIX shells, distinguish **closing** from **redirecting to `/dev/null`**, understand redirection order, process inheritance, and pipeline behavior; and contrast with PowerShell and Windows CMD to write scripts, control processes, check exit codes, and automate safely and verifiably.

## 1. What Is a Descriptor? Why Care About Its Lifecycle?

On Unix-style operating systems, a **file descriptor** is a non-negative integer in **each process's** descriptor table. It represents an endpoint a process can use to read or write: a file, terminal, pipe, socket, or other resource. A descriptor number is **not a filename**, and the same number `3` in two processes can point to completely different resources.

Three conventional descriptors are normally created when a program starts:

| FD | Conventional Name | Usual Role |
| --- | --- | --- |
| `0` | **stdin** | Where the program receives input data. |
| `1` | **stdout** | Where the program writes normal output. |
| `2` | **stderr** | Where the program writes error/diagnostic messages. |

Bash can manipulate additional FDs, such as `3`, `4`, `9`, or an FD automatically allocated by the shell. **Never assume every process always has all FDs 0/1/2 open:** they may have been closed or redirected before the program started.

### 1.1. Three-Layer Model to Distinguish

```mermaid
flowchart LR
    A["Shell commands and syntax<br/>3>file, 2>&1, 3>&-"] --> B["Per-process<br/>descriptor table"]
    B --> C["Open file description<br/>open flags, read/write offset"]
    C --> D["Underlying resource<br/>file, pipe, terminal, socket"]
```

A **descriptor** is an entry in the FD table; an **open file description** is the kernel's open object/state that one or more FDs can reference together. For instance, when duplicated with `3>&1`, two FDs can point to the same open file description; closing one FD does not necessarily close the other.

Do not confuse **file descriptor** with "a file stored on disk". An FD can point to a pipe, terminal, or socket; closing an FD also does not mean deleting a file.

### 1.2. Typical Lifecycle

1. **Create/open:** the process or shell opens a file, creates a pipe, or receives an already-supplied descriptor.
2. **Duplicate/redirect:** the shell can connect the FD to another resource or duplicate it from an open FD.
3. **Use:** the program reads/writes; the kernel manages read/write offsets, buffers, pipe state, and error results.
4. **Close:** an FD is removed from the process's table, yet the underlying resource is only fully released when no relevant references remain.
5. **Process exit:** the operating system closes remaining open FDs of the process; however, waiting until exit can be too late for long-running scripts or pipelines waiting for EOF.

A common mistake is thinking "the script hasn't exited yet, so nothing needs closing yet". With pipes or log files in a long-running task, **when an FD is closed** can determine whether another process can proceed.

## 2. Descriptor-Closing Syntax in Bash and POSIX Shells

The following syntax is for **Bash and POSIX-style shells**, not equivalent expressions in PowerShell or `cmd.exe`.

| Syntax | Effect in Shell Redirection Context |
| --- | --- |
| `n>&-` | Closes **output** descriptor number `n`. |
| `n<&-` | Closes **input** descriptor number `n`. |
| `1>&-` or `>&-` | Closes stdout (`1`) in the redirection context. |
| `2>&-` | Closes stderr (`2`). |
| `0<&-` or `<&-` | Closes stdin (`0`). |
| `3>&-` | Closes FD `3` typically used for writing. |
| `3<&-` | Closes FD `3` typically used for reading. |

The `>&-` and `<&-` tokens are **redirection operators**: they are not string literals. The `<` or `>` direction reflects how you are using the FD; the core action is **closing FD `n`** in that shell context.

### 2.1. Closing for a Single Command

Bash example:

```bash
bash -c 'printf "Message\n" >&2' 2>&-
printf 'Next command still has stdout\n'
```

The parent Bash launches a child `bash` with **FD 2 closed**. `printf` inside attempting to write to stderr may report an error or return a failure status, depending on the shell and how the application handles it. The subsequent `printf` in the parent shell still has normal stdout; closing attached only to the child invocation, not permanently closing the parent's FD.

**Note:** because the child's stderr was closed, errors generated by it may not be visible. **Closing stderr is not good error handling** if you still need diagnostics.

### 2.2. Closing stdin for a Program

```bash
sh -c 'if IFS= read -r line; then printf "Got input\n"; else printf "Could not read line\n"; fi' <&-
```

The child command receives a closed stdin. `read` typically fails due to an invalid descriptor, not because it reached the end of a normal file. If you merely want the program to see **immediate EOF** rather than a "bad file descriptor" error, use `/dev/null` as input instead:

```bash
sh -c 'if IFS= read -r line; then printf "Got input\n"; else printf "EOF or no line\n"; fi' < /dev/null
```

In the second example, FD 0 **remains open**, yet reading from `/dev/null` returns EOF. Both behaviors may look similar at `read`'s logic level, yet differ for programs checking OS error codes.

## 3. How Does Closing a Descriptor Differ from Redirecting to `/dev/null`?

This is a foundational distinction:

- **Closing an FD:** there is no longer a valid endpoint at that descriptor number. A `read`/`write` call on a closed FD typically receives an error such as **EBADF** ("bad file descriptor") on Unix.
- **Redirecting to `/dev/null`:** the FD remains **open and valid**, pointing to a device that discards written data; reading from this device typically returns EOF.

| Intent | Bash/POSIX Shell | Meaning |
| --- | --- | --- |
| Discard success output | `command > /dev/null` | FD 1 points to `/dev/null`; writes typically succeed without saving data. |
| Discard both stdout and stderr | `command > /dev/null 2>&1` | FD 1 and FD 2 both point to the open null sink. |
| Supply no stdin data | `command < /dev/null` | FD 0 is open and returns EOF when read. |
| Close stdout | `command 1>&-` | FD 1 is no longer open in the command's invocation context. |
| Close stderr | `command 2>&-` | FD 2 is no longer open; the app may fail to print error messages. |
| Close stdin | `command 0<&-` | FD 0 is no longer open; reads may fail with EBADF. |

Example using a small command in Bash:

```bash
sh -c 'printf "hello\n"' > /dev/null
printf 'First command still ran, though its output was discarded\n'
```

The goal is **ignoring output**, not triggering a write error. By contrast, using `1>&-` can cause the target program to detect an error on its write channel, trigger an alternate code path, or exit with a different code. Therefore, **do not mechanically replace `> /dev/null` with `>&-`** just to tidy CI logs.

### 3.1. Where Should stderr Not Be Closed?

Whenever a job can fail, stderr is a crucial diagnostic channel. Closing FD 2 can wipe out messages completely, making failures hard to troubleshoot. If you need to control log verbosity, prefer the application's official `--quiet`/verbosity flags or intentionally route stderr to an authorized log file or collector.

If an application logs secrets to stderr, closing stderr hides the symptom **without fixing** the root cause of the data leak. Never treat closing a stream as a security control.

## 4. Redirection Order and Duplicating FDs

In Bash, a command's redirections are processed **from left to right**. `2>&1` means "copy FD 1's **current target** onto FD 2 at this moment", **not** "bind FD 2 to whatever target FD 1 may acquire in the future".

Compare these two commands:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
```

- **Command 1:** first FD 1 points to `/dev/null`; next FD 2 is copied from FD 1, so **both OUT and ERR** go into `/dev/null`.
- **Command 2:** first FD 2 copies initial stdout (usually the terminal); then FD 1 goes into `/dev/null`. **OUT is discarded, while ERR still appears on original stdout**, assuming FD 1 initially pointed to the terminal.

This clearly shows how **identical symbols in different order produce different behavior**.

### 4.1. `>&` Duplicates, Not "Transfers Ownership"

```bash
(
  exec 3>&1
  printf 'Message via FD 3\n' >&3
  exec 3>&-
)
```

At the start of the block:

1. `exec 3>&1` copies FD 1's target onto FD 3 inside the subshell.
2. `printf ... >&3` writes through FD 3.
3. `exec 3>&-` closes FD 3 when no longer needed.

**FD 1 is not closed** when `3>&-` runs, because FD 1 and FD 3 are **two distinct descriptors**. They may point to the same open file description, yet are not the same entry in the FD table.

### 4.2. If You Close the Original, Does the Copy Remain?

```bash
(
  exec 3>&1
  exec 1>&-
  printf 'FD 3 can still write\n' >&3
  exec 3>&-
)
```

This experiment runs inside a **subshell** to protect the parent terminal's stdout. After `exec 1>&-`, the subshell's stdout (FD 1) is closed, yet FD 3 still retains its earlier duplicate target, so `printf ... >&3` can keep writing. This is why a process or pipe can remain open even after "closing one descriptor".

Do not run `exec 1>&-` directly in your main terminal without understanding the impact: the current shell can lose stdout for subsequent commands.

### 4.3. Duplicated FDs Can Share Read/Write Positions

On Unix, when FDs are created through appropriate duplication operations, they can refer to **the same open file description**, including state such as the **file offset**. Reading from one FD advances the read position seen by its duplicate. **Duplicating an FD does not necessarily open an independent file handle.**

Closing one FD removes **one reference**; the offset and open resource can persist because another FD still holds a reference. If you want two independent read streams with separate positions, choose resource-opening methods and APIs accordingly rather than assuming "a duplicate is independent".

## 5. `exec` with Redirections: Lifetime Extends Until Explicitly Closed

Redirections attached to an external command normally apply only **during that command's execution**; the calling shell resumes with its own FDs once the command ends. By contrast, in Bash/POSIX shells, `exec` **with only redirections and no program name** can alter FDs of the **current shell itself**.

Bash example opening and closing FD 3 for reading:

```bash
(
  exec 3< /dev/null

  if IFS= read -r -u 3 line; then
    printf 'Read: %s\n' "$line"
  else
    printf 'FD 3 is valid yet reached EOF\n'
  fi

  exec 3<&-
)
```

- `exec 3< /dev/null`: opens `/dev/null` on FD 3 of the subshell.
- `read -r -u 3`: **Bash's** `read` builtin reads from FD 3. Since `/dev/null` returns EOF, no line is read.
- `exec 3<&-`: closes FD 3 when finished.

**`read -u` is a Bash feature**, not portable syntax across all POSIX `sh`. In a POSIX shell, you can temporarily redirect stdin for `read` using `<&3` if FD 3 was opened properly.

### 5.1. Differing Lifetimes: Command, Command Group, and Shell

| Bash Syntax | FD Lifetime Scope |
| --- | --- |
| `command 3>file` | FD 3 is provided to the `command` invocation; the calling shell does not keep FD 3 open afterward. |
| `( exec 3>file; command; exec 3>&- )` | FD 3 lives inside the **subshell** until closed or the subshell exits. |
| `exec 3>file` in an interactive shell | FD 3 opens in the active shell itself, persisting until closed/replaced or the shell exits. |
| `exec 3>&-` | Closes FD 3 in the current shell context. |
| `command 3>&-` | Attaches closing FD 3 to the `command` invocation; does not permanently close FD 3 in the parent shell. |

Be especially careful with `exec 3>file`: the `>` operator can **create or truncate the file** at the exact moment redirection is set up, before any target program executes business logic. Never accidentally open important logs, data files, or paths during practice.

### 5.2. Trying to Write to an Already-Closed FD

```bash
(
  exec 3>&1
  exec 3>&-

  if printf 'Cannot write via FD 3\n' >&3; then
    printf 'Unexpected: write succeeded\n'
  else
    printf 'FD 3 is closed; write failed\n' >&2
  fi
)
```

Here Bash can report a redirection error because FD 3 is no longer valid. Execution proceeds into the `else` branch to illustrate the behavior. Depending on the shell and context (especially with `set -e`), error handling may vary; **never rely on writing to a closed FD "just being silently ignored"**.

In practice, close descriptors **after their final use**, not beforehand while still attempting reads or writes.

## 6. Automatic FD Allocation in Bash: `exec {var}`

To avoid manually picking an FD number that might collide with another resource, Bash supports dynamic descriptor allocation: `exec {var}>file`, typically allocating a number **10 or higher** and storing it in a shell variable. This is a **Bash feature**, not guaranteed in POSIX `sh`.

The example below creates a temporary file rather than overwriting an active file; it only illustrates syntax on Unix systems with `mktemp`:

```bash
(
  temp_file=$(mktemp) || exit 1
  trap 'rm -f -- "$temp_file"' EXIT

  exec {log_fd}>"$temp_file" || exit 1
  printf 'First log line\n' >&"$log_fd"
  printf 'Second log line\n' >&"$log_fd"

  exec {log_fd}>&-
  cat -- "$temp_file"
)
```

Sequence:

1. `mktemp` creates a temporary file; if it fails, stop.
2. `trap ... EXIT` schedules removal of **this exact temp file** when the subshell exits.
3. `exec {log_fd}>...` opens an FD for writing and stores the **FD number** in `log_fd`.
4. `>&"$log_fd"` redirects one `printf` call to the open FD.
5. `exec {log_fd}>&-` closes the FD before `cat` reads the contents back.
6. When the subshell finishes, the trap cleans up the temporary file.

This snippet is for demonstration data only. **Never** run `rm -f` on arbitrary user paths or unchecked variables. In production code, check the result of every write/close, temporary file permissions, log-retention policies, and failure handling. Closing FDs at process exit does not replace cleaning up temporary files left on disk.

### 6.1. Closing on Error Paths and `trap` Handling

If a function or script has multiple `return`/`exit` paths, design a **shared cleanup path**:

- Open the FD in one clear place.
- Document who "owns" responsibility for closing the descriptor.
- Close after the last use; avoid double-closing an FD number that may already have been reused for another resource.
- In Bash, use `trap` for temporary files/resources needing cleanup when the shell exits.
- Do not assume `trap EXIT` runs in every situation: `SIGKILL`, power loss, or abnormal kernel termination prevents the shell from running cleanup handlers.
- If a trap must close a dynamic FD, handle the FD variable using valid Bash syntax and **avoid `eval`** on untrusted data.

**Core principle:** whoever opens a resource should clearly know when to close it, or hand off ownership to another component via an explicit contract.

## 7. EOF, Pipes, and Why an Unclosed Descriptor Can Cause Hanging

**EOF (end-of-file)** for a regular file normally happens when the read position reaches the end of the data. For a **pipe**, the reader receives EOF when **no write ends remain open** (and buffered data in the pipe has all been read). Thus, accidentally keeping one duplicate write end open can make the reader **keep waiting**, even after the main writer process has finished its work.

```mermaid
flowchart LR
    W["Main writer"] --> P["Pipe"]
    H["Other process still holding<br/>a copy of write FD"] --> P
    P --> R["Reader waiting for EOF"]
```

Suppose process A and process B both hold a pipe's write FD. When A closes its write end, the reader **still does not receive EOF** if B keeps its write FD open. Only when every write-end reference is closed can the reader observe EOF once buffered data is drained.

This is why **unintended FD inheritance** can create pipelines that never terminate: a child process spawned later inherits the write end even though it never uses it.

### 7.1. When the Reader Closes Early: Broken Pipe and `SIGPIPE`

In the opposite direction, if **no readers remain** on a pipe, a writer attempting further writes on Unix may receive **`EPIPE`** or cause the process to receive **`SIGPIPE`**. Exact behavior depends on the application and signal handling configuration.

Illustrative example:

```bash
printf 'a\nb\nc\n' | head -n 1
```

`head` only needs one line and then exits. With tiny data, the writer may have finished writing before the reader closes, so a broken-pipe error does **not necessarily** occur. In pipelines producing huge amounts of data, the writer may receive `SIGPIPE` when the reader stops reading.

In Bash without `pipefail`, pipeline status is typically the status of the **last command**. If `set -o pipefail` is enabled, a failure in an earlier command (such as the writer receiving `SIGPIPE`) can give the whole pipeline a non-zero exit code, **even though reading only the first line was intentional**. Therefore, do not assume every pipeline using `head` succeeds identically under every configuration.

### 7.2. Closing an FD and EOF Are Not Equivalent in Every Case

- **Read FD closed:** the program can no longer read through that FD; reads may return an error.
- **Read FD open yet at end of file:** `read` returns normal EOF.
- **Pipe still has a writer holding the FD:** the reader may block instead of seeing EOF.
- **Pipe has no remaining reader:** the writer may encounter broken pipe/`SIGPIPE`.

Verify these cases with the specific program and environment rather than guessing from "seeing no data".

## 8. How Are Descriptors Passed to Child Processes?

On Unix-like systems, child processes normally start with FD state prepared by the parent process and shell. Redirections on a command open or close FDs in the launched process's context. Yet **not every FD open in the shell is guaranteed to pass to every child program**: there is also the **close-on-exec** (`FD_CLOEXEC`) mechanism and shell/runtime policies.

### 8.1. What Is the Close-on-Exec Flag?

The **`FD_CLOEXEC`** flag tells the kernel to close the marked descriptor when the process performs a **successful `exec`** to switch to a new program. This flag does not mean "close immediately when creating the FD", nor "close when calling a shell builtin".

- If an FD is **not** marked close-on-exec and is not explicitly closed by the shell/runtime, it can pass to the new program.
- If an FD has `FD_CLOEXEC`, the kernel closes it upon a successful `exec`.
- Using APIs that set close-on-exec atomically at creation/open time (such as `O_CLOEXEC` or `pipe2` with appropriate flags when supported) avoids race windows in multithreaded programs.

These details live in OS APIs; shell scripts usually do not manage kernel flags directly. When strict FD hygiene is required for services or multiprocess applications, enforce it at the **process-spawning and resource-opening API layer** instead of assuming the shell protects everything.

### 8.2. Never Treat an FD Number as a Resource Identity

FD numbers are **reusable indices**. After closing FD `3`, opening another resource can immediately reuse the exact number `3`. If code holds onto an old FD number and tries to use or close it without realizing it was closed, it risks operating on an **unrelated resource**.

Therefore, when using Bash dynamic FDs, manage the variable holding the FD according to its actual lifecycle, avoid uncontrolled duplicate cleanups, and never share one "global" FD across components with unclear closing ownership.

## 9. FD Exhaustion, Open Failures, and Observability

Every process and OS has resource limits. If an application repeatedly opens files or pipes without closing them, it can hit the FD limit and fail with errors like **"Too many open files"**. On Unix, this limit typically relates to `RLIMIT_NOFILE`, whose shell limit can be inspected with:

```bash
ulimit -n
```

Do not raise the limit just to mask a descriptor leak. First inspect **where FDs are opened, when they are closed, and whether child processes retain copies**.

### 9.1. When a Redirection Fails to Open a File

```bash
(
  if exec 3< /this/path/does/not/exist; then
    printf 'Opened FD 3 successfully\n'
    exec 3<&-
  else
    printf 'Failed to open FD 3; do not use FD 3\n' >&2
  fi
)
```

The path is an illustrative example intentionally chosen not to exist in normal environments. If that path happens to exist on a machine, behavior differs; the lesson is **check the result of opening a resource before using it**. Because the snippet sits in a subshell, it does not alter FDs in the main session.

For file-creating redirections (`>`), also consider write permissions, disk space, read-only filesystems, symlink targets, and overwrite risk. Opening the descriptor itself can create or truncate a file **before the target application runs**.

### 9.2. Reading Exit Codes at the Right Moment

```bash
sh -c 'exit 7' > /dev/null
status=$?
printf 'Exit code: %s\n' "$status"
```

`7` is the code returned by the child shell; `> /dev/null` does not turn it into `0`. Save `$?` **immediately after the command being tracked**, because the next command updates the status. For pipelines, remember the difference between the last command's code and `pipefail`.

### 9.3. Diagnostic Methods

During debugging, you can inspect descriptors using appropriate OS tools (`/proc/<pid>/fd` on many Linux systems, `lsof` if installed, or authorized tracing tools). **These are not portable interfaces across all Unix systems and are not commands required in these exercises.**

Before reaching for diagnostic tools, ask yourself:

1. Which FDs are open, and in which process?
2. Were any FD copies created via `dup`/redirection or inherited by children?
3. Have **all write ends** of the pipe been closed before expecting the reader to see EOF?
4. Are there `EBADF`, `EPIPE`, "too many open files", or permission errors?
5. Is FD closing mistakenly being used in place of redirecting to `/dev/null`?

## 10. PowerShell: Language Streams Are Not Identical to POSIX FDs

PowerShell has a **logical stream** system for output and messages. These streams **do not always map one-to-one to integer descriptors of native processes**.

| PowerShell Stream | Conventional Number | Common Ways Emitted |
| --- | --- | --- |
| Success | `1` | `Write-Output`, expression/cmdlet results. |
| Error | `2` | `Write-Error`, error records. |
| Warning | `3` | `Write-Warning`. |
| Verbose | `4` | `Write-Verbose` when display is enabled. |
| Debug | `5` | `Write-Debug`. |
| Information | `6` | `Write-Information`/information stream. |

PowerShell operators `2>&1`, `*>file`, or `2>$null` follow **PowerShell stream semantics**; never deduce that `2>&1` in PowerShell is always internally equivalent to POSIX `dup2`, or that `2>$null` is kernel `close(2)`.

### 10.1. Discarding or Merging Streams in PowerShell

Fileless example:

```powershell
Write-Output 'Normal message' > $null
Write-Error 'Sample error' 2> $null
```

The first line routes the **Success stream** to the `$null` sink; the second discards PowerShell's **Error stream** for that call. This is **shell-level output filtering**, not closing a POSIX FD.

Example merging Error into Success:

```powershell
& {
    Write-Output 'OK'
    Write-Error 'BAD'
} 2>&1
```

PowerShell routes error messages into the success stream according to the running version's rules. For native programs, stderr handling and conversion into objects/strings vary by PowerShell version; verify on the specific platform if exact byte preservation is required.

**Do not treat hiding the Error stream as error handling:** scripts still must inspect actual state, exceptions, and native program exit codes.

### 10.2. Managing .NET Stream Lifecycles

When PowerShell directly opens files/streams or spawns processes via .NET, call close/`Dispose()` promptly. For **.NET `Stream`**, disposing the object usually closes the underlying resource handle it owns (except APIs/configurations requesting it stay open).

PowerShell example using only an **in-memory buffer**, creating no files:

```powershell
$stream = [System.IO.MemoryStream]::new()

try {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes('hello')
    $stream.Write($bytes, 0, $bytes.Length)
    "Length=$($stream.Length)"
}
finally {
    $stream.Dispose()
}
```

`try/finally` ensures `Dispose()` runs even if the block throws a normal exception. This example applies to PowerShell versions supporting `.new()` constructor syntax (PowerShell 5 and later); older environments can use `New-Object`. In real applications, handle stdout and stderr of external processes concurrently when redirecting both to avoid **pipe-full deadlock** from improper sequential reads.

### 10.3. PowerShell and Native Program Exit Codes

- `$LASTEXITCODE` holds the most recent native application exit code in appropriate contexts; save it **immediately after** the native command.
- `$?` reflects success status of the last PowerShell command/pipeline, normally a Boolean rather than an integer exit code.
- `Write-Error` can produce a **non-terminating error**, not necessarily halting the script the way an exception would. `$ErrorActionPreference` and `-ErrorAction` policies affect behavior.

Do not use Bash's `1>&-` trying to "close stdout" in PowerShell: it is **not** a defined POSIX FD-close operation in PowerShell stream syntax.

## 11. Windows CMD: `NUL`, Redirection, and Handles

In **`cmd.exe`**, we commonly write:

```bat
some_program.exe >NUL
some_program.exe >NUL 2>&1
some_program.exe <NUL
```

These commands only make sense if `some_program.exe` exists. On Windows, `NUL` is a special device name used as a sink or EOF source, serving a purpose analogous to `/dev/null` on Unix-like systems.

- `>NUL`: redirects stdout to the `NUL` device, **without closing stdout**.
- `>NUL 2>&1`: redirects both stdout and stderr according to redirection order.
- `<NUL`: stdin receives a read source returning EOF, not a closed descriptor.

Windows uses **HANDLEs** and OS-level handle inheritance; a C runtime program may map FDs onto handles. Never assume Bash's `n>&-` is portable handle-closing syntax in CMD. In Windows applications, handle open/close APIs and .NET/stream objects are where resource lifecycles must be actively managed.

To run a task without printing output, prefer the **program's quiet option** or redirection to `NUL` as needed, then inspect `%ERRORLEVEL%` (mindful of early variable expansion inside parenthesized batch blocks).

## 12. Security: Closing Descriptors Is Neither a Sandbox Nor Trace Erasure

FD-related risks extend beyond resource exhaustion:

- **Data leaks through inherited FDs:** a child process may inherit endpoints to files, sockets, or pipes it does not need. Restrict inheritance and close unused endpoints at the process-creation layer.
- **Data may still sit in buffers:** closing an FD or calling `close()` does not guarantee data is durably flushed to storage; buffering and, where needed, `flush`/`fsync` or proper synchronization apply.
- **Mistakenly closing stdout/stderr:** can hide logs, cause write failures, or alter exit codes. Never use closing FDs to hide failures in CI.
- **`/dev/null` and `NUL` do not restrict process privileges:** the program still retains filesystem/network permissions of its account.
- **Integer FDs can be reused:** never save an old FD number and close it later after another component opened a new resource under that same number.
- **Path-check races:** a file can change between checking and opening; for sensitive operations, use safe APIs, least privilege, trusted paths, and symlink protections.
- **Cleanup needs an owner:** whoever opens an FD must define who closes it; one unclosed copy can keep a pipe from signaling EOF.
- **Never splice user data into shell commands:** redirection paths can contain spaces/metacharacters; in Bash always quote path variables and avoid `eval`.

**Closing a descriptor is a resource-management action**, not proof that data vanished or that the application succeeded.

## 13. Diagnostic Workflow When Scripts Hang or Lose Logs

1. **Confirm the shell and processes:** Bash/POSIX sh, PowerShell, or CMD? Are child shells, pipelines, background jobs, or subprocesses involved?
2. **Identify involved FDs/streams:** stdout, stderr, stdin, custom FDs, or PowerShell logical streams?
3. **Distinguish no data, EOF, and closed FD:** `/dev/null` sink, `/dev/null` read source, a pipe with remaining writers, and `EBADF` behave differently.
4. **Check redirection order:** `>file 2>&1` differs from `2>&1 >file`; `2>&1` copies the target at the time it applies.
5. **Look for copies still holding resources:** `exec 3>&1`, inherited child processes, or programs keeping a pipe's write end open.
6. **Check closing timing:** is `exec n>&-`/`exec n<&-` called after last use? Could an error path skip cleanup?
7. **Watch for closed-reader signals:** `EPIPE`, `SIGPIPE`, pipelines with `head`, and `pipefail`.
8. **Check limits and open errors:** permission errors, missing paths, or "Too many open files"?
9. **Preserve logs and status:** test on harmless resources first; do not close stderr when diagnostics are needed; save exit codes accurately right after the command.
10. **Minimize long-lived handles:** if an FD does not need to stay open, redirect a single command instead of opening persistent shell FDs with `exec`.

## 14. Self-Verification Practice

### Exercise A — Closing an FD vs Redirecting to `/dev/null`

In Bash:

```bash
sh -c 'printf "hello\n"' > /dev/null
printf 'After redirecting to /dev/null\n'

(
  exec 3>&1
  exec 3>&-
  if printf 'x\n' >&3; then
    printf 'Unexpected: write succeeded\n'
  else
    printf 'Writing to closed FD 3 failed\n'
  fi
)
```

Explain why the first command can write successfully without showing output, whereas writing to FD 3 after closing it can fail. Why is closing an FD not "safely discarding output" for every application?

### Exercise B — Redirection Order

Run in Bash:

```bash
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
```

Predict which output remains visible on the terminal. Sketch the state of FD 1 and FD 2 **after each redirection operation**, rather than looking only at the final result.

### Exercise C — Duplicated FD Remains After Closing the Original

```bash
(
  exec 3>&1
  exec 1>&-
  printf 'Message via FD3\n' >&3
  exec 3>&-
)
```

Why does `printf` via FD 3 still work after `exec 1>&-`? Does closing FD 3 cause the parent shell's stdout to vanish?

### Exercise D — EOF and a Remaining Pipe Writer

Suppose a reader is waiting for EOF on a pipe. The main writer has closed its write end, yet a child process still holds an inherited copy of the write end. Explain why the reader has not received EOF yet and identify which process must close which FD. Contrast this scenario with a reader actively closing its read end, leading to broken pipe.

### Exercise E — PowerShell Streams and CMD

In PowerShell:

```powershell
Write-Output 'OK' > $null
Write-Error 'BAD' 2> $null
```

In CMD (only when you have a real program to run):

```bat
some_program.exe >NUL 2>&1
```

Why are these two examples commonly used to **discard output data**, yet should not be naively explained as "closing kernel FD 1/2"? If the application returns an error code, how do you check `$LASTEXITCODE` or `%ERRORLEVEL%`, and why can you never infer success just because the screen shows no logs?

### Exercise F — Scope and Cleanup of Custom-Opened FDs

Run the `exec {log_fd}` example from section 6 in Bash with `mktemp`. Identify: when the descriptor opens, when it closes, and when the temporary file is deleted. Describe what happens if the script encounters an error and exits before closing the FD, while `trap EXIT` still gets to run. Why must you never rely entirely on traps if the process is hit with `SIGKILL`?

**Target outcome:** learners distinguish **descriptors, open resources, EOF, and write errors**, use Bash FD-closing operators properly, understand the effects of `exec`, duplication, and redirection order, prevent pipe/file handle leaks, and recognize that PowerShell streams and Windows handles are not identical to POSIX FDs. These principles help scripts manage processes, pipelines, and exit codes safely and verifiably.