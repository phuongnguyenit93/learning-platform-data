# File Descriptors in POSIX-Style Shells

> **Chapter:** Streams and Redirection
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, verifiable automation.

When you run a command in a terminal, normal output appears on the screen; error messages may appear there as well. However, these two kinds of information **do not necessarily travel through the same stream**. In Unix/POSIX environments, processes use small integers called **file descriptors (FDs)** to refer to open I/O objects. By convention, descriptor `0` is **standard input**, `1` is **standard output**, and `2` is **standard error**.

Thanks to this model, the shell can redirect results to a file with `>`, take data from a file with `<`, send errors to a separate file with `2>`, or combine stderr with stdout using `2>&1`. To write reliable scripts, you need to understand **which descriptor points where at the moment the shell applies redirection**, rather than merely memorizing command syntax.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a file descriptor is and distinguish a descriptor from a path/file on disk.
2. Identify the three standard descriptors `0` (stdin), `1` (stdout), and `2` (stderr).
3. Read and write POSIX syntax `>`, `>>`, `<`, `2>`, `2>>`, `n>&m`, `n<&m`, and descriptor-closing operations accurately.
4. Predict the difference between `>file 2>&1` and `2>&1 >file` based on **left-to-right order**.
5. Connect pipelines to stdout/stdin and decide whether stderr should enter a pipeline.
6. Open, use, duplicate, and close additional descriptors such as `3` in shell scripts.
7. Use descriptors for logs, data, and errors without losing diagnostic messages or unintentionally overwriting files.
8. Distinguish POSIX mechanisms from Bash-specific extensions and PowerShell's stream system.

## 2. What Is a File Descriptor?

A **file descriptor** is an integer that a process uses as a handle to work with an open I/O resource. That resource may be:

- A regular file on disk.
- The read or write end of a **pipe**.
- A terminal device.
- A socket or other I/O object provided by the operating system.

A descriptor is **not a filename**. The name `report.txt` is a path in the filesystem; descriptor `3` is just a number the process uses to refer to an open resource. If a program opens `report.txt` via an appropriate system call, the OS might return FD `3` or another number. Descriptors are numbered **per process**; FD `3` in process A is not automatically FD `3` pointing to the same resource in process B.

### Simple Model

```mermaid
flowchart LR
    subgraph P["One process"]
        A["FD 0 — stdin"]
        B["FD 1 — stdout"]
        C["FD 2 — stderr"]
        D["FD 3 — optional"]
    end
    X["Terminal / file / pipe"] --> A
    B --> Y["Terminal / file / pipe"]
    C --> Z["Terminal / file / pipe"]
    D -.-> W["Additional I/O resource"]
```

The arrows indicate **common usage directions** of the streams, not a requirement that a descriptor only attach to one type of device. For example, stdin can come from a file and stdout can write to a pipe, while stderr still points to the terminal.

> **Remember:** An FD describes an **open** I/O channel inside a process. The shell performs redirection by changing descriptors and the resources they refer to before the command receives data.

## 3. Three Standard Descriptors: 0, 1, and 2

| Descriptor | Conventional Name | Full Name | Usual Role |
| --- | --- | --- | --- |
| `0` | `stdin` | Standard input | Program input data. |
| `1` | `stdout` | Standard output | Normal results, data for further processing. |
| `2` | `stderr` | Standard error | Error messages, warnings, or diagnostics. |

Normally, when launching a command from an interactive terminal:

- FD `0` receives input from the terminal.
- FD `1` displays to the terminal.
- FD `2` also displays to the terminal.

Yet that is the **typical setup**, not a fixed property of the three descriptors. When the shell runs a script with redirection or pipes, these descriptors can be connected to files, other devices, or other processes.

### Programs Choose Their Output Stream

The shell does not automatically classify a line of text as an "error message" based on its content. The **program** decides whether to write a message to FD `1` or FD `2`. For example:

```sh
printf 'Result: OK\n'
printf 'Warning: using default configuration\n' >&2
```

The first `printf` uses default stdout; the second uses `>&2` to send the stdout of **that printf call** to descriptor `2`. Both lines may appear on the same terminal, yet they travel through two separate logical channels.

A program can also print error messages to stdout or use stderr to write progress; therefore the convention `stdout = data`, `stderr = diagnostics` is a **widely adopted good design**, not a rule the kernel enforces on every application.

## 4. How Does the Shell Perform Redirection?

A redirection operator is **shell syntax**, processed as the shell prepares to run a command. For example:

```sh
some-command > output.txt
```

The shell opens `output.txt` for writing (or creates it if absent) and attaches the command's FD `1` to that file; when the program writes to stdout, the data goes into the file.

For a *simple command* executed normally by the shell, redirection generally takes effect **for the duration of that command**. It does not cause every subsequent command typed in an interactive shell to automatically write into the file. There are intentional exceptions such as `exec` without a program name, covered in section 11.

