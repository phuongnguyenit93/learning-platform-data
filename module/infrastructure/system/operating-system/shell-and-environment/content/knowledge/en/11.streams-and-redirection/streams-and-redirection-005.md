# Redirection Order and Descriptor Duplication

## 1. Why Does Swapping Two Redirection Operators Change the Result?

Consider two Bash commands targeting the same program:

```bash
command > combined.log 2>&1
command 2>&1 > stdout.log
```

Both contain `>` and `2>&1`, yet they are **not equivalent**. The first command sends both stdout and stderr into `combined.log`. The second sends stdout into `stdout.log`, while stderr still points to wherever **stdout was pointing when `2>&1` was applied**—normally the terminal, though it could also be a pipe or file already set up by a parent process.

This is not a quoting bug. It stems from Bash's rule of processing **redirections from left to right**, and `2>&1` **copying the descriptor target at processing time** rather than creating a link that automatically follows all future changes.

This lesson belongs to the **Streams and Redirection** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. On the journey to mastering the command-line environment through shells, paths, quoting, environment variables, pipelines, exit codes, scripts, processes, and Bash/PowerShell, understanding this mechanism helps create proper logs, avoid losing errors, and accurately verify each command's effect.

After this lesson, you will be able to:

- Distinguish descriptors `0` (stdin), `1` (stdout), and `2` (stderr) from the data flowing through them.
- Read `>file`, `2>file`, `2>&1`, `1>&2`, `3>file`, `<&`, `>&-`, and append forms accurately.
- Predict outcomes from **redirection order** when combining files, pipes, commands, and command groups.
- Explain how duplicating a descriptor differs from reopening the same file or "merging two streams" in PowerShell.
- Use auxiliary descriptors to save and restore stdout/stderr when needed without unintentionally altering the terminal.
- Write examples to capture logs, verify exit codes, and separate normal data from error messages.
- Recognize the differing boundaries among Bash/POSIX shells, PowerShell, and `cmd.exe`.

## 2. Starting with the stdin, stdout, stderr Model

Each Unix-style process usually has three standard **file descriptors** inherited or configured before the program runs:

| FD | Name | Common Purpose | If Unredirected in Terminal |
|---|---|---|---|
| `0` | Standard input, stdin | Input data | Receives data from terminal or parent-supplied source |
| `1` | Standard output, stdout | Primary results | Displayed to terminal or collected by parent process |
| `2` | Standard error, stderr | Error/diagnostic messages | Displayed to terminal or collected by parent process |

A **descriptor** is an integer referencing an I/O object opened by the process, not a filename or the data itself. The target may be a terminal, file, pipe, socket, or other device.

```mermaid
flowchart LR
    I["stdin (FD 0)"] --> P["Process command"]
    P --> O["stdout (FD 1)"]
    P --> E["stderr (FD 2)"]
    O --> T["Terminal / file / pipe"]
    E --> U["Terminal / file / pipe"]
```

When a user enters `command` in Bash, the shell prepares descriptors for the program in the requested order. The initial targets of FD 1 and FD 2 in an **interactive terminal** are usually both the terminal, yet in CI, containers, or an already-redirected parent shell, they may be two different locations.

Do not equate "stdout = terminal" or "stderr = error file". Those are merely **stream usage conventions**; where data goes is determined by descriptor configuration.

## 3. Reading Bash Redirection Syntax Like a Diagram

| Syntax | Effect in Bash | Notes |
|---|---|---|
| `command > file` | Opens `file` for writing, attached to FD 1 | Usually creates anew or empties an existing file |
| `command 1> file` | Equivalent to `> file` | Explicitly specifies FD 1 |
| `command >> file` | Opens file for appending via FD 1 | Does not replace entire contents |
| `command 2> file` | Redirects FD 2 to file | Stderr only |
| `command 2>> file` | Appends stderr to file | Does not include stdout |
| `command < file` | Opens file for reading into FD 0 | May also be written `0< file` |
| `command 2>&1` | Copies current target of FD 1 onto FD 2 | **Not** a file named `1` |
| `command 1>&2` | Copies current target of FD 2 onto FD 1 | Useful for printing diagnostics |
| `command 3> file` | Opens file and attaches it to FD 3 | Uses an extra descriptor |
| `command 3>&1` | Copies current FD 1 onto FD 3 | Saves a copy of an output reference |
| `command 0<&3` | Copies FD 3 onto FD 0 for reading | FD 3 must be suitable for reading |
| `command 3>&-` | Closes FD 3 | Can cause I/O via FD 3 to fail |
| `command &> file` | Bash: redirects both stdout and stderr to file | Bash-specific extension syntax |
| `command &>> file` | Bash: appends both stdout and stderr to file | Not universal across all shells |

