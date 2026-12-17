# Null Devices and Platform Differences

When running a program in a terminal, sometimes you **do not need the content it prints**, yet you still need to know whether the program succeeded or failed. On Unix-like systems, a familiar pattern is:

~~~bash
command > /dev/null 2>&1
~~~

In Windows Command Prompt, a roughly corresponding operation is written:

~~~bat
command >NUL 2>&1
~~~

And in PowerShell, you may encounter:

~~~powershell
command *> $null
~~~

All three forms serve a similar goal: **discarding emitted data instead of displaying it or writing it to a regular file**. However, `/dev/null`, `NUL`, and `$null` **are not the same object**, and the way each shell manages streams, redirection, error reporting, and exit codes does not match completely either.

This lesson belongs to the **Streams and Redirection** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. Understanding null devices helps you handle stdin/stdout/stderr, pipelines, shell scripts, diagnostic messages, exit codes, and Bash/PowerShell automation accurately, safely, and verifiably.

> **Scope:** POSIX examples use a shell such as Bash on Linux/macOS; `cmd.exe` examples target Windows Command Prompt; PowerShell examples use modern PowerShell syntax and streams. A statement written for one shell does not automatically carry equivalent meaning when copied to another.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how the **null device** accepts data when written to, what it returns when read from, and why it is not a log file.
- Distinguish **stdin (0)**, **stdout (1)**, and **stderr (2)** of Unix/CLI programs.
- Use `>/dev/null`, `2>/dev/null`, and `>/dev/null 2>&1` purposefully in Bash.
- Understand redirection execution order—specifically how `2>&1 >/dev/null` differs from `>/dev/null 2>&1`.
- Distinguish **hiding output** from **handling errors and checking exit status**.
- Use `NUL` in `cmd.exe` and `Out-Null`, `$null`, `*> $null` in PowerShell suited to each stream type.
- Use `os.devnull` and `subprocess.DEVNULL` when spawning child processes in Python.
- Recognize when to **keep stderr**, write logs, pick a program's quiet flag, or use temporary files instead of discarding all data.

## 2. Reviewing the Three Standard Streams

Most command-line programs transmit data through familiar **standard streams**:

| Unix File Descriptor Number | Name | Common Role |
| --- | --- | --- |
| `0` | `stdin` | **Input** data for the program |
| `1` | `stdout` | **Normal** result data |
| `2` | `stderr` | **Diagnostic and error** data |

Example:

~~~bash
printf 'Result\n'
printf 'Warning or error\n' >&2
~~~

The first `printf` writes stdout. The second uses `>&2` to write to stderr. Both may appear together on the terminal, yet **are separated as two distinct streams** so the shell can route them independently.

Diagram:

~~~mermaid
flowchart LR
    A["stdin (fd 0)"] --> P["CLI program"]
    P --> O["stdout (fd 1)"]
    P --> E["stderr (fd 2)"]
    O --> T["Terminal / file / pipe / null device"]
    E --> U["Terminal / file / pipe / null device"]
~~~

**File descriptors are a Unix-style mechanism.** Windows has its own handle and runtime mechanisms; the numbers `0`, `1`, `2` still appear in Command Prompt redirection syntax and in how PowerShell maps streams, yet internal details should not be assumed identical to Unix.

Beyond stdout and stderr, a program may also emit messages via logging frameworks, sockets, syslog, Windows Event Log, or another service. Terminal redirection **does not automatically disable all logging channels**.

## 3. The `/dev/null` Null Device on Unix-like Systems

On Linux and many Unix-like systems, `/dev/null` is a **special device** with this behavior:

- **Writing to it:** data is accepted and **discarded**, never accumulating into file content.
- **Reading from it:** reads receive **EOF immediately**, like a source with zero bytes left.
- **Opening by pathname:** programs can open `/dev/null` for reading or writing like a file descriptor, yet the underlying object is a **device**, not a regular file.

Test with common tools:

~~~bash
printf 'hello\n' > /dev/null
cat /dev/null
wc -c < /dev/null
~~~