### Why Distinguish the Shell from the Program?

When you run:

```sh
printf '%s\n' 'hello' > output.txt
```

`printf` receives the arguments `'%s\n'` and `'hello'`. It **does not receive `>` as an argument to interpret itself**, because the shell has already processed the redirection operator. This separation allows the same program to be invoked with stdout directed to a terminal, a file, or a pipe without the program having to rewrite its output-handling logic.

## 5. Basic Redirection Operators

The table below uses common POSIX `sh` syntax:

| Syntax | Affected Descriptor | Meaning |
| --- | --- | --- |
| `command > file` | FD `1` | Opens the file for writing stdout; may create a new file or **truncate an existing file**. |
| `command 1> file` | FD `1` | Equivalent to the case above, explicitly stating the descriptor number. |
| `command >> file` | FD `1` | Opens the file to **append** at the end. |
| `command < file` | FD `0` | Reads stdin from the file. |
| `command 0< file` | FD `0` | Equivalent to `< file`. |
| `command 2> errors.log` | FD `2` | Writes stderr to the error file, potentially truncating it. |
| `command 2>> errors.log` | FD `2` | Appends stderr to the error file. |
| `command 1>&2` | FD `1` | Makes FD `1` refer to where FD `2` currently points. |
| `command 2>&1` | FD `2` | Makes FD `2` refer to where FD `1` currently points. |
| `command 3< file` | FD `3` | Opens the file for reading via descriptor `3`. |
| `command 3> file` | FD `3` | Opens the file for writing via descriptor `3`. |

In statements like `2>errors.log`, the digit `2` must be **immediately adjacent** to the `>` operator to be interpreted as an FD number. If you write `2 > errors.log`, `2` can become **an argument to the program**, while `>` redirects stdout as usual.

### Quotes Protect Filenames, Not the Operator

```sh
log_file='./logs/error log.txt'

# Redirection syntax belongs to the shell; variables holding filenames need quotes.
some-command 2>"$log_file"
```

The example assumes the log directory exists and is writable. The `2>` operator remains stderr redirection, while `"$log_file"` protects a filename containing spaces. Do not quote the `2>` operator itself.

## 6. Practice: Separating stdout and stderr into Two Files

To avoid overwriting project data, perform this practice **inside a separate new directory**. The example below runs `mkdir` **without** `-p` and stops if `./fd-lab-lesson` already exists. The directory name is for practice; do not use a location holding important data.

Save the code as `fd-lab.sh` and run **`sh fd-lab.sh`** in a test directory:

```sh
#!/bin/sh

lab='./fd-lab-lesson'

# Create a dedicated directory; do not write into an old directory if the name exists.
if ! mkdir "$lab"; then
    printf 'Cannot create lab directory: %s\n' "$lab" >&2
    exit 1
fi

sh -c '
    printf "RESULT: success\n"
    printf "WARNING: demo only\n" >&2
' > "$lab/stdout.log" 2> "$lab/stderr.log"

printf '%s\n' '--- stdout.log ---'
cat "$lab/stdout.log"

printf '%s\n' '--- stderr.log ---'
cat "$lab/stderr.log"
```

Expected output:

```text
--- stdout.log ---
RESULT: success
--- stderr.log ---
WARNING: demo only
```

Analysis:

1. The shell creates a new `sh -c` process running two `printf` commands.
2. `> "$lab/stdout.log"` attaches the command's FD `1` to the first file.
3. `2> "$lab/stderr.log"` attaches FD `2` to the second file.
4. `printf` without its own redirection writes to stdout; `printf ... >&2` writes to stderr.
5. `cat` in the calling shell reads both files back to inspect them; log contents are not mixed.

The practice only creates data inside the new directory `./fd-lab-lesson`; **it does not auto-delete** the directory afterward so you can inspect it. Before cleaning up, verify the exact path and contents, and never run recursive delete commands with unverified path variables.

## 7. `>` vs `>>`: Truncating vs Appending

A common mistake is thinking `>` merely "sends stdout to a file" without affecting existing content. In reality, typical `>` output redirection opens the file in a way that can **truncate it to length 0**, even if the program does not print any data afterward.

```sh
# Run in a test directory, using a path you control.
printf 'first\n' > sample.log
printf 'second\n' > sample.log
```

As a result, `sample.log` only contains:

```text
second
```

Conversely:

```sh
printf 'first\n' > sample.log
printf 'second\n' >> sample.log
```

produces:

```text
first
second
```

### Is There a Way to Prevent Accidental Overwrites?

Many POSIX shells support the `noclobber` option via `set -C`:

```sh
(
    set -C
    # May report an error if sample.log already exists as a regular file.
    printf 'new\n' > sample.log
)
```

