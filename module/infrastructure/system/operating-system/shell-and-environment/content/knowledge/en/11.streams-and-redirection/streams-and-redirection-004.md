# Redirecting stdout or stderr Separately

A command-line program can print normal results while also reporting warnings or errors. When all messages appear together in the terminal, it is easy to mistake them for a single data stream. **Redirecting stdout or stderr separately** lets you decide precisely what gets displayed, what gets saved to a file, and what gets passed to the next processing step.

This lesson belongs to the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. It focuses on Bash/POSIX shells, PowerShell, and Command Prompt: redirecting each channel separately, overwriting versus appending, discarding one stream, effects on pipelines and exit codes, and script patterns that can be automated safely and verified in CI/CD. Illustrative examples are designed to require no sensitive system data.

> **Goal:** To save only *results*, redirect stdout. To save only *diagnostics/errors*, redirect stderr. Do not merge the two streams unless machine-readable data or logging requirements call for it.

## 1. Three Basic Streams: stdin, stdout, stderr

For many processes, the three standard input/output channels are:

| File Descriptor | Name | Common Role |
| --- | --- | --- |
| `0` | `stdin` (standard input) | Source of input data |
| `1` | `stdout` (standard output) | Normal results |
| `2` | `stderr` (standard error) | Error messages, warnings, diagnostics |

Diagram:

```text
stdin (0) ----> [ Program ] ----> stdout (1) ----> terminal / file / pipe
                     |
                     +----------> stderr (2) ----> terminal / file
```

Both stdout and stderr can appear on **one terminal** because both are connected to the terminal at startup. Yet they are two distinct channels; the shell can change each channel's target independently.

In Bash:

```bash
printf 'RESULT: 3 records\n'
printf 'ERROR: missing input\n' >&2
```

- The first `printf` writes to stdout (descriptor 1).
- `>&2` on the second command routes `printf`'s output to descriptor 2.
- Both lines normally appear in the terminal, yet originate from different streams.

**Important distinction:** stderr does not necessarily mean a fatal error. An application may print progress or warnings to stderr and still return exit code `0`. Conversely, a program may return an error code without printing any content. **The exit code and stderr text are not the same thing.**

## 2. Bash/POSIX Shell: Redirecting stdout Only with `>`, `1>`

`>` is shorthand for `1>` when no other descriptor is specified:

```bash
printf 'ready\n' > output.log
printf 'ready\n' 1> output.log
```

Either command can **create a new file or overwrite an existing file's contents**. Do not test on important files. They redirect stdout only, leaving stderr unaffected.

Example of a program using both channels:

```bash
bash -c '
  printf "DATA: one row\n"
  printf "WARN: incomplete input\n" >&2
' > result.txt
```

Expected outcome:

- `result.txt` contains the line `DATA: one row`.
- `WARN: incomplete input` still appears on the terminal, because stderr was not redirected.

```text
command > result.txt

stdout (1) ----> result.txt
stderr (2) ----> terminal
```

### 2.1. `>>` and `1>>` Append stdout

```bash
printf 'first\n' > result.log
printf 'second\n' >> result.log
```

`result.log` contains `first` followed by `second`. `>>` appends, whereas `>` typically overwrites.

| Syntax | Channel | File-Opening Mode |
| --- | --- | --- |
| `command > out.txt` | stdout | Create or overwrite |
| `command 1> out.txt` | stdout | Create or overwrite |
| `command >> out.txt` | stdout | Create or append |
| `command 1>> out.txt` | stdout | Create or append |

## 3. Bash/POSIX Shell: Redirecting stderr Only with `2>`, `2>>`

Descriptor `2` is stderr. Saving only stderr:

```bash
bash -c '
  printf "RESULT: operation complete\n"
  printf "ERROR: example warning\n" >&2
' 2> errors.txt
```

Outcome:

- `RESULT: operation complete` still appears on the terminal.
- `errors.txt` contains only `ERROR: example warning`.
- Stdout is not automatically written into `errors.txt`.

```text
command 2> errors.txt

stdout (1) ----> terminal
stderr (2) ----> errors.txt
```

Use `2>>` when appending stderr:

```bash
bash -c 'printf "ERROR: first\n" >&2' 2> errors.log
bash -c 'printf "ERROR: second\n" >&2' 2>> errors.log
```

| Syntax | Effect |
| --- | --- |
| `2> errors.log` | Create or overwrite stderr file |
| `2>> errors.log` | Create or append stderr |
| `1> output.log` | Change only stdout target |
| `1>> output.log` | Append only stdout |

**Easy to confuse:** `2>file` is syntax redirecting descriptor 2, not a filename prefixed with `2`.

### 3.1. Succeeding Commands Can Still Write stderr

```bash
bash -c '
  printf "Progress: 50 percent\n" >&2
  printf "data\n"
  exit 0
' 2> diagnostic.log
printf 'Exit code: %s\n' "$?"
```