`printf` writes and discards the data. `cat /dev/null` prints nothing because reading hits EOF. `wc -c < /dev/null` typically prints `0` because zero data bytes are read.

### Why Is It Called a "Null Sink"?

Picture it as:

~~~mermaid
flowchart TD
    P["Program emitting data"] --> S["stdout or stderr"]
    S --> N["/dev/null"]
    N --> D["Data is discarded"]
    I["Program waiting on stdin"] <-->|"reads immediately"| E["/dev/null: EOF"]
~~~

The two directions mean different things: a **sink** accepts and discards data on write, while an **empty source** returns EOF on read. Thus `/dev/null` is not just for stdout; it is also useful to supply a stdin that **intentionally has no data**.

### Do Not Confuse It with an Empty File

A regular 0-byte file `empty.txt` also returns EOF when read to the end. However:

- Writing to `empty.txt` can create content on disk.
- Writing to `/dev/null` discards the data.
- `/dev/null` is not a place where you can go back and inspect just-written logs.
- Permissions and object types checked by programs may differ.

Therefore, do not substitute an empty file for `/dev/null` when the goal is **discarding data without creating an output file**.

## 4. Redirecting stdout and stderr Separately in Bash

Basic redirections have very specific meanings.

### Discard Only stdout

~~~bash
printf 'IN STDOUT\n' > /dev/null
printf 'IN STDERR\n' >&2
~~~

When redirecting only a program's stdout, errors written to stderr **can still appear on the terminal**:

~~~bash
ls /does-not-exist > /dev/null
~~~

`ls` on Unix typically reports missing paths via stderr. The program still returns a non-zero exit code.

### Discard Only stderr

~~~bash
ls /does-not-exist 2> /dev/null
~~~

Here, errors written by `ls` to stderr are suppressed, while stdout keeps its normal channel. If `ls` prints valid output for other paths, that data still appears.

### Discard Both stdout and stderr

~~~bash
ls /does-not-exist > /dev/null 2>&1
~~~

Meaning:

1. `> /dev/null`: redirects **fd 1 (stdout)** to the null device.
2. `2>&1`: redirects **fd 2 (stderr)** to the **same current target of fd 1**.

The program still runs and still produces a completion status, yet both output channels are routed where nothing is saved.

| Bash / POSIX Shell Syntax | Stdout | Stderr |
| --- | --- | --- |
| `command > /dev/null` | Discarded | Kept as before |
| `command 1> /dev/null` | Discarded | Kept as before |
| `command 2> /dev/null` | Kept as before | Discarded |
| `command > /dev/null 2>&1` | Discarded | Discarded |
| `command 2>&1 > /dev/null` | Discarded | **Keeps old stdout target** |

The table assumes stdout/stderr initially point to the terminal with no external redirection. If the command sits inside a pipeline or was already redirected by a parent process, actual targets may differ.

## 5. Redirection Order Determines the Result

In Bash and similar shells, redirections are processed **from left to right**. This is the source of a subtle bug.

Compare:

~~~bash
command > /dev/null 2>&1
~~~

with:

~~~bash
command 2>&1 > /dev/null
~~~

First case:

1. Set stdout to `/dev/null`.
2. Point stderr to stdout's current target: **`/dev/null`**.

Second case:

1. Set stderr to **stdout's current target** (usually the terminal).
2. Then switch stdout to `/dev/null`.
3. Stderr **retains the old stdout target**, not following stdout after it changes.

~~~mermaid
flowchart TB
    subgraph A["command > /dev/null 2>&1"]
      A1["stdout"] --> AN["/dev/null"]
      A2["stderr"] --> AN
    end
    subgraph B["command 2>&1 > /dev/null"]
      B1["stdout"] --> BN["/dev/null"]
      B2["stderr"] --> BT["Initial stdout target"]
    end
~~~

### Test with a Command Emitting Both Streams

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null 2>&1
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
~~~

In a normal terminal, the first command displays nothing; the second still prints `ERR`.

**`2>&1` does not mean "disable errors"**. It means **copy the current target of fd 1 onto fd 2** at the moment the redirection is processed.