Parentheses limit the effect of `set -C` to the subshell. This mechanism reduces the risk of certain accidental overwrites, yet **is not an absolute security guarantee** against race conditions or symlinks in untrusted environments. POSIX has the `>|` operator to intentionally overwrite even when `noclobber` is active; use it very cautiously.

**Practical rule:** Always know clearly which files may be created, overwritten, or appended to before invoking a script on important data.

## 8. Duplicating Descriptors: `n>&m` and `n<&m`

In POSIX shell syntax:

- `n>&m` is typically used to **duplicate an FD open for writing**: descriptor `n` will refer to the channel that descriptor `m` currently points to.
- `n<&m` is correspondingly used to **duplicate an FD open for reading**.
- `n>&-` closes descriptor `n` in an output-direction form.
- `n<&-` closes descriptor `n` in an input-direction form.

Example:

```sh
printf 'Message to stderr\n' >&2
```

If `n` is omitted before `>&`, the shell uses default output descriptor `1`; thus `>&2` is equivalent to `1>&2`. The `printf` command still writes to its stdout, yet its stdout has been connected to where stderr points.

Another example:

```sh
sh -c 'printf "hello\n"' 1>&2
```

Data originally printed to the child program's stdout now passes through the channel referenced by FD `2`. This is useful when you need to send **diagnostic messages** to stderr without cluttering stdout data.

### Duplicating a Descriptor Is Not Linking Two Variable Names

When applying `2>&1`, the shell **copies the current FD reference**, rather than creating a dynamic symbolic link that tracks all future changes to FD `1`. That is why the **order** of redirections on the same command line matters so much.

At the operating system level, two descriptors can share an **open file description** (for example, read/write offset and certain related flags) after a suitable duplication operation. This is a process I/O relationship, not a string concatenation like `PATH` or a copy of file contents.

## 9. Redirection Order: `>file 2>&1` Differs from `2>&1 >file`

POSIX shells process a command's redirections **from left to right**. Therefore, these two statements are **not equivalent**:

```sh
command >combined.log 2>&1
command 2>&1 >stdout.log
```

Assume initially both FD `1` and FD `2` point to the terminal.

### 9.1. `>combined.log 2>&1`: Both Streams Go to the Same File

Order:

1. `>combined.log`: FD `1` changes from the terminal to the file.
2. `2>&1`: FD `2` is duplicated from **current FD `1`**, which now points to the file.

```text
Initially:
FD 1 ──> terminal
FD 2 ──> terminal

After >combined.log:
FD 1 ──> combined.log
FD 2 ──> terminal

After 2>&1:
FD 1 ──> combined.log
FD 2 ──> combined.log
```

Result: both stdout and stderr of the program go into `combined.log`.

### 9.2. `2>&1 >stdout.log`: stderr Keeps the Old Stream

Order:

1. `2>&1`: FD `2` is duplicated from FD `1`, which is **pointing to the terminal**.
2. `>stdout.log`: only FD `1` is switched to the new file. FD `2` does not automatically follow FD `1` because it already received its reference earlier.

```text
Initially:
FD 1 ──> terminal
FD 2 ──> terminal

After 2>&1:
FD 1 ──> terminal
FD 2 ──> terminal

After >stdout.log:
FD 1 ──> stdout.log
FD 2 ──> terminal
```

Result: stdout goes into `stdout.log`, stderr still goes to the terminal.

### Concrete Experiment

```sh
# Test only inside the lesson's dedicated directory.
sh -c 'printf "OUT\n"; printf "ERR\n" >&2' >combined.log 2>&1

sh -c 'printf "OUT\n"; printf "ERR\n" >&2' 2>&1 >stdout.log
```

In the first command, `combined.log` contains both `OUT` and `ERR`. In the second command, `stdout.log` contains only `OUT`, while `ERR` appears at the **output currently connected to stdout before redirection**, typically the terminal. If the command is invoked from a pipeline or CI environment, the initial destination may differ from a terminal; the principle remains that **the reference is copied at redirection time**.

> **Checking tip:** Read redirection statements from left to right, sketching where FD `0`, `1`, and `2` point after each step. Do not interpret `2>&1` as a promise that stderr will always follow every future change to stdout.

## 10. Pipelines: stdout of the Previous Command Becomes stdin of the Next

The pipe operator `|` connects **stdout (FD `1`) of the left-hand command** to **stdin (FD `0`) of the right-hand command**. By default, stderr of the left-hand command **does not** pass through that pipe.

```mermaid
flowchart LR
    A["Command A: FD 1 stdout"] --> P["Pipe"]
    P --> B["Command B: FD 0 stdin"]
    E["Command A: FD 2 stderr"] --> T["Terminal / separate error channel"]
    B --> O["Command B's FD 1"]
```

Example:

```sh
sh -c '
    printf "alpha\nbeta\n"
    printf "warning: demo\n" >&2
' | grep 'alpha'
```

Stdout from `grep` is typically `alpha`, while `warning: demo` is written to stderr of the first program, usually still visible on the terminal. `grep` reads only the first command's stdout.

### Want to Send Both stdout and stderr Into the Pipe?

Redirect FD `2` to FD `1` of the **first command**:

```sh
sh -c '
    printf "alpha\nbeta\n"
    printf "warning: demo\n" >&2
' 2>&1 | grep 'warning'
```

Here, the shell connects the left-hand command's stdout to the pipe and then applies `2>&1`, so stderr also enters the pipe and `grep` can read the `warning` line.

In Bash, there is also the `|&` syntax to send stderr into a pipeline in certain contexts; **do not use `|&` in scripts requiring POSIX `sh`** unless shell support is verified. The `2>&1 |` syntax clearly expresses intent and works broadly in POSIX-style shells.

### Do Not Confuse Pipeline Output with Every Command's Exit Code

In many shells following traditional pipeline rules, a pipeline's exit code is the exit code of the **last command**. That can mask failures of earlier commands in the pipeline when the last command still succeeds. Some shells have options such as `pipefail`, yet availability and details differ; do not assume every `/bin/sh` supports it.

If a critical task needs to verify failures across multiple commands, design an exit-code collection workflow suited to the target shell rather than looking solely at stdout data.

## 11. `exec` Can Change Descriptors of the Shell Itself

Normally, redirection attaches to **a single command**. However, the shell has the `exec` builtin. When `exec` is used **without a new program name**, redirections can be applied to the **currently running shell itself** and remain in effect for subsequent commands.

The example below is intentionally placed inside a subshell `(...)` so it **does not alter stdout of the interactive terminal**:

```sh
(
    exec 3> './fd3-output.log'

    printf 'Data on standard output\n'
    printf 'Data on extra descriptor 3\n' >&3

    exec 3>&-
)
```

Inside the subshell:

1. `exec 3> ...` opens the file for descriptor `3`.
2. Normal `printf` writes via FD `1`, typically to the terminal.
3. `printf ... >&3` writes to the file referenced by FD `3`.
4. `exec 3>&-` closes FD `3`.

After the subshell finishes, the parent shell's descriptor state is unaffected by this operation. The file in the example may be created or overwritten; run only in a test directory using a new filename.

### `exec command` Means Something Different

```sh
exec some-program
```

When a program name is provided, `exec` typically **replaces the shell process** with that program if execution succeeds. This is not "opening an extra descriptor"; it replaces the running program. Do not run `exec some-program` in your main terminal session just to test without understanding that the shell may be replaced.

## 12. Opening, Reading, and Closing FD `3`

FD `3` has no mandatory standard role like `0`, `1`, `2`; scripts commonly choose it as an extra channel in simple cases.

Suppose an input file exists for this exercise. You can open it with `3<file` and instruct `read` to read from FD `3` via `<&3`:

```sh
# Run in a test directory; the file may be overwritten.
printf 'first record\nsecond record\n' > './fd-input.txt'

(
    exec 3< './fd-input.txt'

    IFS= read -r first_line <&3
    printf 'Read from FD 3: <%s>\n' "$first_line"

    exec 3<&-
)
```

Output:

```text
Read from FD 3: <first record>
```

Why not `<file` on every command?

- `exec 3<file` opens the file once in the subshell; FD `3` maintains the read position.
- `read ... <&3` temporarily takes stdin from where FD `3` points.
- On the next read through the same open FD, the read position has advanced, so it can retrieve the next record.
- `exec 3<&-` closes the read descriptor when no longer needed.

### Reading Multiple Lines via FD `3`

```sh
(
    exec 3< './fd-input.txt'

    while IFS= read -r line <&3 || [ -n "$line" ]; do
        printf 'Record: <%s>\n' "$line"
    done

    exec 3<&-
)
```

The `IFS= read -r line` syntax preserves leading/trailing spaces and backslashes in the data. The additional `[ -n "$line" ]` condition handles the case where the final line has no trailing newline. This loop intentionally uses only FD `3` as input, keeping default stdin of other commands in the script free from this file.

### Closing an FD Incorrectly Can Cause Commands to Fail

After `exec 3<&-`, attempting to read from FD `3` again will result in an invalid-descriptor error in conforming environments. When picking an extra FD, manage its **open → use → close** lifecycle clearly, especially if a script is long or multiple functions share low-numbered FDs.

## 13. Saving and Restoring stdout Using an Extra FD

Sometimes a script needs to temporarily redirect stdout to a file, yet still print a message to the **original stdout**. You can back up FD `1` to FD `3` before changing it:

```sh
(
    # FD 3 receives a reference to original stdout.
    exec 3>&1

    # From here on, subshell stdout goes into the file.
    exec 1> './fd-redirected.log'

    printf 'This goes to the log\n'

    # Print via descriptor 3: goes to stdout before redirection.
    printf 'This goes to original stdout\n' >&3

    # Restore stdout from the saved copy.
    exec 1>&3
    exec 3>&-

    printf 'Stdout restored\n'
)
```

In this example, `fd-redirected.log` contains `This goes to the log`, while the other two messages appear on the block's original stdout.

**Order matters:** `exec 3>&1` must happen **before** `exec 1> ...`, otherwise FD `3` receives a reference to the already-redirected stdout. Choose a spare FD not already used by the script; this example only demonstrates inside an isolated subshell.

### Why Use a Subshell for Practice?

If you run directly:

```sh
exec > './some-file.log'
```

in an interactive shell, every subsequent command in that session may keep writing stdout into the file, making you think the terminal "stopped printing". Therefore, examples doing persistent descriptor manipulation use `(...)` to restrict scope.

## 14. Is Closing a Descriptor the Same as Sending Data to `/dev/null`?

**No.** Closing a descriptor and redirecting it to the null device are two different actions.

| Syntax | Meaning | Command Behavior When Trying to Write |
| --- | --- | --- |
| `command 2>/dev/null` | Stderr is connected to the null device on Unix-like systems. | Command can write, yet data is discarded. |
| `command 2>&-` | Closes FD `2` for the command. | Command attempting to write stderr may encounter a closed-descriptor error. |
| `command >/dev/null 2>&1` | Both stdout and stderr go to the same null device. | Neither stream is displayed. |
| `command 2>/dev/null` with stdout intact | Only stderr is discarded. | Stdout results remain. |

`/dev/null` is a well-known special device on Unix-like systems; it is not an ordinary filename across all operating systems. Native Windows also has its own mechanisms, such as the `NUL` device, and PowerShell has different syntax and streams.

### Why Should You Not Always Use `2>/dev/null`?

It can hide critical messages: "permission denied", "file not found", invalid configuration, or network failures. Moreover, **discarding stderr does not turn the exit code into `0`**.

```sh
# Illustration: a failing command can still have a failure status
sh -c 'printf "An error\n" >&2; exit 7' 2>/dev/null
status=$?
printf 'Exit status=%s\n' "$status"
```

The result is `Exit status=7`; the error message was discarded, yet the script can still read the exit code. A better practice in many workflows is keeping stderr in a suitably permissioned log and using the exit code to drive control flow.

## 15. Input Redirection and Here-Documents

For stdin, there are several ways to supply data:

```sh
# Read data from a file:
cat < './fd-input.txt'
```

Here the shell attaches `cat`'s FD `0` to the file. This differs from `cat './fd-input.txt'`, where `cat` opens the file itself from a **path argument**; the output may look the same, yet the mechanism for receiving data differs.

### Here-Documents Also Supply Data via stdin

```sh
cat <<'EOF'
Hello from a here-document
Literal $HOME
EOF
```

Because the delimiter is quoted, `$HOME` is not expanded by the shell in the body. Here-document data is supplied to `cat`'s stdin, though shells may implement intermediate storage differently; do not assume it is always a separate disk file or a specific pipe.

### Reading Data into a Shell Variable

```sh
IFS= read -r name <<'EOF'
Mai Nguyen
EOF

printf 'Name=<%s>\n' "$name"
```

The `read` command takes data from stdin and stores it in the running shell's `name` variable. `IFS=` and `-r` are used to avoid losing whitespace/backslashes when required by the data. Details about `read`, trailing newlines, and return status should be considered when handling real files.

## 16. Redirecting Command Groups, Functions, and Loops

Not every command needs the same redirection repeated. POSIX shells allow applying redirection to a **command group**.

### Using Brace Groups

```sh
{
    printf 'First result\n'
    printf 'Second result\n'
    printf 'One warning\n' >&2
} > './group-output.log' 2> './group-errors.log'
```

In this group:

- Both result lines go to `group-output.log`.
- The warning message goes to `group-errors.log`.
- All three statements share the redirections placed after `}`.

Remember the `{ ...; }` syntax: a command separator is required before `}`. A normal brace group runs **in the current shell**, whereas a parenthesis group `(...)` runs in a **subshell** context. When a group contains variable assignments, the two differ in scope even though redirection syntax may look similar.

### Using a Loop to Read a File

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Read: <%s>\n' "$line"
done < './fd-input.txt'
```

Here, `< file` redirection applies to the **entire loop**. In many shells, this allows variable assignments inside `while` to persist in the current shell after the loop; that can differ from placing `while` after a pipeline because a pipeline may create a subshell.

### Functions Also Accept Redirection at Call Time

```sh
produce_report() {
    printf 'OK\n'
    printf 'Diagnostic message\n' >&2
}