Watch spacing when typing. In Bash, `2>file` redirects FD 2; if you write `2 > file`, the number `2` can become **a data argument**, while `> file` only applies to FD 1.

```bash
printf 'ERROR\n' >&2
```

Here `>&2` after `printf` is how you redirect **stdout of the `printf` command** to stderr's destination. It does not change the message classification inside the command itself; it only changes where bytes are written.

### The `&` Sign Has More Than One Meaning

- `2>&1`: redirection operator duplicating descriptor 1 onto descriptor 2.
- `2>file`: redirects errors to a file.
- `&>file`: Bash syntax extension redirecting both stdout and stderr.
- `command &`: runs asynchronously in the background.

Similar-looking syntax must be read by **position and context**.

## 4. The Golden Rule: Bash Processes Redirections from Left to Right

Suppose before running the command, both FD 1 and FD 2 point to the terminal.

### Case A: `command >out.log 2>&1`

| Step | Operation | FD 1 After Step | FD 2 After Step |
|---|---|---|---|
| 0 | Initial | Terminal | Terminal |
| 1 | `>out.log` | File `out.log` | Terminal |
| 2 | `2>&1` | File `out.log` | **Same target currently referenced by FD 1** |

**Result:** both stdout data and stderr go into `out.log`.

### Case B: `command 2>&1 >out.log`

| Step | Operation | FD 1 After Step | FD 2 After Step |
|---|---|---|---|
| 0 | Initial | Terminal | Terminal |
| 1 | `2>&1` | Terminal | **Copy of FD 1 pointing to terminal** |
| 2 | `>out.log` | File `out.log` | Still points to terminal from step 1 |

**Result:** stdout goes into `out.log`, while stderr points to the original stdout target. The order of the two operations determines the final I/O diagram.

```mermaid
flowchart TD
    A["Initial: FD1 → terminal; FD2 → terminal"]
    A --> B["Command A: >out.log"]
    B --> C["FD1 → file; FD2 → terminal"]
    C --> D["After 2>&1: FD1 → file; FD2 → file"]
    A --> E["Command B: 2>&1"]
    E --> F["FD1 → terminal; FD2 → terminal (copy)"]
    F --> G["After >out.log: FD1 → file; FD2 → terminal"]
```

**Do not say `2>&1` "makes stderr always follow stdout".** When FD 1 is redirected elsewhere later, FD 2 **does not automatically update** to follow it.

### When Initial stdout Is Not the Terminal

If the command is inside a pipeline, initial stdout may be the **write end of a pipe**. Then `command 2>&1 >out.log` can send stderr into the pipe while sending stdout into the file. The left-to-right rule never changes; **the initial target changes**.

## 5. Bash Practice: Seeing Both Cases with One Function

Put both message types on their proper streams:

```bash
emit() {
  printf 'OUT: ket qua\n'
  printf 'ERR: canh bao\n' >&2
}
```

Use a dedicated temporary directory to avoid overwriting existing files:

```bash
lab_dir="$(mktemp -d)" || exit 1
printf 'Practice directory: %s\n' "$lab_dir"

# Case A: both streams into the same file.
emit > "$lab_dir/combined.log" 2>&1

# Case B: stdout to file; stderr to original stdout target.
emit 2>&1 > "$lab_dir/only-stdout.log"

printf '%s\n' '--- combined.log ---'
cat -- "$lab_dir/combined.log"
printf '%s\n' '--- only-stdout.log ---'
cat -- "$lab_dir/only-stdout.log"

unset -f emit

# After inspecting both files in the newly created directory, you may clean up deliberately:
# rm -- "$lab_dir/combined.log" "$lab_dir/only-stdout.log"
# rmdir -- "$lab_dir"
```

**Expected:** `combined.log` has both `OUT` and `ERR`; `only-stdout.log` has only `OUT`. In a typical interactive terminal, the `ERR` line from Case B appears at the terminal. When running in CI or an already-redirected environment, that line goes to the process's **original stdout target**, not necessarily the screen.

Quotes around paths preserve a single argument if the temporary directory contains special characters. Cleanup commands are commented out so learners can inspect the files before deleting them.

## 6. Duplicating a Descriptor Differs from Writing to Two Opens of the Same Filename

When Bash processes:

```bash
command > "$logfile" 2>&1
```

it opens the file and attaches it to FD 1, then **duplicates FD 1 onto FD 2**. In the Unix model, descriptors duplicated this way can refer to the same **open file description**, thereby sharing certain state such as the read/write offset and file status flags.

This differs from **opening the file twice**:

```bash
# Do not use this to merge two streams into the same file:
command 1> "$logfile" 2> "$logfile"
```