## 6. File Descriptors and Bash's `&>` Shorthand

Bash supports a shorthand syntax:

~~~bash
command &> /dev/null
~~~

This is **Bash's** way of sending both stdout and stderr to the same pathname; for practical purposes in this example, it is equivalent to:

~~~bash
command > /dev/null 2>&1
~~~

However, `&>` **is not portable syntax across all POSIX `sh` shells**. When writing scripts that must run under Dash or another POSIX shell, prefer the `> /dev/null 2>&1` pattern.

Also distinguish `&>` from:

- `>&2`: writes a command's output to stderr.
- `2>&1`: copies fd 1's current target onto fd 2.
- `&` at the end of a command: runs in the background in the shell.
- `|&` in Bash: connects both stdout and stderr of the preceding command into the pipeline, per Bash rules.

The `&` character does not always carry the same meaning; **position and the entire token** determine how the parser interprets it.

## 7. Discarding Output Does Not Mean the Command Succeeded

A dangerous misconception:

~~~bash
some-command > /dev/null 2>&1
echo "Done"
~~~

Seeing no output, a user might assume `some-command` succeeded. In reality, redirection **does not change the program's own success/failure outcome** under normal redirection opening.

In Bash, `$?` holds the **exit status of the most recent command**. Check immediately:

~~~bash
bash -c 'printf "ERROR\n" >&2; exit 7' > /dev/null 2>&1
status=$?

printf 'Exit status: %s\n' "$status"
~~~

Output:

~~~text
Exit status: 7
~~~

The error line was discarded, yet status `7` still exists. A script can **discard output** while still reporting failure to a pipeline or CI system.

### Clear Bash Pattern for Automation

~~~bash
if mytool --check > /dev/null 2>&1; then
  printf 'Check succeeded\n'
else
  status=$?
  printf 'Check failed, exit=%s\n' "$status" >&2
  exit "$status"
fi
~~~

`mytool` is an illustrative CLI name. This pattern uses `if` to **branch on status** rather than inferring status from the presence or absence of output.

**Note:** If redirection itself fails—for example, the target pathname cannot be opened due to a broken environment or permissions—the shell can report an error and fail to run the command as intended. Do not claim redirection "can never fail"; what is true is that **it does not turn a failing program into a succeeding one**.

### Commands with Dedicated Silent Check Modes

Some CLIs offer options designed for "status only":

~~~bash
grep -q 'pattern' file.txt
status=$?
~~~

`grep -q` prints no matching lines and typically uses the exit code to report whether a match occurred. By common convention, `0` means a match, `1` means no match, and larger codes indicate errors; there are version/implementation specifics. When an application supports an explicit **quiet/check mode**, it usually communicates intent better than discarding all stderr.

## 8. `/dev/null` as stdin Source: Returns EOF Immediately

Not only a write target, the null device is also used to ensure a command **does not read interactive input from the terminal**:

~~~bash
read -r value < /dev/null
status=$?
printf 'read exit=%s\n' "$status"
~~~

With no data available, `read` normally encounters EOF and returns a non-zero status instead of waiting for user input.

Example with a program capable of reading stdin:

~~~bash
wc -l < /dev/null
~~~

Normal result is `0` lines.

### When Should You Explicitly Supply Empty stdin?

- In scheduled or CI jobs that must not prompt a user.
- When you want to prevent a utility from accidentally reading input from an administrator's terminal.
- When testing EOF-handling code paths.
- When spawning a child process that only needs an empty input source.

However, **empty stdin does not guarantee every application avoids interactive prompts**: some programs read directly from the terminal device or use separate protocols. To ensure non-interactive execution, check the specific program's flags.

## 9. `/dev/null` Is Not `/dev/zero`

Two pathnames that are very easy to confuse:

| Unix-like Device | When Read | When Written |
| --- | --- | --- |
| `/dev/null` | **Immediate EOF** | Discards data |
| `/dev/zero` | Supplies continuous **NUL (`0x00`) bytes** on read | Typically discards data per device characteristics |

Example on a system with `/dev/zero`:

~~~bash
# Read exactly 8 bytes from /dev/zero; do not print raw bytes to terminal.
head -c 8 /dev/zero | od -An -tx1
~~~

Output can be eight `00` bytes. By contrast:

~~~bash
head -c 8 /dev/null | od -An -tx1
~~~

yields no bytes because `/dev/null` returns EOF immediately.

**Warning:** Never read `/dev/zero` without bounds into a file or terminal; this source can produce huge amounts of data. Use explicitly bounded examples like `head -c 8`.

Furthermore, `/dev/null` is **not** a random-number service and is not a mechanism for securely destroying all copies of secret information.

## 10. Null Devices in Pipelines: Keep the Right Stream

Consider a pipeline:

~~~bash
producer | consumer
~~~

Under the shell model, **`producer`'s stdout** connects to `consumer`'s stdin. When you write:

~~~bash
producer > /dev/null | consumer
~~~

`producer`'s stdout is redirected **out of the pipe** to `/dev/null`; therefore `consumer` may receive only **EOF**, not the expected data.

By contrast:

~~~bash
producer 2> /dev/null | consumer
~~~

still passes `producer`'s stdout through the pipe, discarding only stderr. This is an important distinction when you need to process **normal data** while suppressing diagnostic messages.

### Do Not Use the Null Device to "Fix" Pipeline Errors

Example:

~~~bash
find . -type f 2> /dev/null | wc -l
~~~

The command can count the files `find` managed to list, yet **hiding access errors** means the count may be incomplete without you knowing why.

In Bash:

~~~bash
set -o pipefail
find . -type f 2> /dev/null | wc -l
status=$?
~~~

`pipefail` changes how the pipeline exit status is computed so certain component failures are not masked by a later succeeding command. Still, stderr remains discarded; if you need to diagnose errors, **log or display errors in a controlled manner**.

In scripts running on pure POSIX `sh`, `pipefail` is not guaranteed to be supported. Do not copy this Bash syntax without checking the interpreter.

## 11. Windows Command Prompt: The `NUL` Device

On Windows, Command Prompt has a special device name **`NUL`**. When used by `cmd.exe` as a redirection target, it usually plays a role similar to Unix's `/dev/null`.

~~~bat
@echo off

echo Hello >NUL
echo Error >&2
~~~

`Hello` is discarded from stdout; `Error` still writes to stderr.

### Discarding Each Stream Separately

~~~bat
rem Discard stdout
some-command >NUL

rem Discard stderr
some-command 2>NUL

rem Discard both stdout and stderr
some-command >NUL 2>&1
~~~

`NUL` is case-insensitive under familiar Windows device naming rules. Yet **do not think of it as an ordinary file path**; Windows reserved device names have special rules and can cause problems if you try to create filenames matching them.

### Order in `cmd.exe`

~~~bat
some-command >NUL 2>&1
some-command 2>&1 >NUL
~~~

Like the left-to-right target assignment principle in basic cases, the first pattern sends both stdout and stderr to the null device; the second can leave stderr pointing to the **old stdout target**.

### Checking Program Exit Codes in Batch

~~~bat
@echo off
some-command >NUL 2>&1

if errorlevel 1 (
    echo Command failed
) else (
    echo Command returned exit code zero
)
~~~

This is a common pattern when tools use non-negative exit codes and **0 is success**. In `cmd.exe`, `if errorlevel N` tests **greater than or equal to N**, not strict equality; some tools return special codes requiring tailored checks.

**Note for batch scripts:** `%ERRORLEVEL%` has expansion-timing issues inside parenthesized blocks; if you need the exact code right after a command, understand `cmd.exe` parsing or choose appropriate conditional syntax.

## 12. PowerShell: `$null` Is a Special Value, Not the `NUL` File

PowerShell has the automatic variable `$null` representing the **null value** in the language. When discarding output from a PowerShell pipeline, you commonly see:

~~~powershell
Get-Date | Out-Null
~~~

Or:

~~~powershell
$null = Get-Date
~~~

Both prevent **displaying success output** of the command in normal contexts. They **do not turn `$null` into a file** on the filesystem, nor do they mean every non-PowerShell stream or notification is silenced.