`diagnostic.log` contains the progress message, yet the exit code remains `0`. You should not determine "job failed" solely because the stderr file is non-empty.

## 4. Saving stdout and stderr to Two Independent Files

Attach each descriptor to its own destination:

```bash
bash -c '
  printf "DATA: one record\n"
  printf "WARN: example diagnostic\n" >&2
' 1> stdout.log 2> stderr.log
```

`stdout.log` contains only stdout data; `stderr.log` contains stderr diagnostics.

```text
            +---- stdout (1) ------> stdout.log
[ command ]
            +---- stderr (2) ------> stderr.log
```

You can write this more concisely:

```bash
command > stdout.log 2> stderr.log
```

**Attention:** `>` notations open target files before the program runs, so an existing file can be **emptied** even if the command subsequently fails. Use new demo filenames or pick append mode according to your retention policy.

### 4.1. Example Where Results Can Be Read Back

The following command **creates/overwrites** two files in the current directory; practice only where no important files share those names:

```bash
bash -c '
  printf "apple\nbanana\n"
  printf "WARN: sample\n" >&2
' > demo.out.txt 2> demo.err.txt

printf 'stdout file:\n'
cat demo.out.txt

printf 'stderr file:\n'
cat demo.err.txt
```

File contents:

```text
demo.out.txt:
apple
banana

demo.err.txt:
WARN: sample
```

If you need continuous logging across multiple runs:

```bash
bash -c 'printf "OK\n"; printf "WARN\n" >&2' >> demo.out.txt 2>> demo.err.txt
```

Saving the two streams to two files **does not guarantee chronological synchronization** between lines, because each channel may have different buffering and write schedules. If event correlation is needed, the application should include timestamps or request IDs.

## 5. Discarding One Stream While Keeping the Other on Unix

On Unix, `/dev/null` is a device that accepts and discards data written to it. Use it when you want to keep only one channel.

**Discard stdout while still showing stderr:**

```bash
bash -c '
  printf "DATA: ignored\n"
  printf "ERROR: visible\n" >&2
' > /dev/null
```

**Discard stderr while still seeing stdout:**

```bash
bash -c '
  printf "DATA: visible\n"
  printf "ERROR: ignored\n" >&2
' 2> /dev/null
```

**Discard both:**

```bash
bash -c '
  printf "DATA\n"
  printf "ERROR\n" >&2
' > /dev/null 2>&1
```

| Goal | Bash/POSIX Shell |
| --- | --- |
| Discard stdout, keep stderr | `command > /dev/null` |
| Discard stderr, keep stdout | `command 2> /dev/null` |
| Discard both | `command > /dev/null 2>&1` |
| Save stdout, discard stderr | `command > out.txt 2> /dev/null` |
| Save stderr, discard stdout | `command > /dev/null 2> errors.txt` |

**Caution:** Hiding stderr can lose diagnostics. It does not fix the program's exit code:

```bash
bash -c '
  printf "Fatal condition\n" >&2
  exit 7
' 2> /dev/null

code=$?
printf 'Exit code: %s\n' "$code"
```

Here you still see `Exit code: 7`, even though stderr output was discarded. In CI, always handle failure status instead of just making the log look "clean".

## 6. `2>&1` Duplicates a Descriptor Target, Not Splits Streams

The syntax:

```bash
command > combined.log 2>&1
```

means:

1. `> combined.log` redirects stdout to the file.
2. `2>&1` makes stderr **copy stdout's current target**.
3. Both streams write into the file.

If you want **two separate files**, use:

```bash
command > out.log 2> err.log
```

and do not use `2>&1`.

### 6.1. Redirection Order Is Critical

These two commands are not equivalent:

```bash
command > combined.log 2>&1
command 2>&1 > out.log
```

In the second command, stderr is copied to the **original stdout target** (typically the terminal) before stdout switches to `out.log`.

```text
> combined.log 2>&1          2>&1 > out.log

stdout ---> combined.log      stdout ---> out.log
stderr ---> combined.log      stderr ---> terminal (old stdout target)
```

The shell processes redirections in **left-to-right order**. Duplicating a descriptor does not create a "permanently following" link to future changes.

### 6.2. `1>&2` and `>&2` Send Messages to stderr

```bash
printf 'DIAGNOSTIC\n' 1>&2
printf 'ERROR: failed validation\n' >&2
```

`1>&2` copies stderr's target onto the command's stdout. In many shells, `>&2` is a common shorthand so a `printf` statement emits an error message.

**Distinguish direction:** `2>&1` routes stderr to follow stdout; `1>&2` routes stdout to follow stderr.

## 7. Pipelines Forward Only stdout to the Next Program

In Bash/POSIX shells:

```bash
producer | consumer
```

normally **producer's stdout** connects to **consumer's stdin**. Producer's stderr still goes to the terminal or whatever stderr destination was configured.

```bash
bash -c '
  printf "alpha\nbeta\n"
  printf "WARN: sample\n" >&2
' | grep alpha
```