produce_report > './report.out' 2> './report.err'
```

The function itself does not need to "know" whether output is going to a terminal or a file. The shell sets up descriptors for the function call according to the redirections.

## 17. Paths, Quoting, and Permissions During Redirection

Redirection requires filenames, yet filenames may contain spaces or special characters. Quote path variables:

```sh
output='./logs/report 2026.txt'

# Assume ./logs directory already exists and is writable.
printf '%s\n' 'report data' > "$output"
```

Do not use `> $output` if the value could contain spaces or shell characters. POSIX has specific redirection word expansion rules, and interactive shells can differ from non-interactive ones; **quoting pathnames is the right habit** to avoid edge-case dependencies.

### Risks from Symlinks and Colliding Filenames

The shell opens the redirection target at runtime. If the target path is a symlink, opening `> "$output"` may follow the link to a **real file elsewhere** and truncate its contents. In untrusted directories, there is also a *time-of-check to time-of-use* risk if the path entry is swapped between checking and opening.

Safety principles:

1. Use output directories that you control.
2. Explicitly verify permissions and target before writing; for important data, have an appropriate temporary-file creation and safe replacement strategy.
3. Do not treat `set -C` or prior `[ -e "$file" ]` checks as an absolute race-condition defense.
4. Do not print tokens, passwords, or sensitive configurations to stdout/stderr or public logs.
5. Verify the user, container, current working directory, and process permissions before running automated scripts.

### Descriptors and Permissions

Opening an FD with `>` can fail due to write permissions or a missing parent directory; opening an FD with `<` can fail if the file is missing or lacks read permission. When **redirection fails**, the intended command typically does not run normally; the shell reports an error and the failure status must be checked.

## 18. Caution with Data Ordering and Buffering When Merging Streams

When using `2>&1`, stdout and stderr may go to the same place. However, do not assume line order in the merged file will always reflect the exact order of high-level application statements under all circumstances.

Reasons:

- A program may use different *buffering* for stdout and stderr.
- Multiple processes may write interleaved data into the same pipe or file.
- Large writes can be split into multiple writes, and atomicity rules depend on I/O object type, size, and operating system.

For example, a program calling an stdout print function first and an stderr print function second is **not sufficient** to guarantee both pieces of text appear in that order in every merged log. If a system needs strictly ordered logs, use a dedicated logging mechanism with timestamps/sequence numbers or a single write stream synchronized by design.

### Consequences of Duplicating the Same File Description

When FD `2` is duplicated from FD `1` after FD `1` has opened a file, both descriptors can reference the same *open file description*. This differs from opening the same filename in two independent operations. Even when sharing a reference, however, record interleaving still needs to be designed and tested; do not treat `2>&1` as an automatic synchronizer for all messages.

## 19. How Are File Descriptors Passed to Child Processes?

When the shell creates a child process, it can configure standard descriptors and other descriptors for the child to use. On Unix-like systems, processes generally inherit open descriptors across process creation/execution, **except those closed, marked close-on-exec, or handled specially by the shell**.

This explains why a child program can receive FD `3` opened by the shell:

```sh
(
    exec 3> './extra-stream.log'

    # Child shell writes via FD 3 passed through this invocation,
    # if the FD remains open across creation/execution.
    sh -c 'printf "from child\n" >&3'

    exec 3>&-
)
```

On typical shell/POSIX systems with FD `3` opened as illustrated, the file can receive the line `from child`. However, do not rely on **arbitrary FDs** being forwarded intact by runtimes, shells, wrappers, or sandboxes; certain descriptors may be closed intentionally for security and to reduce resource leaks.

**Comparison with environment variables:** Environment variables and file descriptors are both parts of process state that can affect child launches, yet they **differ in nature**. Environment variables are name–value data; file descriptors are references to open I/O channels. A child modifying an environment variable does not modify the parent's environment; a child writing to a **file/pipe shared via an FD** can affect the shared contents of that resource.

### Closing Descriptors Promptly

Leaving too many FDs open can cause resource leaks, keep pipes from reaching EOF, or hold sockets/files open unnecessarily. When structuring long scripts and child processes, ensure temporary descriptors are closed within the proper scope, or use appropriate application mechanisms to restrict inheritance.

## 20. POSIX sh, Bash, and PowerShell: Similar Symbols Do Not Mean Identical Mechanisms

Some syntax looks similar across shells, yet must not be equated:

| Task | POSIX `sh` | Bash | PowerShell |
| --- | --- | --- | --- |
| Redirect stdout to file | `command > file` | Similar. | `command > file`, but stream/formatting semantics depend on command. |
| Redirect stderr to file | `command 2> errors.log` | Similar. | Also has `2>`, but it is **PowerShell's Error stream** in cmdlet contexts. |
| Merge stderr into stdout | `command >file 2>&1` | Similar; Bash also has `&>file`. | Has `2>&1`, yet operates under PowerShell's stream/object model; do not apply full POSIX semantics verbatim. |
| Merge stdout and stderr into pipeline | `command 2>&1 | next-command` | Supported; Bash also has `|&`. | Has pipelines and stream operations, yet cmdlets pass **objects**, not always stdout bytes. |
| Open FD `3` with `exec 3>file` | Usable in POSIX shells for appropriate FDs. | Usable; has additional extensions. | PowerShell stream `3` is normally the **Warning stream**, not a direct call to OS FD `3`. |
| Discard stdout/stderr | `>/dev/null 2>&1` on Unix-like systems | Similar. | Has `$null`, streams, and its own redirection syntax. |

PowerShell has multiple language-level streams such as Success (`1`), Error (`2`), Warning (`3`), Verbose (`4`), Debug (`5`), and Information (`6`). These are PowerShell channels, **not to be treated directly as a per-cmdlet Unix file descriptor table**. In particular, PowerShell pipelines usually pass objects between cmdlets, whereas POSIX pipelines transmit bytes between processes.

When writing scripts for Windows, check whether you are running **PowerShell**, **CMD**, **Git Bash**, **WSL**, or another POSIX shell. Sharing a few characters like `2>` does not mean all rules for error messages, encoding, or pipelines are compatible.

## 21. Common Mistakes

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| Stderr still appears on terminal despite `>file`. | `>` only redirects FD `1` by default, not FD `2`. | Use `2>errors.log` or `>file 2>&1` as intended. |
| `2>&1 >file` fails to merge errors into file. | Application order is left → right; stderr copied stdout before stdout switched to the file. | Use `>file 2>&1` to send both streams into the file. |
| Old log file becomes empty after running. | `>` can truncate the file before the program writes data. | Use a temporary directory, verify filenames; consider `>>` when appending is intended. |
| `2 >errors.log` does not behave as expected. | Digit `2` is not adjacent to the `>` operator. | Write `2>errors.log`. |
| `printf ... >&3` fails. | FD `3` was not opened, was already closed, or was not inherited. | Open `3>file`/`exec 3>file` in the proper context and manage FD lifecycle. |
| Running `exec >file` makes terminal "stop printing". | Current shell redirected its stdout to the file. | Test in a subshell, or design save/restore stdout steps. |
| Errors do not enter the pipe. | Pipe normally connects only the left command's stdout. | Use `2>&1` on the left command if stderr should enter the pipe. |
| Pipeline reports success even though early command failed. | Normal pipeline status reflects the last command. | Design appropriate exit-code checks; verify what features the shell supports. |
| `2>/dev/null` hides errors yet program still fails. | Discarding stderr does not change the program's exit code. | Write stderr to an appropriate log and check `$?`. |
| OUT/ERR lines appear out of expected order. | Buffering or interleaved process writes. | Use synchronized/timestamped logging when ordering is required. |
| Log path with spaces causes errors. | Filename variable unquoted or parent directory missing. | Use `2>"$log_file"` and verify parent directory. |
| Pasting `exec 3>file` into PowerShell fails. | POSIX FD mechanism differs from PowerShell streams. | Use syntax and APIs suited to PowerShell or native programs. |

## 22. Real-World Scenario: Separating Machine-Readable Output and Diagnostics

A script running a data-checking tool wants to:

- Write result records to stdout so another program can read them.
- Write progress or warnings to stderr so an operator knows what is happening.
- Let the calling program inspect the exit code to distinguish success from failure.

Simple POSIX `sh` pattern:

```sh
#!/bin/sh