### What Does `Out-Null` Handle?

~~~powershell
Write-Output 'Hello' | Out-Null
Write-Warning 'Warning message'
~~~

`Out-Null` receives and discards objects on the pipeline's **success stream (stream 1)**. Other streams, such as warning or error, may still be displayed. If your goal is simply **not displaying a function's return value**, `Out-Null` expresses that clearly.

Example of a function returning an object when you only want the side effect:

~~~powershell
New-Item -ItemType Directory -Path './sample-output' -ErrorAction Stop | Out-Null
~~~

The command creates a directory in the working directory and can fail if filesystem state prevents it. `Out-Null` only discards the object `New-Item` returns; it **does not discard errors** by default.

### Redirecting to `$null`

PowerShell supports redirection syntax:

~~~powershell
Write-Output 'Hello' 1> $null
Write-Error 'Example error' 2> $null
~~~

In PowerShell redirection context, `$null` acts as an **output-discard target**; this is a shell mechanism, **not** a direct call to `/dev/null` or `NUL`.

Distinguish these forms:

| PowerShell | Meaning |
| --- | --- |
| `command \| Out-Null` | Discards success output entering `Out-Null` |
| `$null = command` | Assigns success output to the null variable to discard results |
| `command 1> $null` | Discards stream 1 |
| `command 2> $null` | Discards the error stream (stream 2) |
| `command *> $null` | Discards **all redirectable streams** via `*` |

With `command *> $null`, redirectable PowerShell streams will not display as usual. However, a program can still write directly to the host/console, spawn child processes with separate handles, or emit information via other channels. **Do not treat stream redirection as a promise of "absolute silence" in every scenario**.

## 13. PowerShell Has More Streams Than the stdout/stderr Model

Alongside stdin/stdout/stderr of native processes, PowerShell provides dedicated **logical streams** for cmdlets and scripts.