- `grep` receives stdout data and prints only `alpha`.
- `WARN: sample` from stderr still appears on the terminal, unfiltered by `grep`.
- You preserve purity of the data stream for the downstream step.

To **filter stdout while saving stderr separately**:

```bash
bash -c '
  printf "alpha\nbeta\n"
  printf "WARN: sample\n" >&2
' 2> errors.log | grep alpha
```

Here `grep` receives only stdout via the pipe; `errors.log` contains only stderr.

### 7.1. Intentionally Merging Before a Pipe

```bash
bash -c '
  printf "DATA: alpha\n"
  printf "ERROR: beta\n" >&2
' 2>&1 | grep 'DATA'
```

`2>&1` causes both stdout and stderr to pass into the pipe. This is useful if you **intentionally search a combined log**, yet unsuitable if the consumer expects JSON, CSV, or a specific machine-readable format.

**Trap:** Filtering a pipeline so only `DATA` lines remain does not mean the source application emitted no errors. It only shows the filter dropped the other lines.

### 7.2. A Pipeline's Exit Status Does Not Automatically Reflect Every Command

By default in many shells, a pipeline's exit code is the code of the **last command**, not necessarily the producer.

```bash
bash -c 'printf "producer failed\n" >&2; exit 7' | cat
printf 'Pipeline exit code: %s\n' "$?"
```

If `cat` succeeds, the pipeline can return `0` even though producer returned `7`. This is a **pipeline exit-code** issue, not a bug in stderr redirection.

In Bash, `pipefail` helps the pipeline report component failures:

```bash
(
  set -o pipefail
  bash -c 'printf "producer failed\n" >&2; exit 7' | cat
  printf 'With pipefail: %s\n' "$?"
)
```

`pipefail` returns the status of the rightmost failing command, or `0` if all succeed. It is not a mandatory feature of every POSIX `sh`. When you need **each component's** code in Bash, read the `PIPESTATUS` array immediately after the pipeline; another executed command can overwrite that array.

## 8. Redirecting a Command Group or Function

Instead of repeating redirection on every statement, attach it to the whole group:

```bash
{
  printf 'step 1\n'
  printf 'step 2\n'
  printf 'WARN: sample\n' >&2
} > group.out.log 2> group.err.log
```

All stdout from the group goes to `group.out.log`; stderr goes to `group.err.log`, unless a command inside the group explicitly overrides its channel.

Bash functions can also be invoked with a redirection for the entire function:

```bash
run_check() {
  printf 'RESULT: complete\n'
  printf 'WARN: cache incomplete\n' >&2
}

run_check > check.out.log 2> check.err.log
```

This keeps logging rules **at the function boundary** rather than scattered across statements inside.

### 8.1. Subshells Limit the Scope of Changes

```bash
(
  printf 'inside\n'
  printf 'inside warning\n' >&2
) > isolated.out.log 2> isolated.err.log

printf 'Outside: back to original stdout\n'
```

Only the `( ... )` group is redirected. The final command continues writing to the parent shell's normal stdout.

Do not casually use `exec >file` or `exec 2>file` inside an interactive shell session: they can **permanently change descriptors for the whole shell**. For learning and simple scripts, attaching redirection directly to a command, group, or subshell is easier to control.

## 9. When the Shell Fails to Open a Log File

Redirection can fail **before the main program runs**, for instance if the destination directory does not exist or the user lacks write permission:

```bash
# Example failure if destination directory does not exist:
command > ./missing-directory/output.log
```

In this case, the error message may be generated by **the shell opening the file**, not by `command`. Thus, verifying log directories and write permissions is part of environment preparation.

When implementing logging:

- Define clearly which files **overwrite per run** and which **append history**.
- Do not redirect stdout to a file that is also an **important input** to the program about to run: `>` can empty the file before the application reads it.
- Log files may contain paths, account info, or secrets; apply appropriate read permissions and avoid logging sensitive values unnecessarily.
- Multiple processes appending to the same file can interleave records; if strict ordering matters, use a synchronized logging mechanism.
- Bash's `set -o noclobber` (equivalent to `set -C`) can prevent certain accidental overwrites with `>`, yet does not replace permission checks or prevent all race conditions.

**Principle:** routing the right stream and preserving error codes matters more than merely stopping messages from showing in the terminal.

## 10. PowerShell: stdout Corresponds to Success Stream, stderr to Error Stream

PowerShell uses a richer **stream** system than Bash. In PowerShell, you can distinguish:

| PowerShell Stream Number | Name | Common Examples |
| --- | --- | --- |
| `1` | Success | `Write-Output`, cmdlet output objects |
| `2` | Error | `Write-Error`, cmdlet errors |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` |
| `5` | Debug | `Write-Debug` |
| `6` | Information | `Write-Information` and `Write-Host` messages in modern PowerShell |

For **native applications**, stdout and stderr of the external process are handled by PowerShell and routed to the relevant streams. However, **PowerShell streams can hold objects**, not merely text bytes like a Unix file descriptor; how errors are formatted when written to a file may differ from what the native program actually wrote.

### 10.1. Redirecting Only the Success Stream to a File

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 1> ps.out.txt
```