That command can create **two separate opens**, each with its own file-position state, leading to overwritten data or unpredictable results when stdout and stderr both write there. If you want a combined log, prefer:

```bash
command > "$logfile" 2>&1
```

Do not treat pointing two streams at one file as a guarantee they will appear **in the exact order of statements in source code**. Application stdout may be buffered differently from stderr; multiple processes may write concurrently; and each write has its own size and timing.

### `2>&1` Is Not `2>1`

```bash
command 2>&1   # FD 2 duplicates from FD 1
command 2>1    # FD 2 writes into a real file named "1"
```

A file named `1` has no relationship to file descriptor 1 merely by sharing the character. **The `&` character is what distinguishes** FD duplication from opening a file.

## 7. Three Ways to Create Logs: Separate, Merge, and Append

| Goal | Bash Syntax | What You Get |
|---|---|---|
| Capture stdout only | `command >out.log` | stderr keeps original target |
| Capture stderr only | `command 2>err.log` | stdout keeps original target |
| Split into two files | `command >out.log 2>err.log` | Two separate contents |
| Merge stdout/stderr | `command >all.log 2>&1` | One combined file |
| Merge using Bash shorthand | `command &>all.log` | Equivalent to merging stdout/stderr |
| Merge and append | `command >>all.log 2>&1` | Adds to end of file |
| Append stderr only | `command 2>>err.log` | stdout unaffected |

Example using the `emit` function from earlier (redefine the function if you ran `unset -f`):

```bash
emit() {
  printf 'data\n'
  printf 'diagnostic\n' >&2
}

emit > "$lab_dir/data.log" 2> "$lab_dir/diagnostic.log"
emit >> "$lab_dir/combined.log" 2>&1

unset -f emit
```

`>` normally truncates (empties) an existing file, whereas `>>` appends. If multiple processes write to the same file, **appending does not automatically guarantee multi-line messages from each process will stay un-interleaved**.

In Bash, `&>file` and `&>>file` are convenient syntax extensions. If you need POSIX `sh` compatibility, use explicit redirections like `>file 2>&1` and `>>file 2>&1` instead of relying on Bash syntax.

## 8. Pipes Connect Before a Command's Own Redirections

When using a pipeline in Bash:

```bash
producer | consumer
```

the shell connects `producer`'s stdout to `consumer`'s stdin, and **afterward** applies any redirections declared on `producer` itself. This leads to three distinct outcomes.

So each example can run standalone, redefine `emit` writing `OUT` to stdout and `ERR` to stderr:

```bash
emit() {
  printf 'OUT\n'
  printf 'ERR\n' >&2
}

# Case 1: both into the pipe.
emit 2>&1 | sed 's/^/[PIPE] /'

# Case 2: both into a file; the pipe receives neither line.
emit > "$lab_dir/combined.log" 2>&1 | sed 's/^/[PIPE] /'

# Case 3: stderr into the pipe, stdout into a file.
emit 2>&1 > "$lab_dir/stdout.log" | sed 's/^/[PIPE] /'

unset -f emit
```

In Case 3, **initial FD 1 of `emit` is already the write end of the pipe**. Bash applies `2>&1` first: FD 2 copies the pipe's write end. Then `>stdout.log` switches FD 1 to the file; FD 2 continues going into the pipe.

| Command | Data Entering Pipe | Data Entering File |
|---|---|---|
| `emit 2>&1 \| sed ...` | OUT and ERR | No file created by example |
| `emit >combined.log 2>&1 \| sed ...` | Neither OUT nor ERR from `emit` | OUT and ERR |
| `emit 2>&1 >stdout.log \| sed ...` | ERR | OUT |

Bash's `|&` syntax is shorthand for sending both stdout and stderr of the left-hand command into the pipe, close to `2>&1 |`. However, `|&`'s implicit stderr redirection is applied by Bash **after the command's other redirections**, so be careful if `>file` is already present on the left-hand command.

**Do not use "nothing appeared in the pipe" to conclude the producer failed to run.** It may have written all its contents to another file due to redirection.

## 9. `tee` Logs While Displaying

When you want to both see output and save a log, a common Bash pattern is:

```bash
emit() {
  printf 'OUT: one\n'
  printf 'ERR: two\n' >&2
}

emit 2>&1 | tee "$lab_dir/tee.log"
unset -f emit
```

`2>&1` routes stderr into the same pipe as stdout; `tee` reads from stdin, writes to its stdout, and writes to `tee.log`.

If you want to **keep stderr separate for error observability**, do not merge both streams into `tee` unconditionally. Choose separate redirections or use the task runner's log-capture mechanism.

In a pipeline, `tee` can exit successfully even if the producer failed. That pertains to **pipeline exit codes**, not just the stream diagram; checking them is covered below.