printf 'id,status\n'
printf '101,ok\n'
printf '102,ok\n'

printf 'Diagnostic: processed two records\n' >&2

# Demo success. Does not perform real data processing.
exit 0
```

When run directly, both line types may appear on the terminal. Yet the caller can separate them:

```sh
# Assume the script above is saved as report-demo.sh.
sh ./report-demo.sh > './data.csv' 2> './run.log'
status=$?

printf 'Report exit status: %s\n' "$status"
```

Expected results:

- `data.csv` contains only CSV-formatted data.
- `run.log` contains the diagnostic line.
- `status` equals `0` in this illustrative example.

In a pipeline:

```sh
sh ./report-demo.sh | grep ',ok'
```

`grep` receives the stdout lines, not the diagnostic stderr. If the calling command needs to keep machine-readable data clean, **do not mechanically add `2>&1`**, because that injects logs into the data channel.

### Good Design Needs Both Content and Exit Status

You cannot conclude a program succeeded just because stdout is non-empty. It may print partial data and then fail; conversely, a program can succeed without printing anything. In reliable scripts, **data stream**, **diagnostic stream**, and **exit code** serve distinct roles and must be used together.

## 23. Self-Check Exercises

### Exercise 1 — Three Default Descriptors

**Question:** In a typical Unix/POSIX process, what are FD `0`, `1`, and `2` used for respectively?

**Suggested Answer:** `0` is stdin, `1` is stdout, and `2` is stderr. They usually connect to the terminal in an interactive session, yet can be redirected to files or pipes.

### Exercise 2 — Predicting Two Log Files

```sh
sh -c '
    printf "HELLO\n"
    printf "ERROR\n" >&2