- `ps.out.txt` receives data from the **success stream** (stream 1).
- The error from `Write-Error` still goes to the **error stream**, typically appearing in the terminal.
- Objects are converted to text when written to a file with the `>` operator.

Writing `> ps.out.txt` is equivalent to `1> ps.out.txt` for the success stream in common cases.

### 10.2. Redirecting Only the Error Stream to a File

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 2> ps.err.txt
```

`RESULT: one record` is still sent to the success stream, while `ps.err.txt` receives formatted errors from the error stream. The error file may include **additional ErrorRecord information**, not necessarily a line identical to the string passed to `Write-Error`.

### 10.3. Saving Both Streams to Two Different Files

```powershell
& {
    Write-Output 'RESULT: one record'
    Write-Error 'ERROR: sample diagnostic' -ErrorAction Continue
} 1> ps.out.txt 2> ps.err.txt
```

The example creates or overwrites two files. It demonstrates the same goal of separating results from errors as in Bash, yet PowerShell objects and file formatting behave differently.

| Goal | PowerShell |
| --- | --- |
| Save success stream | `command 1> output.txt` |
| Save error stream | `command 2> errors.txt` |
| Save both streams separately | `command 1> output.txt 2> errors.txt` |
| Append success stream | `command 1>> output.txt` |
| Append error stream | `command 2>> errors.txt` |

**Attention:** `Write-Warning` goes to the **warning stream (3)**, not the error stream (2). If a command writes a warning and you only use `2>`, the warning will normally still appear depending on display settings and PowerShell session configuration.

## 11. PowerShell: Discarding Streams and Intentionally Merging Streams

PowerShell uses `$null` in redirection syntax when you want to **discard output**.

Discard only the success stream, keep the error stream:

```powershell
& {
    Write-Output 'DATA: discard this'
    Write-Error 'ERROR: keep this' -ErrorAction Continue
} 1> $null
```

Discard only the error stream, keep the success stream:

```powershell
& {
    Write-Output 'DATA: keep this'
    Write-Error 'ERROR: discard this' -ErrorAction Continue
} 2> $null
```

In PowerShell, you can use:

```powershell
# Discard only stream 2:
Get-Item -LiteralPath '.\missing-file-example' 2> $null