Do not assume line ordering from stdout/stderr after merging will always match the order the application called `printf`. Buffering and concurrency can alter display order.

## 10. Redirecting Messages in Scripts: `1>&2` and `>&2`

When a script needs to emit results for a downstream program to process, keep stdout holding only **primary data** and send diagnostic notices to stderr:

```bash
make_report() {
  printf 'id,value\n'
  printf '1,42\n'
  printf 'INFO: report created\n' >&2
}

make_report > "$lab_dir/report.csv"
unset -f make_report
```

`report.csv` contains only CSV lines; the `INFO` notice goes to original stderr. A program reading stdout can parse the CSV without messages intruding.

You can write `printf 'message\n' 1>&2` instead of `>&2`. Essentially, only stdout of **that `printf` command** is duplicated to stderr's destination.

With real CLIs, do not assume every "informational" message lives on stderr; many tools have their own contracts. What to remember is **avoid mixing diagnostic notices into a machine-parsed data stream** unless the command's interface calls for it.

## 11. Redirecting stdin and Duplicating Descriptors for Reading

FD 0 can also be redirected:

```bash
wc -l < "$lab_dir/report.csv"
```

`wc` receives data from the file via stdin. There is no need to pass the filename as an argument; consequently, the program's output may differ from `wc -l filename` regarding the printed filename label.

Other descriptors can also be opened for reading:

```bash
(
  exec 3< "$lab_dir/report.csv"
  IFS= read -r header <&3
  printf 'Header: <%s>\n' "$header"
  exec 3<&-
)
```

Steps:

1. `exec 3<file` opens the file for reading and attaches it to FD 3 of the shell inside the subshell.
2. `read ... <&3` duplicates FD 3 onto `read`'s stdin.
3. `exec 3<&-` closes descriptor 3.

This is an example of **duplicating a descriptor for reading**: `<&` corresponds to input direction, while `>&` is usually used for output operations.

Do not reuse the same FD for multiple roles without tracking it. Opening/closing descriptors incorrectly can starve later commands of input or leak resources in long scripts.

## 12. Using Auxiliary FDs to Save and Restore stdout/stderr

In Bash, `exec` with no program name after it can apply redirections to the **currently running shell itself**. It is powerful yet disruptive: typing `exec >log` directly in a terminal can make all output from that terminal disappear into the file.

Therefore, the following practice uses a **subshell `(...)`** to limit scope:

```bash
(
  # Capture original stdout and stderr targets into FDs 3 and 4.
  exec 3>&1 4>&2

  # From here on, both stdout and stderr go to the log file.
  exec > "$lab_dir/session.log" 2>&1

  printf 'DATA LINE\n'
  printf 'WARNING\n' >&2

  # Send one line to original stdout, bypassing session.log.
  printf 'Wrote file session.log\n' >&3

  # Restore original stdout and stderr.
  exec 1>&3 2>&4

  # Close the copies no longer needed.
  exec 3>&- 4>&-

  printf 'Restored stdout\n'
  printf 'Restored stderr\n' >&2
)
```

Diagram:

```text
Start:    1 → original stdout    2 → original stderr
Save:     3 → original stdout    4 → original stderr
Redirect: 1 → session.log        2 → session.log
Restore:  1 → copy from 3        2 → copy from 4
Cleanup:  close 3 and 4
```

**Warning:** FDs 3 and 4 are just examples; in large scripts, they might already be in use. Bash has dynamic descriptor allocation syntax like `exec {saved_fd}>&1` in supporting versions to reduce collision risk; be sure to close the exact allocated descriptor.

If you do not need a redirection change to persist across multiple statements, **redirecting a command group** (`{ ...; } >file 2>&1`) or running inside a subshell is usually clearer and safer than altering the parent shell's stdout with `exec`.

## 13. Command Groups, Subshells, and Redirection Scope

Bash allows redirection to apply to an **entire command group**:

```bash
{
  printf 'data 1\n'
  printf 'data 2\n'
  printf 'error in group\n' >&2
} > "$lab_dir/group.log" 2>&1
```

All three lines appear in `group.log`. Once the group completes, stdout/stderr of the shell outside the group are restored per the group redirection mechanism.

With a subshell:

```bash
(
  printf 'subshell: data\n'
  printf 'subshell: error\n' >&2
) > "$lab_dir/subshell.log" 2>&1
```

The main difference is **execution scope**: `{ ...; }` runs in the current shell context (aside from pipeline/specific context effects), whereas `(...)` creates a subshell environment. If statements also assign variables or change working directory, the consequences differ.

### A Standalone Redirection Does Not Apply Forever

```bash
printf 'A\n' > "$lab_dir/a.log"
printf 'B\n'
```