' > out.log 2> err.log
```

**Question:** What does each file contain?

**Suggested Answer:** `out.log` contains `HELLO`, and `err.log` contains `ERROR`, assuming redirection and write operations succeed.

### Exercise 3 — Left-to-Right Order

Compare:

```sh
some-command >all.log 2>&1
some-command 2>&1 >only-out.log
```

**Question:** Which statement puts both stdout and stderr into the same file when FDs initially point to the terminal?

**Suggested Answer:** The first statement. `2>&1` must come **after** stdout is redirected to `all.log` so stderr receives that reference. The second statement keeps stderr on the original stdout channel.

### Exercise 4 — Sending Data to stderr

**Question:** Write a `printf` command that prints `warning` to stderr instead of stdout.

**Suggested Answer:**

```sh
printf 'warning\n' >&2
```

### Exercise 5 — Pipes and stderr

```sh
sh -c 'printf "OK\n"; printf "WARN\n" >&2' | grep WARN
```

**Question:** Why does `grep` normally not receive the `WARN` line? Rewrite it so `grep` can read stderr too.

**Suggested Answer:** A pipe connects stdout of the left-hand command to `grep`'s stdin by default, not stderr. You can use:

```sh
sh -c 'printf "OK\n"; printf "WARN\n" >&2' 2>&1 | grep WARN
```

### Exercise 6 — Opening FD `3`

**Question:** Inside a POSIX subshell, how do you open FD `3` to write to `extra.log`, write a line through it, and then close it?

**Suggested Answer:**

```sh
(
    exec 3>extra.log
    printf 'extra\n' >&3
    exec 3>&-
)
```

### Exercise 7 — Distinguishing Closing vs Discarding Data

**Question:** Are `2>/dev/null` and `2>&-` the same?

**Suggested Answer:** No. The first connects stderr to the null device; the second closes FD `2`. A program attempting to write to a closed descriptor may encounter an error.

### Exercise 8 — `>` and `>>`

**Question:** What will the following two commands leave in `log.txt`?

```sh
printf 'one\n' > log.txt
printf 'two\n' >> log.txt
```

**Suggested Answer:** Two lines, `one` and `two`, if no errors occur. The first command creates/truncates the file; the second appends.

### Exercise 9 — Keeping Diagnostic Logs Clean

A script uses stdout to emit JSON for another program, and stderr to print progress. You want to call it in a pipeline without mixing progress into the JSON.

**Question:** Should you use `script | parser` or `script 2>&1 | parser`?

**Suggested Answer:** Use `script | parser` if `parser` should only read JSON from stdout; keep stderr separate or redirect it to a dedicated log. `2>&1 | parser` will inject diagnostics into the data channel.

### Exercise 10 — Exit Code Matter

**Question:** If a command prints an error via stderr and then returns exit code `7`, does using `2>/dev/null` make it succeed?

**Suggested Answer:** No. Redirection only changes where data is sent. The exit code still reflects the program's outcome, and the caller must check `$?` or an `if command; then ... else ... fi` structure.

## 24. Key Takeaways

- A **file descriptor** is a per-process number referencing an open I/O resource; FDs `0`, `1`, and `2` are normally used for stdin, stdout, and stderr.
- **`>`, `>>`, `<`, `2>`** redirect individual descriptors, not name–value variables. Use `>` carefully because it can overwrite file contents.
- **`2>&1` copies where FD `1` points** onto FD `2` at redirection time; **left-to-right order is decisive**: `>file 2>&1` differs from `2>&1 >file`.
- **Pipe `|` normally connects left-hand stdout to right-hand stdin**. Sending stderr into a pipe requires explicit redirection; do not always merge logs into data.
- **`exec 3>file` can open an extra descriptor for the current shell**; close it with `exec 3>&-`. Test inside a subshell to avoid altering the terminal.
- **Data stream, error stream, and exit code are three distinct concepts**. Redirecting stderr to `/dev/null` does not turn failure into success.
- **POSIX sh, Bash, and PowerShell have different stream mechanisms**; use syntax matching the shell running the script, quote paths, and protect important log files.

Understanding how FDs work helps you build clean pipelines, separate logs, control processes, check errors, and automate operating-system tasks transparently, safely, and diagnosably.