| PowerShell Stream Number | Name | Example |
| --- | --- | --- |
| `1` | Success | `Write-Output` |
| `2` | Error | `Write-Error` |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information`; `Write-Host` in modern PowerShell relates to the information stream |

Examples:

~~~powershell
Write-Output 'Data'
Write-Warning 'Be careful'
Write-Error 'Something failed'
~~~

These commands can emit messages to different streams. **Redirecting only the success stream** to `Out-Null` does not make warnings or errors disappear.

To discard all redirectable PowerShell streams:

~~~powershell
& {
    Write-Output 'Data'
    Write-Warning 'Warning'
    Write-Error 'Error'
} *> $null
~~~

**Key point:** *Progress* has its own rendering mechanism and is not one of the standard streams 1–6 in the table. Operations writing directly to the console or external logging systems are also not necessarily affected by `*> $null`.

### You Can Discard Only Unneeded Streams

~~~powershell
Get-ChildItem -LiteralPath '.' 3> $null
~~~

This pattern discards warning stream 3 while keeping success output and the error stream. For code needing diagnostics, **selective stream filtering** is usually better than discarding everything.

### `$ErrorActionPreference` Is Not a Null Device

PowerShell has preference variables controlling how cmdlets handle or display messages. For example:

~~~powershell
Get-ChildItem -LiteralPath './missing-path' -ErrorAction SilentlyContinue
~~~

`-ErrorAction SilentlyContinue` alters how **non-terminating** cmdlet errors are reported; it is not identical to `2> $null` in every case, and **does not automatically turn a native exit code into success**. When a script should stop if a cmdlet errors, `-ErrorAction Stop` and `try/catch` may fit better than silently ignoring errors.

## 14. Native Commands in PowerShell: Even When Silencing Output, Read Exit Codes

Suppose you run an external program such as Git:

~~~powershell
& git --version *> $null
$exitCode = $LASTEXITCODE
Write-Output "Exit code: $exitCode"
~~~

Even though the program prints no version to the terminal, `$LASTEXITCODE` remains the place to check the **numeric exit code of the most recent native executable** in the appropriate context.

In PowerShell:

- `$?` indicates **Boolean success status**.
- `$LASTEXITCODE` holds the **numeric exit code** of the last native program run, when that program updates it.
- `$LASTEXITCODE` can become stale or irrelevant if you run another native command before reading it.
- `*> $null` does not ensure the command succeeded; it only changes where output goes.

Example:

~~~powershell
& git -C './missing-repository' status *> $null
$status = $LASTEXITCODE

if ($status -ne 0) {
    Write-Error "Git failed with code $status"
}
~~~

Assumes Git is in PATH. Do not use PowerShell's `$?` as if it were a numeric code like Bash's `$?`.

### For Cmdlets, Check Errors Using PowerShell Mechanisms

~~~powershell
try {
    Get-Item -LiteralPath './missing-file' -ErrorAction Stop | Out-Null
    Write-Output 'Succeeded'
}
catch {
    Write-Error "File not found: $($_.Exception.Message)"
}
~~~

This form retains error control without displaying success objects. `Out-Null` only discards success output; `-ErrorAction Stop` ensures many cmdlet errors enter `catch`.

## 15. Python: Using `os.devnull` and `subprocess.DEVNULL`

When spawning child processes from Python, you **do not need to hardcode null paths per operating system**.

~~~python
import os

print(os.devnull)
~~~

On Unix-like systems, `os.devnull` is normally `'/dev/null'`; on Windows it is `'nul'`. This value shows how Python picks the platform-appropriate null device name.

### Redirecting stdout and stderr of Child Processes

~~~python
import subprocess
import sys

completed = subprocess.run(
    [sys.executable, "-c", "print('hello')"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    check=False,
)

print("returncode:", completed.returncode)
~~~

`subprocess.DEVNULL` tells Python to **route the respective stream to the platform's null device**. The child program still executes; the `CompletedProcess` object still has `returncode` to inspect.

To ensure Python raises an exception when the child fails:

~~~python
import subprocess
import sys

try:
    subprocess.run(
        [sys.executable, "-c", "import sys; sys.exit(7)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
except subprocess.CalledProcessError as exc:
    print("Child failed with:", exc.returncode)
~~~

Error output is not retained, yet **a non-zero exit code is still detected**.

### Discarding stdin So It Does Not Wait for Input

~~~python
import subprocess
import sys

subprocess.run(
    [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"],
    stdin=subprocess.DEVNULL,
    check=True,
)
~~~

The child reads stdin and hits EOF; normal output will be `0` because zero characters were read.

**Do not confuse `subprocess.DEVNULL` with `subprocess.PIPE`**: `PIPE` creates a pipe so the parent process can send or receive data; `DEVNULL` discards output or supplies EOF when used for stdin.

## 16. Quick Cross-Platform Comparison

| Task | Bash on Unix-like | Windows `cmd.exe` | PowerShell | Python |
| --- | --- | --- | --- | --- |
| Discard stdout | `command > /dev/null` | `command >NUL` | `command 1> $null` or `command \| Out-Null` | `stdout=subprocess.DEVNULL` |
| Discard stderr | `command 2> /dev/null` | `command 2>NUL` | `command 2> $null` | `stderr=subprocess.DEVNULL` |
| Discard stdout and stderr | `command > /dev/null 2>&1` | `command >NUL 2>&1` | `command *> $null` | Set both `stdout` and `stderr` to `DEVNULL` |
| Supply EOF stdin | `command < /dev/null` | Program-dependent: `command <NUL` | Use process stdin APIs; `$null` is not a general empty-input path | `stdin=subprocess.DEVNULL` |
| Check failure status | Save `$?` immediately after command | `if errorlevel ...` or read `ERRORLEVEL` in right context | `$LASTEXITCODE` for native; error handling for cmdlets | `CompletedProcess.returncode` or `check=True` |
| Actual null object type | Device `/dev/null` | Device `NUL` | `$null` is a language value and special redirection target | `os.devnull` picks appropriate name |

**The PowerShell column differs from the first two in stream model.** `Out-Null` operates on PowerShell success output, whereas `*> $null` covers redirectable PowerShell streams. When working with native applications, always verify actual behavior on the PowerShell version and OS in use.

## 17. WSL, Git Bash, Containers, and Compatibility Layers

It is not only "Windows vs Linux" that determines syntax; what also matters is **which shell and which program you are running**.

### Bash in WSL

Inside a Linux distribution in **WSL**, Bash follows normal POSIX/Unix rules:

~~~bash
printf '%s\n' hello > /dev/null
~~~

`/dev/null` belongs to WSL's Linux environment. Yet when invoking a native Windows program across interoperability boundaries, how the process opens pathnames and handles streams can depend on the runtime boundary; do not assume every Unix device is a Windows file.

### Git Bash/MSYS2 on Windows

Shells and tools running inside compatibility layers may support `/dev/null` as provided by their runtime. However, when passing pathnames to native Windows programs, **path translation rules** may differ. Check the actual program being invoked rather than relying solely on the shell accepting `>/dev/null`.

### Linux Containers

Standard Linux containers have `/dev/null` in `/dev`. However, a misconfigured image or special sandbox environment may lack the device or have improper permissions. When redirection fails, inspect the process environment itself; do not modify system devices without authorization and understanding of the deployment configuration.

### PowerShell on Linux/macOS

PowerShell still uses PowerShell syntax:

~~~powershell
Write-Output 'hello' *> $null
~~~

Even though `/dev/null` exists on Unix-like hosts, **`$null` remains a PowerShell value**, not automatically turned into a Unix device. Conversely, copying `cmd.exe`'s `>NUL` into PowerShell on Linux can produce unintended results (such as creating a file named `NUL`). Choose syntax based on **the shell and redirection target**, not merely the operating system name.

## 18. When Should You Not Discard stderr or stdout?

Discarding output is a useful tool, yet it carries costs:

- **Loss of diagnostics:** the program fails, and you no longer have the message explaining why.
- **Harder CI investigation:** logs lack errors, warnings, or reproduction details.
- **Masking partial failures:** a pipeline or directory scan can return incomplete data if errors are ignored.
- **Harder to observe side effects:** a program can still modify files, network, processes, or settings even when output is hidden.
- **Safety risks:** if output contains warnings about permissions, certificates, misconfigurations, or dangerous actions, discarding everything can prevent operators from noticing in time.

### Better Strategies When Quietness Is Needed Yet Diagnostics Matter

If stdout does not need to be shown yet stderr matters:

~~~bash
mytool --run > /dev/null
~~~

If you want to save errors to a file instead of hiding them:

~~~bash
mytool --run > /dev/null 2> error.log
status=$?
~~~

Here `error.log` is a **real file**; in Bash, `2> error.log` typically **creates or overwrites** old contents. Manage permissions, sensitive data, and log lifecycle; consider `2>> error.log` if appending matches the application's contract.

If you want to keep both stdout and stderr for investigation:

~~~bash
mytool --run > output.log 2> error.log
status=$?
~~~

In critical work, **exit codes and controlled logs** are usually far more helpful than total silence.

### Quiet Flags May Fit the Intent Better

Some programs offer `--quiet`, `-q`, `--silent`, or status-only check modes. These flags follow no universal rule: some tools keep stderr, some suppress progress bars, and some even alter exit status calculation.

Read the CLI's contract and pick **the flag suited to your goal**, rather than assuming `--quiet` is always equivalent to `> /dev/null 2>&1`.

## 19. Safe, Repeatable Practice Exercises

The Bash exercises below use only sample output, null devices, and common utilities. They **do not delete user data**. Run them in Bash on a Unix-like system.

### Exercise A — Observing Both Streams

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2'
~~~

**Observation:** The terminal normally displays both `OUT` and `ERR`, yet they come from **two separate streams**.

### Exercise B — Discard stdout, Keep stderr

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' > /dev/null
~~~

**Expected answer:** Only `ERR` is seen.

### Exercise C — Discard stderr, Keep stdout

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2> /dev/null
~~~

**Expected answer:** Only `OUT` is seen.

### Exercise D — Discard Both Streams and Check Status

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2; exit 7' > /dev/null 2>&1

result=$?
printf 'return=%s\n' "$result"
~~~

**Expected answer:** Neither `OUT` nor `ERR` appears; only `return=7`. Redirection does not change the executed program's exit code.

### Exercise E — Changing Redirection Order

~~~bash
bash -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 > /dev/null
~~~

**Expected answer:** `ERR` may still appear on the terminal because fd 2 copied the **old stdout target** before fd 1 switched to `/dev/null`.

### Exercise F — Null Device as stdin

~~~bash
wc -c < /dev/null
~~~

**Expected answer:** `0` bytes. The null device returns EOF immediately when read.

### Exercise G — PowerShell Discarding Only Success Output

~~~powershell
Write-Output 'DATA' | Out-Null
Write-Warning 'CAUTION'
~~~

**Expected answer:** `DATA` does not show, yet the warning can still display. `Out-Null` does not discard all streams by default.

### Exercise H — PowerShell Discarding Redirectable Streams

~~~powershell
& {
    Write-Output 'DATA'
    Write-Warning 'CAUTION'
} *> $null

Write-Output 'Finished'
~~~

**Expected answer:** Only `Finished` displays in normal contexts. That does not mean the code inside the script block did not execute.

### Exercise I — Python Discarding Output Yet Keeping Return Code

~~~python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; print('hidden'); sys.exit(3)"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

print(result.returncode)
~~~

**Answer:** Prints `3`; the text `hidden` is not sent to the terminal. This illustrates **discarding output while preserving status information**.

## 20. Common Misconceptions and Mistakes

| Claim or Symptom | Actual Cause | Resolution |
| --- | --- | --- |
| "No output means success." | Output was redirected; exit status is independent | Check `$?`, `$LASTEXITCODE`, `returncode` |
| "`2>&1` always turns off stderr." | It only copies fd 1's current target onto fd 2 | Choose the right redirection order |
| "`2>&1 >/dev/null` discards both." | Stderr attached to the **old** stdout target | Use `> /dev/null 2>&1` to discard both |
| "`/dev/null` is just like a normal empty file." | It is a special device | Use the device for a sink/EOF, a real file when keeping data |
| "`/dev/zero` is also EOF." | It produces zero bytes on read | Do not substitute for `/dev/null` |
| "`>NUL` works the same in Bash and PowerShell." | `NUL` is a `cmd.exe`/Windows device name; other shells have their own rules | Use syntax matching the shell |
| "PowerShell `$null` is an empty path." | `$null` is a language null value | Use `Out-Null` or PowerShell redirection |
| "`Out-Null` also discards all errors." | It receives success output; errors belong to another stream | Check `-ErrorAction` and separate redirection |
| "`*> $null` makes a command succeed." | It only redirects redirectable streams | Handle terminating errors and exit codes separately |
| "Hiding stderr makes pipeline output more reliable." | May hide errors causing incomplete data | Keep logs; check exit codes and `pipefail` if applicable |
| "Discarding logs erases secrets." | Secrets can remain in memory, other system outputs, or environment | Use proper secrets policies; do not treat `/dev/null` as secure erasure |

## 21. Key Takeaways

**`/dev/null`** on Unix-like systems is the **null device**: writes are discarded, and reads hit EOF immediately. In Bash, `> /dev/null` discards stdout, `2> /dev/null` discards stderr, and `> /dev/null 2>&1` discards both according to redirection order. **`2>&1 > /dev/null` is not equivalent** because stderr may still go to the terminal.

In **Windows Command Prompt**, the corresponding device name is `NUL`, commonly used as `>NUL 2>&1`. In **PowerShell**, `$null` is a special language value; `Out-Null` discards success output, and `*> $null` discards redirectable streams. When running **native** programs, still check `$LASTEXITCODE`. In **Python**, `subprocess.DEVNULL` and `os.devnull` select platform-compatible handling.

The null device is a **stream-routing** tool, **not an error-handling mechanism or proof of success**. In scripts, CI, and administrative tasks, decide intentionally which streams are discarded, which must be logged, and how the program's exit code is verified.