`B` still goes to current stdout because the first command's redirection applies only to that command. Conversely, `exec >file` directly in the current shell alters the descriptor table for subsequent commands until restored or the shell exits.

## 14. Opening Files, Overwriting, Appending, and Redirection Errors

**Redirection can fail before the target program runs.** For instance, if the target path sits inside a non-existent directory or lacks write permissions, Bash can report an open error and skip executing the intended program.

With an existing file:

```bash
printf 'first\n' > "$lab_dir/example.log"
printf 'second\n' > "$lab_dir/example.log"
```

After both commands, a regular file holds only `second` because `>` truncates before writing. To append:

```bash
printf 'third\n' >> "$lab_dir/example.log"
```

The file now holds `second` then `third`.

### `noclobber` Does Not Replace Safety Checks

Bash has `set -C` or `set -o noclobber` to restrict overwriting existing files with `>` in certain situations. However, behavior with special files, symlinks, races, and other cases requires checking documentation and security requirements; it is not a comprehensive data-protection mechanism.

`>|` is Bash syntax to override noclobber; never use it casually with user-supplied paths. In practice exercises, prefer a **new temporary directory** and avoid overwriting working files.

### Redirection Order Can Create Side Effects Before an Error

Because multiple redirections are processed from left to right, one file can be **created or truncated** by an earlier redirection even if a later redirection fails. Thus:

```bash
# DO NOT run on important files:
# command > important.log 2> /some/nonexistent/dir/error.log
```

The example line shows the first redirection can already alter `important.log` before opening stderr fails. Do not look solely at whether the program ran successfully to conclude "no file side effects occurred".

## 15. Redirection and Command Substitution

Bash command substitution `$(...)` captures a command's **stdout** into a string, while stderr still goes to the current stderr target unless redirected separately.

```bash
emit() {
  printf 'DATA\n'
  printf 'WARN\n' >&2
}

value="$(emit)"
printf 'Captured value: <%s>\n' "$value"
```

`value` holds `DATA`, while `WARN` does not enter the variable automatically. When intentionally capturing both:

```bash
combined="$(emit 2>&1)"
printf 'Captured both streams:\n%s\n' "$combined"
```

At that point, however, the information about "which line was originally stderr" is lost from the combined result; both sources become plain text together.

**Two other limitations:** command substitution strips trailing consecutive LFs from stdout; Bash variables also cannot hold NUL bytes. Hence `$(...)` is not a tool for copying all output bytes verbatim or transporting binary data. When byte preservation or stream separation is required, use appropriate pipes, files, or stream APIs.

The example above only illustrates capturing strings; do not merge diagnostics into data content just to "grab one variable easily".

## 16. Exit Codes Are Not a Stream: Do Not Mix Concepts

Redirection determines **where bytes go**; exit status answers **whether the command succeeded under its contract**.

```bash
attempt() {
  printf 'result\n'
  printf 'failure detail\n' >&2
  return 7
}

if attempt > "$lab_dir/result.out" 2> "$lab_dir/result.err"; then
  result_code=0
else
  result_code=$?
fi

printf 'Exit code: %s\n' "$result_code"
```

`attempt` still returns `7` even though stdout and stderr were redirected into files. The status must be saved **immediately when the command finishes**; a subsequent `printf` can overwrite `$?`.

### Pipelines Normally Return the Last Command's Status

```bash
false | cat
pipeline_status=$?
printf 'Default pipeline status: %s\n' "$pipeline_status"
```

In default Bash, this pipeline usually has status `0` because `cat` finishes successfully, even though `false` returned `1`. To detect failures in earlier stages, use `set -o pipefail` or capture the `PIPESTATUS` array **immediately after the pipeline**:

```bash
false | cat
pipeline_parts=("${PIPESTATUS[@]}")
printf 'false=%s; cat=%s\n' "${pipeline_parts[0]}" "${pipeline_parts[1]}"
```

Even an array assignment updates the shell's status; therefore capture immediately before running other commands. Never infer success simply because `tee` or `cat` (the last command) returned code 0.

Do not rely on `set -e` as an absolute error-handling guarantee; Bash has many contextual exceptions (`if`, `&&`/`||`, pipelines). Choose explicit checks for critical tasks.

## 17. Fundamental Difference: PowerShell Has Multiple Logical Streams

PowerShell has language-level **message streams**, not a one-to-one mapping with POSIX's three descriptors `stdin`/`stdout`/`stderr`. PowerShell streams can carry **objects**, error records, or structured notices, not merely bytes.