# Discard all redirectable streams (1..6) of the command:
Get-Item -LiteralPath '.\missing-file-example' *> $null
```

`*>` is PowerShell syntax for **all redirectable streams**, not POSIX shell syntax. Do not confuse it with `2>`, because `2>` only affects the error stream.

### 11.1. `Out-Null` and `2> $null` Redirection Are Not the Same

```powershell
Get-ChildItem -LiteralPath '.' | Out-Null
```

`Out-Null` discards objects from the **success pipeline**, yet does not imply all error/warning/information streams are discarded too. If you need to discard only the error stream, `2> $null` expresses that intent more clearly.

**Limitation:** using `-ErrorAction SilentlyContinue` on a cmdlet **controls the error behavior of that cmdlet itself**, rather than being an equivalent file-descriptor redirection in every scenario. It can change error handling; choose according to intent.

### 11.2. `2>&1` and `*>` Differ

In PowerShell:

```powershell
& {
    Write-Output 'RESULT'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1
```

`2>&1` sends the **error stream** into the **success stream**. With PowerShell commands, the result can contain an **ErrorRecord or related object** rather than just plain text strings. When you need both streams separate for processing, do not merge them beforehand.

If you want to save multiple streams to one file using PowerShell's feature:

```powershell
& {
    Write-Output 'RESULT'
    Write-Warning 'WARN'
    Write-Error 'ERROR' -ErrorAction Continue
} *> ps.all.log
```

`*>` includes all redirectable PowerShell streams, not just success and error. Do not use it inadvertently when success logs must remain clean for machine consumption.

### 11.3. Do Not Equate Errors and PowerShell Exit Codes

`Write-Error` typically generates a **non-terminating error** by default, while `throw` alters control flow with a terminating error. For native programs, the exit code is reflected in `$LASTEXITCODE`.

Example of a child PowerShell process returning code 5:

```powershell
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Path
& $pwshExe -NoProfile -Command 'exit 5' 2> $null
Write-Output ("Native process exit code: {0}" -f $LASTEXITCODE)
```

The example requires `pwsh` in `PATH`. The stderr stream may be empty, yet `$LASTEXITCODE` is still `5`. Using `2> $null` does not turn the native process status into success.

For PowerShell scripts called by CI, define the error-reporting mechanism clearly using `throw`, `exit`, and runner rules; never use the presence of text in `ps.err.txt` as the sole criterion.

## 12. PowerShell: Differences When Redirecting Native Data to a File

In PowerShell, the `>` operator normally converts **PowerShell objects to text** through its file-output mechanism. PowerShell version and data source type can affect encoding, formatting, and byte preservation.

A few principles:

- Do not assume a file written with `>` from a **PowerShell cmdlet** has the same text format as a file written by Bash from a native program.
- Windows PowerShell 5.1 and PowerShell 7 differ in default encodings when writing files; do not infer one encoding for all environments.
- In PowerShell 7.4 and later, redirecting stdout of a **native application** directly to a file can preserve bytes instead of forcing text conversion as before. That behavior does not mean every pipeline and every error stream is a raw byte stream.
- If transporting **binary data** via stdout, use a byte-preserving file-writing mechanism verified for the target PowerShell version; `2>` for errors/diagnostics does not replace a binary data interface.

**Distinction:** this lesson teaches **choosing which channel is redirected**, whereas record formatting, encoding, and byte fidelity are additional requirements that must be specified when building real pipelines.

## 13. Command Prompt: `>`, `1>`, `2>`, and `NUL`

Command Prompt (`cmd.exe`) also uses descriptors `1` for stdout and `2` for stderr for many programs.

Batch file example:

```bat
@echo off

echo RESULT: one row > cmd.out.txt
echo ERROR: sample diagnostic 1>&2
```

The first line writes to `cmd.out.txt`; the second sends the message to stderr via `1>&2`.

To redirect only stderr of a command:

```bat
some-command 2> cmd.err.txt
```

`some-command` is only a placeholder name; replace it with a real command when practicing. That statement redirects **stderr** to the file while stdout keeps its original target.

### 13.1. CMD Group Emitting Two Streams for Testing

The example below creates or overwrites two files in the current directory:

```bat
@echo off
(
  echo RESULT: two records
  echo ERROR: synthetic diagnostic 1>&2
) 1> cmd.out.txt 2> cmd.err.txt

type cmd.out.txt
type cmd.err.txt
```

The final `type` commands illustrate reading the files back. Two separate files for data and errors resemble Bash, yet CMD has its own rules for `%`, `^`, quotes, and parenthesized block parsing.

### 13.2. `>>` and `2>>` in CMD

```bat
echo first result 1> cmd.out.log
echo second result 1>> cmd.out.log

echo first diagnostic 2> cmd.err.log 1>&2
echo second diagnostic 2>> cmd.err.log 1>&2
```

Because `echo` normally writes to stdout, the diagnostic example needs `2> cmd.err.log` **before** `1>&2` so `echo`'s output connects to the new stderr target. If reversed to `1>&2 2> cmd.err.log`, descriptor 1 copies the old stderr target (usually the terminal), so the file may not receive the expected `echo` line. In real batch scripts, redirecting a **whole command group** as in section 13.1 also avoids ordering mistakes.

### 13.3. Discarding a Stream on Windows with `NUL`

CMD uses the `NUL` device, **not `/dev/null`** as on Unix.

```bat
REM Discard stdout, still display stderr:
some-command >NUL

REM Discard stderr, still display stdout:
some-command 2>NUL

REM Discard both:
some-command >NUL 2>&1

REM Save stdout, discard stderr:
some-command > cmd.out.txt 2>NUL

REM Save stderr, discard stdout:
some-command >NUL 2> cmd.err.txt
```

These lines are syntax patterns; replace `some-command` with an appropriate program before running.

### 13.4. `2>&1` in CMD Still Requires Watching Order

```bat
some-command > combined.log 2>&1
some-command 2>&1 > output.log
```

The first form directs both channels to `combined.log`; the second form **is not equivalent** because stderr copies stdout's target before stdout switches to `output.log`. This is the same descriptor principle as in Bash, even though CMD's overall parser has its own details.

## 14. Comparison Table: Bash, PowerShell, CMD

| Goal | Bash/POSIX Shell | PowerShell | CMD |
| --- | --- | --- | --- |
| Save stdout/success only | `cmd > out.log` | `cmd 1> out.log` | `cmd 1> out.log` |
| Save stderr/error only | `cmd 2> err.log` | `cmd 2> err.log` | `cmd 2> err.log` |
| Save both channels separately | `cmd >out.log 2>err.log` | `cmd 1>out.log 2>err.log` | `cmd 1>out.log 2>err.log` |
| Append stdout/success | `cmd >>out.log` | `cmd 1>>out.log` | `cmd 1>>out.log` |
| Append stderr/error | `cmd 2>>err.log` | `cmd 2>>err.log` | `cmd 2>>err.log` |
| Discard stdout/success | `cmd >/dev/null` | `cmd 1>$null` | `cmd >NUL` |
| Discard stderr/error | `cmd 2>/dev/null` | `cmd 2>$null` | `cmd 2>NUL` |
| Merge stderr into stdout | `cmd 2>&1` | `cmd 2>&1` | `cmd 2>&1` |
| Discard all PowerShell streams | No equivalent syntax for all stream types | `cmd *>$null` | No corresponding PowerShell streams |

`cmd` in the table is a **placeholder**, not necessarily the `cmd.exe` program. When porting examples between shells, substitute the proper null device and understand the difference between **PowerShell success/error streams** and **byte descriptors of native processes**.

## 15. Exit Codes: Do Not Let Redirection Mask Success/Failure Decisions

Redirection syntax routes data, **not determine success**.

Bash:

```bash
bash -c '
  printf "RESULT\n"
  printf "ERROR\n" >&2
  exit 5
' > run.out.log 2> run.err.log

status=$?
printf 'Exit status: %s\n' "$status"
```

`status` is the exit code of the child Bash process just run; the log files stay separate. If using pipelines, consider `pipefail` or individual command codes rather than relying only on `$?` after the consumer.

PowerShell with a **native executable**:

```powershell
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Path

& $pwshExe -NoProfile -Command 'Write-Output "RESULT"; [Console]::Error.WriteLine("ERROR"); exit 5' 1> run.out.log 2> run.err.log
$exitCode = $LASTEXITCODE

Write-Output ("Exit status: {0}" -f $exitCode)
```

This pattern requires `pwsh`. `$LASTEXITCODE` is for exit codes of **native applications**; PowerShell `Write-Error` errors inside the same session follow separate handling rules and do not automatically set an equivalent native exit code.

CMD:

```bat
@echo off
cmd /d /c "exit /b 5" 2>NUL
echo Exit status: %ERRORLEVEL%
```

In CMD, read `%ERRORLEVEL%` **immediately after** the command you want to measure. With parenthesized blocks and delayed expansion, variable expansion timing must also be considered; you cannot copy Bash's `$?` pattern blindly to CMD.

### 15.1. When Redirection Itself Fails

If the shell cannot open `run.err.log` due to permissions, path, or quota, the target command may **not have started running**. The status then reflects a redirection-setup failure, not necessarily an application error. Diagnose logging infrastructure separately and do not blindly interpret a code as an "application bug".

## 16. Bash Script Pattern Separating Data and Error Logs While Preserving Exit Codes

A CI step may need to save stdout for machine reading, save stderr for diagnostics, and **report failure accurately** to the runner.

Example simulating a failing task with safe data:

```bash
#!/usr/bin/env bash

out_file='./job.stdout.log'
err_file='./job.stderr.log'

# Run only in a test directory:
# both files above will be created or overwritten.
if bash -c '
  printf "item-1\nitem-2\n"
  printf "ERROR: simulated failure\n" >&2
  exit 4
' > "$out_file" 2> "$err_file"; then
  status=0
else
  status=$?
fi

printf 'stdout saved to: %s\n' "$out_file"
printf 'stderr saved to: %s\n' "$err_file"
printf 'job exit status: %s\n' "$status"

if (( status != 0 )); then
  printf 'Job failed. Inspect stderr log.\n' >&2
  exit "$status"
fi

printf 'Job completed.\n'
```

Key takeaways:

1. `> "$out_file"` and `2> "$err_file"` specify **two separate files**, without merging streams.
2. `if ...; then ... else status=$?` captures the **exit code right inside the failure branch**. Do not write `if ! command; then status=$?` expecting `$?` to still hold the original code; `!` inverts the condition and status.
3. Stdout results are **not polluted** with task error lines.
4. The script reports the demo step's code `4` to CI and writes a concise notice to stderr.
5. In this exercise, `job.stdout.log` and `job.stderr.log` may be overwritten; on real systems, select an appropriate log directory and rotation policy.

For a real program, replace the `bash -c` block with the executable and exact arguments, e.g. `"$tool_exe" "$input_file"` if supported by the program. Avoid turning user data into code strings via `eval`.

## 17. Safe and Inspectable Logging

Separating stdout/stderr is useful, yet reliable logging also requires policy:

- **Data or logs?** If stdout is JSON or CSV, do not write progress messages into it. Send progress or diagnostics to stderr or the application's dedicated logging mechanism.
- **Security:** Stderr may contain paths, arguments, tokens, or file contents. Do not automatically upload all stderr to public systems; inspect and redact sensitive data.
- **File permissions:** Log files should be created in a location writable by the runner account and readable under least-privilege principles.
- **Overwrite or append:** `>` fits per-run output; `>>` fits historical logs when size-retention rules exist.
- **Multiple processes:** Do not assume lines from two processes appending to the same file will be contiguous and strictly ordered; if ordering matters, use a concurrency-capable logger.
- **Buffering:** Stdout connected to a pipe/file may be buffered differently from stdout attached to a terminal. Observed ordering between the two streams can change.
- **Exit code:** Always inspect the exit code or shell error rules; do not infer success simply from an empty stderr.
- **Data integrity:** PowerShell and native executables differ in stream types/encoding; if transferring binary data, choose a byte-preserving write approach.

### 17.1. When Should You Merge Both Streams?

Merging via `2>&1` or its PowerShell counterpart can be useful when a logging system **accepts only one channel** and you want a fairly complete transcript for human reading.

Yet in a data-processing system:

```text
stdout: {"result": 42}
stderr: WARNING: cache was cold
```

If mixed into one stream, the output is **no longer a valid JSON document**. Therefore, when the consumer requires JSON, CSV, numeric lines, or a specific protocol, **keep stdout clean** and redirect stderr separately.

### 17.2. Testing with a Program Emitting Both Streams Instead of Real Data

A safe Bash test snippet:

```bash
bash -c '
  printf "OK: test stdout\n"
  printf "WARN: test stderr\n" >&2
'
```

This is a **fileless** test. Try each variant—`> /dev/null`, `2> /dev/null`, `1> new-output.txt`, `2> new-error.txt`—to observe independently. Testing on **new files in a permitted directory** avoids data loss from truncation.

## 18. Troubleshooting When Redirecting Streams Separately

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Errors still show despite `> output.log` | Only stdout was redirected; stderr remains on terminal | Use `2> error.log` to isolate errors |
| No stdout seen, yet error messages appear | Used `> /dev/null` or `1> $null` | Verify correct descriptor and shell |
| Stderr file is empty yet job failed | Application returned error code without writing stderr | Check `$?`, `$LASTEXITCODE`, `%ERRORLEVEL%` |
| Stderr file has content yet job succeeded | Application uses stderr for warnings/progress | Check application contract and exit code |
| `2>&1 >out.log` does not save errors to file | Redirection order misses intent | Use `>out.log 2>&1` if merging is desired |
| Both log files get mixed | `2>&1` was used somewhere else | Change to `1>out.log 2>err.log` |
| Pipeline receives error messages as data | Merged stderr into stdout before `|` | Keep `2>err.log` separate before pipeline |
| Bash pipeline returns 0 despite producer failure | Default exit code belongs to last command | Use `pipefail` if Bash and that rule is needed |
| CMD does not recognize `/dev/null` | Wrong OS null device | Use `NUL` in CMD |
| PowerShell `Write-Warning` still prints after `2>` | Warning belongs to stream 3 | Handle appropriate stream; do not treat warning as error stream |
| PowerShell error file has extra metadata | ErrorRecord is formatted/object-based, not simply one line | Choose appropriate structured formatting/logging |
| Command does not run after adding `>file` | Could not open target; missing permissions/directory | Check target file and runner permissions |
| Log erased on every run | Used `>` instead of `>>` | Choose append or a new filename as required |

**Debugging reminder:** ask in sequence: "Which descriptor/stream does this data come from?", "Which shell is parsing the redirection syntax?", "Did the target open successfully?", and "Which command's exit code is being checked?".

## 19. Practice Exercises and Answers

### Exercise A — Saving Only stdout in Bash

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' > lesson.out.txt
```

**Question:** Which line appears on the terminal, and which is in the file?

**Answer:** `lesson.out.txt` contains `DATA`. `WARN` is still displayed on the terminal because stderr's target was not changed. The command **creates or overwrites** the demo file; run only in a test directory.

### Exercise B — Saving Only stderr

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' 2> lesson.err.txt
```

**Answer:** stdout prints `DATA` on the terminal; `lesson.err.txt` contains `WARN`. `2>` does not change stdout's target.

### Exercise C — Two Independent Files

```bash
bash -c 'printf "OK\n"; printf "ERROR\n" >&2' > lesson.out.txt 2> lesson.err.txt
```

**Answer:** `OK` in `lesson.out.txt`, `ERROR` in `lesson.err.txt`. Both files can be overwritten before the application runs.

### Exercise D — Discarding Only stdout

```bash
bash -c 'printf "DATA\n"; printf "WARN\n" >&2' >/dev/null
```

**Answer:** Only `WARN` is seen on the terminal; `DATA` is discarded. There is no reason to expect the exit code to change merely from using `/dev/null`.

### Exercise E — Order of `2>&1`

Compare:

```bash
bash -c 'printf "OK\n"; printf "WARN\n" >&2' > merged.txt 2>&1
bash -c 'printf "OK\n"; printf "WARN\n" >&2' 2>&1 > stdout-only.txt
```

**Answer:** The first statement saves both streams into `merged.txt`. The second saves stdout into `stdout-only.txt`, while stderr goes to the original stdout target (usually the terminal). Therefore, **redirection order cannot be swapped freely**.

### Exercise F — Does stderr Flow Through a Pipeline?

```bash
bash -c 'printf "alpha\nbeta\n"; printf "WARN\n" >&2' | grep alpha
```

**Answer:** `grep` filters stdout and prints `alpha`; `WARN` remains on stderr, usually appearing on the terminal. The `|` symbol does not pass producer's stderr into consumer's stdin by default.

### Exercise G — PowerShell Success and Error

```powershell
& {
    Write-Output 'OK'
    Write-Error 'example error' -ErrorAction Continue
} 1> ps.good.txt 2> ps.bad.txt
```

**Answer:** `ps.good.txt` contains the success output; `ps.bad.txt` contains the error record formatted by PowerShell. Error file content may be more than a simple text string. Files may be created/overwritten.

### Exercise H — Is the Warning Stream the Error Stream?

```powershell
& {
    Write-Output 'OK'
    Write-Warning 'attention'
} 2> ps.errors.txt
```

**Answer:** `Write-Warning` emits messages on **stream 3**, so `2>` is not how to redirect the warning stream separately. To handle warnings, check parameters or redirection corresponding to stream 3.

### Exercise I — CMD Discarding stderr

```bat
REM Example syntax:
some-command 2>NUL
```

**Answer:** CMD discards `some-command`'s stderr while stdout follows its original target. `NUL` is Windows' null device, not `/dev/null`. Replace the placeholder program name before practicing.

### Exercise J — Having stderr Does Not Mean Non-Zero Exit Status

```bash
bash -c 'printf "Progress\n" >&2; exit 0' 2> progress.log
printf 'status=%s\n' "$?"
```

**Answer:** `progress.log` has content, yet the exit code is `0`. Having stderr messages and a success status **do not contradict each other**.

## 20. Self-Check Questions

1. **What are file descriptors `1` and `2` usually?** `1` is stdout, `2` is stderr.
2. **Which stream does `> out.log` affect?** Stdout, equivalent to `1> out.log` in many shells.
3. **Does `2> err.log` send stdout into the error file?** No. It only redirects stderr.
4. **How does `>>` differ from `>`?** `>>` appends, whereas `>` typically overwrites.
5. **To split two streams into two files, what do you use in Bash?** `command >out.log 2>err.log`.
6. **Why does `2>&1` not mean "save stderr only"?** It copies the current stdout target onto stderr, so it usually merges both streams.
7. **Is `command 2>&1 >out.log` the same as `command >out.log 2>&1`?** No; order changes stderr's target.
8. **On Unix, how do you discard stderr?** `command 2>/dev/null`.
9. **On CMD, how do you discard stderr?** `command 2>NUL`.
10. **Which stream does PowerShell `Write-Warning` belong to by default?** Warning stream, number `3`.
11. **Which stream does PowerShell `Write-Error` belong to?** Error stream, number `2`.
12. **Does `Out-Null` in PowerShell automatically discard all streams?** No; it typically handles success pipeline data, not all messages.
13. **In Bash, which stream does pipe `|` pass from the producer?** Stdout by default.
14. **Why can a job with an empty stderr file still fail?** Failure can be reflected in the exit code without an stderr message.
15. **Why can a Bash pipeline return 0 even if producer returned 7?** Default rule takes the last command's status; `pipefail` can be used when appropriate.
16. **When is PowerShell's `$LASTEXITCODE` normally used?** To read the most recent native program's exit code.
17. **When redirection fails to open the target file, is the program guaranteed to have run?** No, the error can occur during the shell's redirection-setup step.
18. **Does a non-empty stderr file necessarily mean the job errored?** No; an application can send warnings/progress to stderr and still succeed.

## 21. Pre-Deployment Checklist

- [ ] Verified the command writes **data** to stdout and **diagnostics** to stderr per contract?
- [ ] Identified which shell will run the script: Bash/POSIX, PowerShell, or CMD?
- [ ] Used the right `1>`, `2>`, `1>>`, and `2>>` for the desired channel?
- [ ] Decided whether log files **overwrite** or **append**?
- [ ] If two separate files are needed, avoided accidentally using `2>&1` to mix them?
- [ ] If merging streams, verified the **left-to-right order** of redirections?
- [ ] In pipelines, ensured the consumer receives only expected data?
- [ ] Checked exit codes and error-handling rules suited to each shell?
- [ ] Chosen the right null device: `/dev/null` (Unix), `NUL` (CMD), or `$null` (PowerShell)?
- [ ] Distinguished PowerShell's error stream (2) from warning/information streams (3, 6)?
- [ ] Considered encoding and formatting when redirecting PowerShell objects or native stdout to files?
- [ ] Protected log directories, permissions, and sensitive content?
- [ ] Tested with a program emitting both stdout and stderr in the exact target CI runner/environment?

**Remember:** Redirecting stdout or stderr separately keeps **machine-readable data** apart from **diagnostic messages**. On Bash/POSIX and CMD, `>`/`1>` redirects stdout, `2>` redirects stderr, and `>>`/`2>>` append. PowerShell also supports stream numbers 1 and 2, yet adds warning, verbose, debug, and information streams. Always distinguish **channel redirection**, **stream merging**, and **exit codes**; purposeful logging makes scripts easier to verify, debug, and automate safely.