| PowerShell Stream Number | Name | Example Sources |
|---|---|---|
| `1` | Success / output | `Write-Output`, cmdlet results |
| `2` | Error | `Write-Error` and error records |
| `3` | Warning | `Write-Warning` |
| `4` | Verbose | `Write-Verbose` (when enabled) |
| `5` | Debug | `Write-Debug` (when enabled) |
| `6` | Information | `Write-Information` or many `Write-Host` messages |
| Not one of the six similarly redirected streams | Progress | `Write-Progress` with host-specific rendering |

In PowerShell, `2>&1` is syntax for **redirecting the Error stream into PowerShell's Success stream**, and must not be mechanically explained as duplicating raw OS file descriptors across both cmdlets and native applications.

PowerShell also has `*> file` to redirect **redirectable streams** (1–6) to the same target; `3>file` to redirect warning, `4>file` for verbose, and so forth. Which content actually gets emitted depends on preference variables, `-Verbose`, `-Debug`, `-InformationAction`, and how each command emits messages.

**Do not copy Bash's FD 0/1/2 table and call PowerShell's Warning stream OS file descriptor 3.** Both systems use similar numbers in syntax yet serve different mechanisms.

## 18. PowerShell: Examples of Separating and Merging Streams

Simple PowerShell calls:

```powershell
Write-Output 'DATA'
Write-Warning 'Needs inspection'
Write-Error 'An error occurred' -ErrorAction Continue
```

The three statements emit information to PowerShell's Success, Warning, and Error streams respectively. When redirecting:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARNING'
    Write-Error 'ERROR' -ErrorAction Continue
} 1> './success.txt' 2> './errors.txt' 3> './warnings.txt'
```

In this example, the files live in **PowerShell's working directory**; run only in a practice directory and do not overwrite important files. The `1>`, `2>`, and `3>` operators redirect according to the corresponding **PowerShell streams**.

To merge redirectable PowerShell streams:

```powershell
& {
    Write-Output 'DATA'
    Write-Warning 'WARNING'
    Write-Error 'ERROR' -ErrorAction Continue
} *> './all-streams.txt'
```

Note: when redirecting PowerShell streams to files, object-level information may be **formatted/converted into text**; do not assume the file is a byte-for-byte copy of internal messages. Display order after merging can depend on the command and host.

### When Does PowerShell `2>&1` Fit?

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 | ForEach-Object { $_.GetType().Name }
```

PowerShell routes errors into the Success pipeline; elements can carry different types (e.g., strings from `Write-Output` alongside error records). This differs from Bash, which only transfers bytes from an FD into a pipe. Do not mix error results into structured data expecting objects to retain a uniform type.

When calling **native programs**, you must also consider native argument passing, stream conversion, and PowerShell version differences; do not generalize cmdlet details to every executable.

## 19. PowerShell: Practicing with a Temporary Directory and Scoped Cleanup

The example below creates a new temporary directory with a random name, then separates data, errors, and warnings from a script block. It does not modify User/Machine settings.

```powershell
$labDir = Join-Path ([IO.Path]::GetTempPath()) (
    'redirection-' + [guid]::NewGuid().ToString('N')
)

try {
    New-Item -ItemType Directory -Path $labDir -ErrorAction Stop | Out-Null

    $outPath = Join-Path $labDir 'out.txt'
    $errPath = Join-Path $labDir 'err.txt'
    $warnPath = Join-Path $labDir 'warn.txt'

    & {
        Write-Output 'OUT'
        Write-Warning 'WARN'
        Write-Error 'ERR' -ErrorAction Continue
    } 1> $outPath 2> $errPath 3> $warnPath

    Write-Output ('stdout: ' + (Get-Content -LiteralPath $outPath -Raw))
    Write-Output ('stderr: ' + (Get-Content -LiteralPath $errPath -Raw))
    Write-Output ('warning: ' + (Get-Content -LiteralPath $warnPath -Raw))
}
finally {
    # Only clean up the newly created directory, never an external path.
    if (Test-Path -LiteralPath $labDir -PathType Container) {
        Remove-Item -LiteralPath $labDir -Recurse -Force
    }
}
```

Expected results: `out.txt` contains data from `Write-Output`; `err.txt` contains formatted error text; `warn.txt` contains the warning. Exact formatting of error/warning text depends on version and host.

Cleanup uses `-Recurse` **only on the freshly created random temporary directory**; in real programs, still guard against races, unexpected target changes, and permission errors. This exercise does not delete anything in the current working directory.

## 20. Windows `cmd.exe` and Differences When Typing in PowerShell

In `cmd.exe`, stdout and stderr of many console programs also have corresponding handles, and the syntax can resemble Bash:

```bat
mytool > output.log 2>&1
mytool 2>&1 > output.log
```

For most basic redirections, **order is decisive**: duplicating the handle first or opening the file first determines where stderr goes. Yet other operators, quoting, `%VAR%`/`!VAR!` variable expansion, and parenthesized group handling `(...)` in `cmd.exe` differ from Bash.

**Do not confuse `cmd.exe` with PowerShell.** PowerShell has logical streams (Success, Error, Warning, Verbose, Debug, Information), an object pipeline, and its own syntax. `&>` is Bash shorthand, `*>` is PowerShell syntax; they are not fully equivalent in data types or compatibility.

If you use PowerShell to invoke `cmd.exe /c`, you have added another **command-line parsing layer**; commands with quotes, redirections, or `&`/`|` characters from untrusted input become even harder to control. Prefer explicit PowerShell commands or process-creation APIs with dedicated redirection when needed.

## 21. Using Redirection Safely in Real Scripts

- **Decide the output contract upfront:** does stdout carry machine-readable data or user-facing messages? Which errors/diagnostics go on stderr? Never accidentally mix diagnostics into CSV/JSON.
- **Write redirections in the exact order you want executed.** `>file 2>&1` and `2>&1 >file` are not interchangeable. In pipelines, identify the command's initial stdout target first.
- **Duplicating an FD differs from opening a file twice.** If you want one combined log in Bash, use `>file 2>&1` instead of `1>file 2>file`.
- **Keep paths as a single argument.** Quote target files `> "$logfile"` if names can contain spaces or special characters; verify the working directory when scripts run from CI or services.
- **Beware of truncation.** `>` can empty a file before the program runs; use temporary directories, backups, and scope checks before risky operations.
- **Do not lose errors by closing stderr.** `2>&-` can suppress error messages and cause different I/O behavior in applications. Only close descriptors with a clear technical reason.
- **Do not store sensitive data in shared logs uncontrolled.** Stdout/stderr may hold tokens, internal paths, or input values; logs need proper access permissions and retention limits.
- **Do not print untrusted data directly to a terminal if trustworthy logs are needed.** Control characters can alter visual display relative to raw bytes; consider escaping/sanitizing at the display layer.
- **Check exit status separately from redirection.** After pipelines, understand `pipefail`/`PIPESTATUS`; in PowerShell, distinguish `$?` from `$LASTEXITCODE` for native apps.
- **Do not assume a redirection statement is universally portable.** Bash, POSIX `sh`, PowerShell, and `cmd.exe` have distinct syntax and semantics.

## 22. Diagnostic Matrix: Why Are Logs Wrong or Missing?

| Symptom | Likely Cause | How to Check |
|---|---|---|
| stderr still appears in terminal despite `>out.log` | Only stdout was redirected | Add `2>err.log` or `2>&1` in the proper position |
| `command 2>&1 >out.log` does not merge logs | Duplicated before changing FD 1 | Use `>out.log 2>&1` if merging is desired |
| stderr enters pipe, stdout enters file | `2>&1 >file \| consumer` | Trace initial stdout target before redirection |
| Log file empty yet command ran | Data went to another FD/pipe | Sketch FD state after each redirection |
| Two streams write to same file yet text overwrites | Opened file twice `1>file 2>file` | Use descriptor duplication for shared open file description |
| Old logs lost | `>` truncated the file | Switch to `>>` when appending; verify exact file |
| File altered even though program did not run | An earlier redirection opened/truncated it before another failed | Check order, paths, and permissions |
| `2>&1` appears literally in output | Wrong quoting or command did not run through expected shell | Inspect the actual command parser |
| Pipeline exits 0 despite producer failure | Status of last command | `PIPESTATUS` or `pipefail` in Bash |
| `tee` loses ability to distinguish stdout/stderr | Merged both streams before `tee` | Separate logs by stream beforehand, or use explicit log format |
| PowerShell `2>&1` yields mixed object types | Merged Error stream into Success stream | Inspect `ErrorRecord` and cmdlet behavior |
| PowerShell Warning missing from `2>file` | Warning is stream 3, not Error stream 2 | Use `3>` or `*>` as intended |
| Native tool behaves differently between PS5.1 and PS7+ | Host/version differences in handling native stdout/stderr | Test the exact executable and target version |

### Five-Step Workflow

1. **Draw initial state:** where do FD 0, 1, 2 (or PowerShell streams) point?
2. **Read redirections left to right** in the actual shell running the command.
3. **Identify target type:** opening a new file, duplicating an existing FD, or connecting a pipe.
4. **Observe results in both places:** files and terminal/consumer; avoid concluding from only one location.
5. **Check exit status and file-open errors**, since file changes may occur before program execution.

## 23. Bash Reinforcement Exercises: Predict the FD Map

Assume `emit` writes `OUT` to stdout and `ERR` to stderr, and both FDs initially point to the terminal. For each command, fill in the **final targets of FD 1 and FD 2** before testing:

| Command | Final FD 1 | Final FD 2 |
|---|---|---|
| `emit >a.log` | File `a.log` | Terminal |
| `emit 2>a.err` | Terminal | File `a.err` |
| `emit >b.log 2>&1` | File `b.log` | File `b.log` |
| `emit 2>&1 >c.log` | File `c.log` | Terminal |
| `emit 1>&2 2>d.err` | Original terminal from FD 2 | File `d.err` |
| `emit 2>d.err 1>&2` | File `d.err` | File `d.err` |

The last two rows test the reverse direction: `1>&2` copies **current stderr onto stdout**. If `2>d.err` comes first, both FDs point to `d.err`; if it comes after, stdout has already captured original stderr and does not automatically update.

### Exercise with a Pipeline

Predict for the command:

```bash
emit() {
  printf 'OUT\n'
  printf 'ERR\n' >&2
}

emit 2>&1 > "$lab_dir/out.log" | sed 's/^/[CAPTURE] /'
unset -f emit
```

Answer: `OUT` goes to `out.log`; `ERR` travels through the pipe and gets `[CAPTURE] ` prepended by `sed`. Reordering to `emit > "$lab_dir/out.log" 2>&1 | sed ...` puts both into the file, leaving the consumer without those lines to transform.

### Exercise on Exit Codes

Define a function returning a non-zero code, redirect both streams to a log, and check status:

```bash
emit_failure() {
  printf 'partial output\n'
  printf 'diagnostic\n' >&2
  return 7
}

if emit_failure > "$lab_dir/failure.log" 2>&1; then
  status=0
else
  status=$?
fi

printf 'Status=%s\n' "$status"
unset -f emit_failure
```

Expected `Status=7`. Redirection does not turn failure into success. Note all file-creating exercises assume `lab_dir` is the temporary directory initialized in section 5.

## 24. Self-Check Questions and Takeaways

1. What are descriptors 0, 1, and 2 normally used for in Unix-style systems? Must they point to a terminal?
2. Why does `2>&1` not mean "stderr will always follow stdout"?
3. Contrast the outcomes of `command >out 2>&1` and `command 2>&1 >out` when stdout/stderr initially point to the terminal.
4. How does `2>&1` differ from `2>1`?
5. Why can `command 1>same.log 2>same.log` be unsafe for combining logs?
6. In a pipeline, why can `command 2>&1 >out.log | consumer` send stderr into the pipe?
7. How is Bash's `|&` processed relative to redirections written on the left-hand command?
8. Why does `tee` succeeding not prove the pipeline's producer succeeded?
9. When running `exec 3>&1`, which target does FD 3 reference? Why should FD 3 be closed when no longer needed?
10. How does `exec >log 2>&1` differ in scope from redirecting just one command?
11. When using `read -r line <&3`, which FD is duplicated and for what purpose?
12. Why can `>file` alter a file even when the target program does not run?
13. Which logical streams does PowerShell have besides Success and Error?
14. Is PowerShell `2>&1` completely identical to Bash raw FD duplication?
15. Why does PowerShell Warning not automatically go into `2>errors.txt`?
16. Does a combined log file guarantee stdout and stderr byte order matches the exact order of `printf` calls in source code?
17. Why should you avoid closing stderr or redirecting logs into untrusted directories just to "reduce noise"?
18. When debugging redirection, what else should you check besides the output file's contents?

**Suggested answers:** (1) stdin/stdout/stderr, can be files/pipes; (2) duplication snapshots the target at execution time; (3) both to file vs stdout to file/stderr keeps original stdout target; (4) FD duplication vs opening a file named `1`; (5) opening the file twice with separate write positions; (6) prior to redirection, FD 1 was already attached to the pipe and FD 2 copied that target; (7) `|&`'s implicit redirection applies after explicit redirections on the command; (8) default pipeline status usually follows the last command; (9) current FD 1 target, to avoid descriptor leaks; (10) `exec` modifies the running shell; (11) duplicates FD 3 onto `read`'s temporary stdin; (12) shell opens/truncates before running the program; (13) Warning, Verbose, Debug, Information, and Progress with dedicated mechanisms; (14) no; (15) Warning is stream 3; (16) no, due to buffering/concurrency; (17) can lose diagnostics or expose information; (18) FD diagram, parser, open permissions, pipes, and exit code.

**Remember:** `2>&1` is a **point-in-time descriptor duplication**, not a promise that stderr will forever follow stdout. In Bash, read redirections **from left to right**, plot them onto the FD 0/1/2 map, and only then deduce whether data lands in a file, terminal, or pipe. In PowerShell, distinguish logical streams and object types before applying similar syntax. This skill helps you design clear logs, keep output data clean, and handle errors accurately in automation scripts.