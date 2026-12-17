# Distinguishing Terminal Execution from Redirected Input

## 1. One program, two very different execution contexts

Consider a script asking the user to enter a name:

```sh
#!/bin/sh
printf 'Enter name: '
IFS= read -r name
printf 'Hello, %s!\n' "$name"
```

When launched from an interactive terminal, the user sees the prompt, types a name, and presses Enter. However, if invoked as:

```sh
printf '%s\n' 'Minh' | sh ./hello.sh
sh ./hello.sh < './name.txt'
```

then `read` **does not read from the keyboard**, reading instead from **piped stdin** or the file `name.txt`. The prompt may still appear on screen because stdout was not redirected, misleading an observer into thinking the script is waiting for human input.

Even worse, if stdin is already at **EOF** (no data left) and the script ignores `read`'s exit status, `name` can end up empty or misused; if a script waits on a prompt inside CI or cron where nobody can type, the job can fail or hang indefinitely.

This lesson belongs to the **Terminal Interaction** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The module aims to master the shell, quoting, environment variables, I/O streams, pipelines, exit codes, scripting, process control, and distinguishing Bash from PowerShell to automate work **safely and testably**.

After this lesson, you will be able to:

1. Distinguish **terminal/TTY**, **standard input (fd 0)**, stdout (fd 1), stderr (fd 2), and **redirected stdin**.
2. Test whether stdin is attached to a terminal using `[ -t 0 ]` in POSIX sh/Bash and explain why **having a terminal does not mean stdin is a terminal**.
3. Design scripts with two explicit paths: **interactive** with prompts and **non-interactive** accepting inputs via arguments, files, or pipes.
4. Handle `read` safely: extracting data, EOF, final lines lacking newlines, whitespace, timeouts, and exit codes.
5. Keep prompts and diagnostics off stdout when stdout feeds a pipeline.
6. Recognize the impact of SSH, CI/CD, cron, containers, background processes, and Windows PowerShell/CMD environments.
7. Run non-interactive tests so scripts never depend on a nonexistent keyboard or screen.

## 2. The three standard streams and the terminal model

For a typical POSIX process:

| File descriptor | Name | Common default role |
|---:|---|---|
| **0** | stdin | Data source the program reads |
| **1** | stdout | Program output results |
| **2** | stderr | Errors, prompts, and diagnostic messages |

When a process is launched directly from a terminal, all three descriptors **usually** point to the terminal device. Yet that is merely setup performed by the shell or parent process, **not a mandatory rule**. Redirecting a single descriptor can send the three streams to three completely different places.

```mermaid
flowchart LR
    T["User terminal"] -->|"Case A: fd 0"| P["Program"]
    P -->|"fd 1"| T
    P -->|"fd 2"| T
    F["File or producer command"] -->|"Case B: fd 0"| Q["Program"]
    Q -->|"fd 1"| O["Terminal or pipe/file"]
    Q -->|"fd 2"| E["Terminal or log"]
```

A **terminal** supports features regular files lack: live keystroke input, character echo, canonical/raw modes, display sizing, control characters (like Ctrl+C), and foreground process groups where supported.

A **pipe** is also a byte stream, yet it provides no interactive input, line editing, or terminal job control. A **regular file** can be read until EOF without waiting for human typing. Detecting the **type of stdin source** therefore helps a program choose the right behavior.

### 2.1. Distinguish three commonly conflated concepts

- **Program runs in a session with a terminal:** the process/session may have a controlling terminal.
- **stdin is attached to a terminal:** fd 0 currently refers to a terminal device; this is what `[ -t 0 ]` checks.
- **A user is actively ready to interact:** neither of the above guarantees this; the terminal might be unattended, closed, or the program might be running in the background.

A script can have a controlling terminal while stdin is redirected from a file. Conversely, a program running under a pseudo-terminal (PTY) allocated by SSH or a container can see stdin as a terminal even with no human typing.

### 2.2. Each stream redirects independently

```sh
# Keep stdout/stderr unchanged; feed stdin only from a file.
sh ./consumer.sh < './input.txt'

# Stdin comes from a pipe; stdout can still be a terminal.
printf 'hello\n' | sh ./consumer.sh

# Write only stdout to a file; stdin can still be a terminal.
sh ./consumer.sh > './result.txt'

# Stdin from file, stdout to file, stderr still on terminal.
sh ./consumer.sh < './input.txt' > './result.txt'

# Route stderr into its own log.
sh ./consumer.sh < './input.txt' > './result.txt' 2> './error.log'
```

Paths here are hypothetical files; test only inside a **scratch directory**, because the `>` operator creates or truncates the target file **before** the script even runs. Never risk overwriting important files just to test redirection.

## 3. Detecting whether stdin is a TTY with `[ -t 0 ]`

In POSIX sh and Bash, the `test` or `[ ... ]` builtin checks whether a descriptor is attached to a terminal:

```sh
#!/bin/sh

if [ -t 0 ]; then
    printf 'stdin is attached to a terminal\n' >&2
else
    printf 'stdin is NOT attached to a terminal (file/pipe/EOF/...)\n' >&2
fi
```

`-t 0` inspects file descriptor **0**; it **does not** guess whether "the program was started from a terminal window". When stdin is a file, pipe, or closed, the test normally evaluates to false.

### 3.1. Testing across terminal, file, and pipe

Suppose you save the snippet above as `detect-stdin.sh`:

```sh
# Run directly in an interactive shell with terminal stdin.
sh ./detect-stdin.sh

# Stdin from file.
sh ./detect-stdin.sh < './sample.txt'

# Stdin from pipe.
printf '%s\n' data | sh ./detect-stdin.sh

# Supply no usable stdin.
sh ./detect-stdin.sh < /dev/null
```

In the first command, the test returns true **only when a terminal is genuinely attached to fd 0**. When invoked via an IDE runner, CI, or non-interactive terminal, even the first command may print false. The last three normally return false.

### 3.2. Checking stdin, stdout, and stderr separately

```sh
#!/bin/sh

for fd in 0 1 2; do
    if [ -t "$fd" ]; then
        printf 'fd %s: TTY\n' "$fd"
    else
        printf 'fd %s: NOT TTY\n' "$fd"
    fi
done
```

With this script, you can run:

```sh
sh ./inspect-fds.sh
sh ./inspect-fds.sh < ./sample.txt
sh ./inspect-fds.sh > ./fd-report.txt
sh ./inspect-fds.sh 2> ./fd-error.txt
```

| Scenario in a normal terminal session | fd 0 | fd 1 | fd 2 |
|---|---|---|---|
| Direct invocation | TTY | TTY | TTY |
| `< sample.txt` | Not TTY | TTY | TTY |
| `> report.txt` | TTY | Not TTY | TTY |
| `2> error.txt` | TTY | TTY | Not TTY |
| `producer \| consumer` (consumer side) | Not TTY at consumer | Depends on stdout target | Depends on stderr target |

These are **typical expectations**, not guaranteed outputs across all CI/container setups. Actual values depend on how the parent configured descriptors before invoking the script.

### 3.3. Never infer one descriptor from another

Wrong:

```sh
# stdout is still a terminal, yet stdin might come from a pipe.
if [ -t 1 ]; then
    printf 'Ask the user because we have a terminal\n'
    read answer
fi
```

When invoked as `printf 'x\n' | sh ./script.sh`, stdout may still be a TTY (fd 1) while stdin (fd 0) is a pipe. `read` will consume `x` instead of reading the keyboard. **Decide whether to prompt on stdin using `-t 0`, never `-t 1` alone.**

## 4. Types of stdin sources: file, pipe, here-document, EOF

### 4.1. Files and pipes are both non-TTY, yet behave differently

In both cases below, `[ -t 0 ]` inside the consumer usually evaluates to false:

```sh
# File: data already exists on the filesystem.
sh ./consumer.sh < './input.txt'

# Pipe: data may be generated gradually by the producer.
printf '%s\n' 'first' 'second' | sh ./consumer.sh
```

However, **"stdin is not a TTY" does not mean "all data is ready immediately"**. A pipe may have delivered zero bytes yet because the producer is busy, the network is slow, or another process still holds the write end open; `read` can **block** waiting. Files, by contrast, generally return data or EOF immediately.

| stdin source | Might block waiting for future data? | Can hit immediate EOF? | What to watch for |
|---|---|---|---|
| Terminal/PTY | Yes, waits for human or controller app | Yes, on close or EOF action | Prompts, echo, signals, permissions |
| Regular file | Usually does not wait for human typing | Yes, empty file or end reached | Encoding, trailing newline, size |
| Pipe | Yes, while any writer remains open | Yes, once all writers close | Slow producer, early exit, broken pipe |
| FIFO/named pipe | Yes, depends on open flags and writers/readers | Possible depending on open state | Deadlocks and multi-process sync |
| `/dev/null` | No on standard Unix | Yes, immediately | Used to supply "no input" |

Never use `-t` to conclude "this won't block": it only tests terminal attachment. If an operation requires time bounds, enforce timeouts at the appropriate **read/orchestration layer**.

### 4.2. Here-documents and here-strings

POSIX sh supports **here-documents**:

```sh
cat <<'INPUT'
first
second
INPUT
```

`<<'INPUT'` feeds text embedded in the script to `cat`'s stdin without keyboard input. Quoting the delimiter prevents the shell from expanding variables, command substitutions, and related expansions inside the heredoc per shell rules.

Bash also supports **here-strings**:

```bash
read -r value <<< 'one line'
printf 'value=%s\n' "$value"
```

`<<<` **is not part of POSIX sh**; never use it verbatim in `#!/bin/sh` scripts. A Bash here-string supplies the text with a trailing newline, and `read` reads one line.

### 4.3. Do not confuse input and output paths in pipelines

```sh
printf 'alpha\nbeta\n' | sort > './sorted.txt'
```

In this example:

- `sort` gets **stdin from a pipe**, not the keyboard.
- `sort` writes **stdout to a file**, not the terminal.
- `sort`'s stderr may still point to the terminal.
- `sorted.txt` may be created/truncated before `sort` runs.

If the producer fails, the consumer can hit EOF early and exit. Having reached EOF does not prove the producer succeeded; in Bash, consider `pipefail` or per-stage exit checking as needed.

## 5. Reading a line properly: `IFS= read -r`, EOF, and newlines

In POSIX shells, the fundamental pattern for reading one line is:

```sh
IFS= read -r line
```

`IFS=` preserves leading and trailing whitespace rather than splitting fields; `-r` prevents backslashes from acting as `read` escape characters. Whenever preserving exact text—especially filenames—this is far more predictable than bare `read line`.

### 5.1. Always handle `read`'s exit status

```sh
if IFS= read -r line; then
    printf 'Received line: <%s>\n' "$line"
else
    printf 'EOF before reading a complete line\n' >&2
fi
```

`read` normally returns 0 when reading a line ending with the delimiter (usually newline). When EOF arrives before the delimiter, it can return nonzero **even after assigning partial data into the variable**. Thus, if trailing lines without newlines are valid, never discard the value `read` already captured.

Looping over every line, including a final line missing a newline:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line: <%s>\n' "$line"
done < './input.txt'
```

This suits line-delimited text. It does not preserve NUL bytes or arbitrary binary data; if an application needs binary streams, use byte-safe tools/APIs instead of shell variables.

### 5.2. "No line" differs from "empty line"

| Source contents | First `read` usually captures | Conditions to distinguish |
|---|---|---|
| 0-byte file | No line | Immediate EOF |
| File with a single newline | Empty line | Successful read, empty string |
| File with `abc` and newline | `abc` | Complete line |
| File with `abc` and no newline | `abc` | Non-empty value, yet `read` may return nonzero due to EOF |
| Pipe writer hasn't written or closed | No line yet | `read` blocks waiting |

If a username or password **must not be empty**, check string emptiness in addition to checking `read`'s return code. If empty lines are valid data (such as in CSV), do not blindly treat them as errors.

### 5.3. Never read via command substitution when trailing newlines matter

```sh
value=$(cat './input.txt')
```

Command substitution strips trailing newlines per shell rules, and cannot hold NUL bytes in shell variables. Whenever **exact lines or bytes** matter, read directly from fd 0 or a file with a well-defined format contract.

## 6. Designing prompts without polluting stdout

If a script's stdout feeds a pipe or data file, prompts like `Enter value:` must never land on stdout:

```sh
# Risks corrupting output data:
printf 'Enter name: '
IFS= read -r name
printf '%s\n' "$name"
```

When invoked as `./script.sh > result.txt`, the output file contains both `Enter name: ` and the value—breaking downstream parsers.

Prompts belong on **stderr**, and only when genuinely running interactively:

```sh
if [ -t 0 ]; then
    printf 'Enter name: ' >&2
    if ! IFS= read -r name; then
        printf '\nFailed to read input\n' >&2
        exit 2
    fi
else
    printf 'Reading name from non-interactive stdin\n' >&2
    if ! IFS= read -r name; then
        printf 'No complete input line provided\n' >&2
        exit 2
    fi
fi

printf '%s\n' "$name"
```

This snippet intentionally **rejects a final line missing a newline** because `read` returns nonzero; if your contract allows partial final lines, handle it as shown in Section 5.1. Furthermore, `! read` checks only success/failure without capturing `read`'s exact nonzero code—save `$?` without inverting if you need exact exit codes.

### 6.1. Style output only when stdout itself is a terminal

Base device checks on the **stream's destination**:

- **Prompting from stdin:** check `[ -t 0 ]`.
- **Styling/formatting stdout data:** check `[ -t 1 ]` plus content and terminal requirements.
- **Emitting interactive diagnostics on stderr:** check `[ -t 2 ]` when formatting applies only to a TTY.

Example:

```sh
if [ -t 1 ]; then
    printf '%s\n' 'stdout is a terminal; interactive formatting may be considered'
else
    printf '%s\n' 'stdout is not a terminal; emit stable plain text'
fi
```

`-t 1` is **necessary but not sufficient** for ANSI colors; also consider `TERM`, terminal capabilities, `NO_COLOR`, accessibility, and API rules. When emitting JSON, CSV, or machine-readable formats, omit colors and decorative tables even when stdout is a TTY.

## 7. Complete POSIX sh script: choosing the input source intentionally

This example **runs in POSIX sh** (requiring no Bash arrays or `[[ ... ]]`). The tool reads **one name** and prints **one result line**; it overwrites no files and spawns no external utilities.

**CLI contract:**

```text
Usage: greet.sh [--name VALUE | --file PATH | --stdin]

--name VALUE   Use argument value directly; do not read stdin.
--file PATH    Read the first line of a file.
--stdin        Explicitly read the first line from stdin.
--help         Print usage and exit 0.

When no mode is passed:
  - If stdin is a TTY: show prompt and read one line.
  - If stdin is not a TTY: read one line without prompting.

Success: one data line on stdout, exit code 0.
Error: diagnostic message on stderr, nonzero exit code.
```

**Script `greet.sh`:**

```sh
#!/bin/sh

usage() {
    printf 'Usage: %s [--name VALUE | --file PATH | --stdin]\n' "$0"
}

die() {
    code=$1
    shift
    printf 'ERROR: %s\n' "$*" >&2
    exit "$code"
}

# Assigns variable name in the caller's shell.
# Accepts a final line containing text even without a trailing newline.
read_name() {
    name=
    if IFS= read -r name; then
        return 0
    fi
    [ -n "$name" ]
}

mode=
file=
name=

while [ "$#" -gt 0 ]; do
    case "$1" in
        --help|-h)
            usage
            exit 0
            ;;
        --name|--file)
            flag=$1
            [ "$#" -ge 2 ] || die 2 "Missing value for $flag"
            [ -z "$mode" ] || die 2 'Only one input source may be selected'
            [ -n "$2" ] || die 2 "$flag must not be empty"
            if [ "$flag" = '--name' ]; then
                mode=name
                name=$2
            else
                mode=file
                file=$2
            fi
            shift 2
            ;;
        --stdin)
            [ -z "$mode" ] || die 2 'Only one input source may be selected'
            mode=stdin
            shift
            ;;
        *)
            die 2 "Invalid option: $1 (see --help)"
            ;;
    esac
done

# Default: decide from stdin, NOT stdout.
if [ -z "$mode" ]; then
    if [ -t 0 ]; then
        mode=interactive
    else
        mode=stdin
    fi
fi

case "$mode" in
    name)
        : # name was supplied via CLI; do not touch stdin.
        ;;
    file)
        [ -f "$file" ] || die 3 "Not a regular file: $file"
        [ -r "$file" ] || die 3 "Cannot read file: $file"
        if ! read_name < "$file"; then
            die 3 "File lacks a valid first line: $file"
        fi
        ;;
    stdin)
        if ! read_name; then
            die 3 'stdin lacks a valid line'
        fi
        ;;
    interactive)
        printf 'Enter name: ' >&2
        if ! read_name; then
            die 3 'Failed to read name from terminal'
        fi
        ;;
esac

[ -n "$name" ] || die 3 'Name must not be empty'
printf 'Hello, %s!\n' "$name"
```

### 7.1. Key highlights

1. **No prompt when stdin is redirected**: CI pipelines never see misleading prompt text.
2. **Arguments take precedence intentionally**: `--name` leaves stdin untouched regardless of whether fd 0 is a TTY or pipe.
3. **Mutually exclusive sources**: rejects combining `--file`, `--stdin`, and `--name`.
4. **Preserves quoting**: `"$file"` and `"$name"` avoid word splitting and globbing.
5. **Channel separation**: stderr for errors and prompts; stdout for a single result line.
6. **EOF awareness**: `read_name` accepts a non-empty line lacking a trailing newline while rejecting empty input.
7. **Exit code contract**: 2 for CLI errors, 3 for input errors, 0 on success. This is **this example's** convention, not a universal rule across all CLIs.

`read_name` sets a shell variable because **POSIX sh does not mandate `local`**. Using `name=$(read_name)` would run in a subshell and fail to set variables back in the parent; production libraries must namespace variable names carefully to avoid clobbering globals.

### 7.2. Safe test invocations

```sh
# Non-interactive argument.
sh ./greet.sh --name 'Lan Anh'

# Pass one line over a pipe.
printf 'Minh\n' | sh ./greet.sh

# Explicitly read stdin.
printf 'Hoa\n' | sh ./greet.sh --stdin

# File with spaces in its name.
printf 'Ngoc Mai\n' > './user name.txt'
sh ./greet.sh --file './user name.txt'

# Empty input: must return nonzero without prompting.
sh ./greet.sh < /dev/null

# Print help without touching stdin.
sh ./greet.sh --help
```

`printf ... > './user name.txt'` **creates or overwrites a file**, so run it only inside a dedicated scratch directory. The `--file` option reads only the **first line**; that is a domain choice here and unsuitable for tools expected to process entire files.

### 7.3. Limitations to consider

- `[ -t 0 ]` only detects descriptor type; it **does not prove a human operator is present**.
- Reading from an **unclosed pipe** can still block even when stdin is not a TTY. Use timeouts or require files/arguments when fast bounds are needed.
- `--file` checks readability beforehand, yet files/permissions can change before the actual open (**TOCTOU**); handle open/read errors directly.
- `name` is only checked for emptiness. Production validation may restrict length, encoding, domain rules, newlines, and control characters.
- `--name` accepts **one value**; values starting with `-` still work when placed as the argument to `--name`.

### 7.4. Why never "fall back to keyboard" when a pipe is empty?

A common script bug:

```sh
if ! IFS= read -r value; then
    printf 'No data; trying to ask the user...\n' >&2
    # Opening the keyboard when the caller explicitly redirected stdin is dangerous.
fi
```

When the caller runs `script.sh < /dev/null` to **forbid interactive input**, opening the terminal device anyway breaks the contract and can hang CI jobs. The right response is **returning a clear error** or requiring an explicit interactive flag.

## 8. Interactivity is a design choice, not a default fallback

At least three valid CLI strategies exist, depending on audience:

| Strategy | Behavior | Best suited for |
|---|---|---|
| **Interactive by default when TTY** | Prompt if stdin is a TTY; otherwise read stdin per documented format | Dual-purpose tools for humans and automation |
| **Non-interactive by default** | Always require arguments or `--input`; prompt only with `--interactive` | CI/CD, risky operations, system administration |
| **Interactive-only** | Refuse to run if `! [ -t 0 ]` or host lacks support | Setup wizards, interactive secret-entry tools |

Production server administration tools should generally default to **non-interactive** to avoid unexpected waits or leaked secrets. When confirmation is mandatory before a destructive operation, **refuse** to run without a terminal instead of treating stdin EOF as "yes".

### 8.1. `--yes` and `--non-interactive` are not synonymous

`--non-interactive` normally means **do not prompt**, which does not necessarily authorize destructive actions. `--yes` normally indicates consent for a specific confirmation step. For deletions, permission changes, or deployments:

1. Clearly state the action requiring confirmation.
2. Specify which flag explicitly bypasses prompting.
3. Never treat "stdin is not a TTY" as approval.
4. Fail when confirmation is required but neither prompting nor an approval flag is provided.

Never put `read -p` or interactive prompts inside library helpers called from pipelines without a way to disable/control them; callers may lack a terminal.

## 9. Reading directly from `/dev/tty`: intentional uses and limits

On many Unix systems, `/dev/tty` represents the **controlling terminal of the running process** (if present). It differs from `/dev/stdin`: `/dev/stdin` or `/proc/self/fd/0` points to descriptor 0, which may be a file or pipe. Reading `/dev/tty` bypasses caller redirection on stdin.

Conceptual example in a **session with a controlling TTY**:

```sh
# Intentionally prompt on the controlling terminal,
# even when fd 0 reads data from a file.
if [ -r /dev/tty ] && [ -w /dev/tty ]; then
    printf 'Type confirmation from terminal: ' > /dev/tty
    if IFS= read -r answer < /dev/tty; then
        printf 'Received response of %s chars\n' "${#answer}" >&2
    else
        printf 'Could not read confirmation\n' >&2
    fi
else
    printf 'Cannot access controlling terminal\n' >&2
    exit 2
fi
```

This is **not** a pattern to drop into every CLI by default. In CI, PTY-less containers, cron, services, or non-PTY SSH sessions, `/dev/tty` may **fail to open**. Even when openable, it can block forever if nobody types. `[ -r /dev/tty ]` is only a preliminary check; actual open/read operations can still fail if permissions or device state change.

### 9.1. When is it appropriate?

- The tool **mandates** human operator confirmation and documents this requirement in its CLI.
- stdin is dedicated to **business data** (such as a pipeline), while a dedicated confirmation mode uses the controlling terminal.
- The script explicitly rejects running when no terminal exists rather than silently assuming "yes" or hanging.

Never use `/dev/tty` to **bypass the caller's intent** in `< /dev/null` or non-interactive runs. For automation, require documented confirmation flags, policy mechanisms, or separate approval steps.

### 9.2. `tty` and `stty` serve different roles

On Unix:

```sh
# Print the terminal path attached to stdin, if any.
tty

# Check whether fd 0 is a terminal without parsing output.
if [ -t 0 ]; then
    printf 'stdin has a terminal\n'
fi
```

The `tty` utility prints the terminal name or `not a tty` with a nonzero exit code when stdin is not a terminal; **exact text varies**. If you only need a Boolean check, `[ -t 0 ]` is cleaner and avoids parsing `tty`'s stdout.

`stty` inspects/modifies terminal attributes such as echo, canonical mode, and control characters. Calling `stty` when stdin is a pipe or file fails with "inappropriate ioctl for device"; never substitute `stty` for `-t`.

## 10. Bash adds interactive read tools not in POSIX sh

### 10.1. `read -p`, `-t`, and `-s`

In Bash, the `read` builtin adds convenient options:

```bash
#!/usr/bin/env bash

if [[ ! -t 0 ]]; then
    printf 'A terminal is required for interactive input\n' >&2
    exit 2
fi

if IFS= read -r -t 15 -p 'Enter label (15s): ' label; then
    printf '\nLabel: %s\n' "$label"
else
    printf '\nTimed out, EOF, or read error\n' >&2
    exit 3
fi
```

This is **Bash**, not portable POSIX sh. `-p` prints a prompt (in Bash, only when reading from an appropriate terminal), `-t 15` caps wait time, and `-r` preserves backslashes. `[[ ! -t 0 ]]` rejects non-TTY runs up front.

**Do not confuse `read -t` with `[ -t 0 ]`:** one is Bash `read`'s timeout flag, while the other tests whether fd 0 is a terminal. Other shells/versions may implement `read -t` differently, and it is not universal in `/bin/sh`.

### 10.2. Suppressing echo when reading secrets

Bash supports `read -s` to hide typed characters where supported:

```bash
#!/usr/bin/env bash

[[ -t 0 ]] || {
    printf 'A terminal is required to enter a secret\n' >&2
    exit 2
}

if IFS= read -r -s -p 'Enter password: ' secret; then
    printf '\nReceived input (not printed)\n' >&2
    # Pass secret to a secure application API; never echo or log.
else
    printf '\nCould not read password\n' >&2
    exit 3
fi
unset secret
```

Never print sensitive values to stdout/stderr, never leave `set -x` enabled while reading secrets, and avoid passing secrets in CLI arguments visible in process listings when safer mechanisms exist. Storing secrets in shell variables **does not guarantee memory erasure** after `unset`; serious secret handling requires platform-appropriate credential APIs.

### 10.3. `read -d` and byte-delimited protocols

Bash can read up to a custom delimiter via `read -d`, handy for NUL-delimited records:

```bash
printf 'a b\0c d\0' |
while IFS= read -r -d '' item; do
    printf 'Record: <%s>\n' "$item"
done
```

This illustrates Bash's NUL-delimited loop; it is **not portable** to POSIX sh because `read -d` is non-standard. Bash variables cannot hold NUL bytes internally, yet `read -d ''` treats NUL as the **record terminator** without storing it in the variable. For arbitrary binary streams, use proper binary parsers instead of shell `read`.

### 10.4. Reading inside pipelines and variable scope

A Bash pitfall:

```bash
value='before'
printf 'after\n' | while IFS= read -r value; do
    printf 'Inside loop: %s\n' "$value"
done
printf 'Outside: %s\n' "$value"
```

In standard Bash, the `while` stage of a pipeline runs in a **subshell**, so variable assignments inside the loop **do not propagate to the parent shell**. To read one line into a variable in the current shell, redirect directly:

```bash
IFS= read -r value < './input.txt'
printf 'Current value: %s\n' "$value"
```

Bash's `lastpipe` option can alter how the final pipeline element executes in some contexts; never assume defaults without checking. This **process scoping** behavior is separate from whether stdin is a TTY, yet directly impacts turning piped data into shell variables.

## 11. Background tasks, job control, and terminal stdin

In POSIX/Bash with job control, a **background process group reading from the controlling terminal** can receive `SIGTTIN` and be stopped. Thus, a script running `read` from stdin in the background can stall even when a terminal exists.

In an interactive Bash terminal, test with a non-destructive job:

```bash
(
    printf 'Background job trying to read a line\n' >&2
    IFS= read -r answer
    printf 'Received: %s\n' "$answer"
) &
jobs -l
```

Depending on Bash/job control, the background job may show `Stopped (tty input)` due to SIGTTIN, or have stdin redirected/closed per shell rules. That is **not** proof that stdin was originally a file or pipe. Use `jobs` to inspect, then clean up **only your test job** with `fg` or `kill` if needed.

### 11.1. Background automation needs explicit input sources

```sh
# Requires no interactive stdin.
long_task < /dev/null > './task.out' 2> './task.err' &
pid=$!
```

This is a conceptual pattern: `long_task` is a placeholder for a real tool, and `task.out`/`task.err` will be created/overwritten, so test only in a demo directory. When a script must never ask a user, use `< /dev/null` or supply complete args/files; if the script actually requires stdin data, never feed `/dev/null` and ignore EOF errors.

**Do not confuse "backgrounding with `&`" with "requires no stdin".** Define the input source per job contract and inspect exit status via `wait "$pid"` for shell children.

## 12. SSH: remote execution does not guarantee a remote TTY

Over SSH, a program running **on the remote machine** may receive:

- A **pseudo-terminal (PTY)** allocated for an interactive session.
- A **pipe over the SSH connection** when running a remote command without PTY allocation.
- Closed/EOF stdin if the caller passes `-n` or redirects stdin.

Illustrative invocations (run only against **your own authorized hosts**):

```sh
# Interactive SSH sessions normally request/receive a PTY.
ssh example-host

# Disable PTY for remote command: remote stdin is usually not a TTY.
ssh -T example-host 'test -t 0 && echo TTY || echo NOT_TTY'

# Request PTY allocation for remote command.
ssh -t example-host 'test -t 0 && echo TTY || echo NOT_TTY'

# Tell remote command not to read client stdin.
ssh -n example-host 'cat'
```

`example-host` is a placeholder hostname, not a real target. `ssh -T` disables PTY allocation; `ssh -t` requests a PTY, and `-tt` forces requesting one in some cases. PTY allocation can still fail due to server policy/permissions, and **having a PTY does not prove a human operator is watching**.

### 12.1. Data piped over SSH arrives as stdin

```sh
printf 'record-001\n' | ssh -T example-host 'cat'
```

When connected and permitted, bytes flow through the local pipe over SSH into remote stdin. Remote `[ -t 0 ]` evaluates to false even though you typed `ssh` inside a real local terminal window.

This explains a common bug: a remote script calls `read` intending to ask an **admin at a keyboard**, yet actually consumes **a line of piped data sent over SSH**, dropping the first record and breaking the protocol.

### 12.2. Never put prompts inside remote data-processing commands

When a remote command processes a stream, invoking a prompt can hang the job or consume stream data. Instead:

1. Pass full CLI options remotely and quote **for the remote shell boundary**.
2. Use `--non-interactive` modes when supported by the tool.
3. Never force a PTY just to make an interactive tool "run" if the task exchanges machine-readable streams.
4. When human confirmation is genuinely required, keep it **separate** from the data pipeline.

When passing user-supplied values into SSH commands, remember the remote string is often parsed by a remote shell. Never concatenate untrusted input into `eval` or `sh -c` strings; use safe argument/data transfer mechanisms supported by the tool.

## 13. CI/CD, cron, schedulers, and services: never wait on prompts

Non-interactive jobs are started by runners, schedulers, or service managers where **no human sits ready to answer**:

| Environment | Typical reality | Good practice |
|---|---|---|
| CI/CD runner | stdin is pipe/EOF; stdout/stderr captured as logs | Pass config via env/args/files; forbid prompts |
| Cron job | No interactive terminal; stdin may be `/dev/null` | Require complete args; enforce timeouts |
| Service/systemd | Process runs outside user terminal sessions | Avoid TTY prompts; supply secrets/config via service mechanisms |
| Docker/Kubernetes job | Depends on `stdin`/`tty` flags and runtime | Document stdin contract; never assume human reader |
| IDE/test runner | Log pane visible, yet fd 0 may be pipe/closed | Test the exact fd instead of judging by UI |
| SSH remote command | May or may not have a PTY | Pick explicit mode; avoid prompts in pipelines |

In these environments, checking:

```sh
if [ -t 0 ]; then
    printf 'stdin: terminal\n' >&2
else
    printf 'stdin: non-terminal\n' >&2
fi
```

gives **runtime telemetry**, yet never replaces an explicit non-interactive application policy. A CI runner might allocate a PTY intentionally to run TUI tests—that still does not conjure a human to press Enter.

### 13.1. Handling confirmations and secrets without prompts

If a deployment workflow needs an API token, password, or approval, avoid:

```sh
printf 'Approve deployment? ' >&2
read answer
```

in default CI jobs. Better practices:

- Require **explicit approval** in the CI system before the job runs.
- Inject config or secrets via the runner's secrets mechanism without printing values.
- Require an explicit `--approve` flag backed by authorization and audit policies.
- Fail fast to stderr with a nonzero exit code when required inputs are absent.

Never use `yes | destructive_command` to auto-approve risky actions without understanding every prompt the target command might emit.

### 13.2. Exit status when input is absent

A scheduled script should **exit explicitly** on empty stdin:

```sh
if ! IFS= read -r config_line; then
    printf 'ERROR: no configuration received from stdin\n' >&2
    exit 3
fi

[ -n "$config_line" ] || {
    printf 'ERROR: empty configuration line\n' >&2
    exit 3
}
```

This example rejects a line missing a trailing newline per Section 6; adjust it if your protocol accepts partial lines at EOF. The key behavior is **never falling back to an interactive prompt** after the caller passed `< /dev/null`.

## 14. Containers and PTYs: `docker -i` vs. `docker -t`

Docker uses these flags (assuming Docker and images are available; commands below are **reading examples, not mandatory runs**):

```sh
# Keep stdin open for container without allocating a PTY.
docker run --rm -i alpine:latest cat

# Allocate PTY and keep stdin open for interactive shells.
docker run --rm -it alpine:latest sh

# Run a command needing no input; usually omit -it.
docker run --rm alpine:latest sh -c 'printf "ready\n"'
```

| Docker flag | Basic meaning |
|---|---|
| `-i` | Keeps stdin open/connected to the container even if not attached |
| `-t` | Allocates a pseudo-TTY for the container |
| `-it` | Combines both, typical for interactive shells |
| Neither `-i` nor `-t` | Appropriate for batch jobs needing no terminal |

`-i` **does not make stdin a TTY**, because bytes can still come from a pipe. `-t` creates a PTY without guaranteeing a human operator is present to answer prompts. Kubernetes likewise separates `stdin` and `tty` flags on container specs.

### 14.1. Be careful with PTYs when transferring machine-readable data

A PTY can perform **echo, control-character processing, and line-ending translation**, applying terminal semantics. For exact byte streams (archives, binaries, JSONL), forcing a PTY can corrupt data or mix outputs unpredictably.

When transferring byte streams between processes, prefer a **PTY-less** stdin pipe and an explicit data protocol. When an interactive terminal UI is needed, allocate a PTY while handling input, signals, and terminal modes carefully.

### 14.2. Never assume `TERM` proves stdin is a terminal

`TERM` describes terminal type/display capabilities in the environment, not fd 0. A process can inherit `TERM=xterm` while stdin is a pipe/file or no terminal exists. To detect stdin attachment, use `[ -t 0 ]`; for terminal formatting, combine stdout/stderr TTY checks with CLI policy.

## 15. PowerShell: console input, host prompts, and object pipelines are three distinct things

PowerShell is not merely POSIX sh with different syntax. **PowerShell pipelines pass objects** between cmdlets/functions, while native Windows executables use OS stdin/stdout/stderr streams. A PowerShell function can receive **pipeline input** even when the PowerShell process's console stdin is attached to a terminal.

### 15.1. Checking console input redirection via .NET

In hosts supporting the .NET Console API, you can inspect:

```powershell
try {
    $redirected = [Console]::IsInputRedirected
    if ($redirected) {
        'Console standard input is redirected'
    } else {
        'Console standard input is not redirected'
    }
}
catch {
    Write-Warning 'Host does not support checking Console.IsInputRedirected'
}
```

`[Console]::IsInputRedirected` reflects the **.NET process's Console standard input** in supporting environments—not "is this PowerShell function receiving pipeline objects?" or "is a human sitting at the screen?". In PowerShell ISE, editor hosts, notebooks, or background services, the Console API may not behave like a standard console window; handle exceptions or use explicit parameters.

**Never replace Bash `[ -t 0 ]` with `$Host.Name` thinking they are equivalent.** `$Host.Name` identifies the PowerShell host name; it neither proves Console stdin is a terminal nor guarantees the host can prompt right now.

### 15.2. `Read-Host` is a UI operation, unlike reading fd 0 stdin

In PowerShell:

```powershell
$name = Read-Host -Prompt 'Enter name'
"Hello, $name"
```

`Read-Host` invokes input **through the PowerShell host UI**; different hosts render prompts differently. Never treat it as reading raw bytes from fd 0 like POSIX `read`. Scripts run in CI, background jobs, or non-interactive hosts may fail, block, or throw unsupported errors on `Read-Host`.

For automation scripts, make **parameters** the primary configuration source:

```powershell
# File greet.ps1:
param(
    [string]$Name,
    [switch]$Interactive
)

if ($Interactive) {
    try {
        $Name = Read-Host -Prompt 'Enter name'
    }
    catch {
        throw "Could not read name from host: $($_.Exception.Message)"
    }
}

if ([string]::IsNullOrWhiteSpace($Name)) {
    throw 'Provide -Name or -Interactive in an input-capable host'
}

"Hello, $Name!"
```

This example **never prompts automatically when `-Name` is omitted**. The caller must pass `-Interactive` explicitly—essential when scripts run unattended. `throw` raises a terminating error, unlike emitting an `ERROR: ...` string to the Success stream and returning status 0.

### 15.3. PowerShell pipelines pass objects, not default stdin bytes

```powershell
function Convert-Name {
    [CmdletBinding()]
    param(
        [Parameter(ValueFromPipeline)]
        [string]$Name
    )

    process {
        if (-not [string]::IsNullOrWhiteSpace($Name)) {
            $Name.Trim().ToUpperInvariant()
        }
    }
}

'lan anh', 'minh' | Convert-Name
```

Both strings bind to `$Name` in each `process` iteration without needing `Read-Host`. Results flow down the **Success stream** as string objects ready for `Sort-Object` or `ForEach-Object`.

By contrast:

```powershell
Get-Content -LiteralPath '.\names.txt' | Convert-Name
```

reads the file into line objects passed through the object pipeline. That **differs** from POSIX `< ./names.txt` opening fd 0 as a byte stream for a native command.

### 15.4. Never use Bash `< file` syntax verbatim in PowerShell

PowerShell has output redirection operators like `>` and `2>`, yet **Bash/CMD-style `< file` stdin redirection is not supported as a general input redirection operator** in standard PowerShell versions. To feed files into a PowerShell pipeline, use `Get-Content` or explicit cmdlet/function input parameters.

When calling a **native executable** from PowerShell that reads stdin bytes, pipelines or process-start APIs with redirected standard input can supply input. Still, PowerShell can **translate text, encodings, and line endings** between cmdlets and native executables; never assume raw file bytes survive unaltered.

For binary files or exact byte streams, prefer `--input PATH` flags on the native program or .NET stream APIs over line-by-line `Get-Content` piping. Windows PowerShell 5.1 and PowerShell 7 also differ in native-pipe encoding behavior, so test on the target runtime.

### 15.5. Never mix the Success stream with diagnostic messages

In PowerShell, `Write-Output` and bare expressions send data to the **Success stream (stream 1)**, whereas `Write-Verbose`, `Write-Warning`, and `Write-Error` use separate diagnostic streams:

```powershell
function Get-Ids {
    [CmdletBinding()]
    param()

    Write-Verbose 'Fetching list'
    'id-002'
    'id-001'
}

Get-Ids -Verbose | Sort-Object
```

`Sort-Object` receives only the two IDs from the Success stream. Just like keeping POSIX stdout clean, prompts and progress messages must never enter data objects when downstream expects strict types/formats.

**PowerShell takeaway:** design around **API contracts**—parameters, object pipelines, files, or host UI. Never let Console TTY detection dictate every path, because PowerShell accepts inputs through multiple channels.

## 16. Windows CMD: `set /p` is affected by redirected stdin

CMD supports `.bat`/`.cmd` batch scripts. `set /p` reads one line from stdin and can display a prompt:

```bat
@echo off
setlocal DisableDelayedExpansion

set "VALUE="
set /p "VALUE=Enter a value: "
if not defined VALUE (
    echo ERROR: no value received 1>&2
    exit /b 3
)
echo Input received
exit /b 0
```

When batch stdin is redirected, `set /p` can consume the **first line of the file or pipe** instead of reading the keyboard. Always clear `set "VALUE="` beforehand so stale values do not persist on EOF or empty input, and check afterward. **Never treat this pattern as a safe parser for arbitrary CMD input containing metacharacters.**

### 16.1. Reading explicitly from a file instead of prompting

```bat
@echo off
setlocal DisableDelayedExpansion

set "VALUE="
set /p "VALUE=" < "input-demo.txt"

if not defined VALUE (
    echo ERROR: empty file or could not read first line 1>&2
    exit /b 3
)

echo Input accepted
exit /b 0
```

Test only with an actual demo `input-demo.txt`. On Windows, code pages, encodings, and line endings affect how `set /p` reads Unicode text. For long inputs, JSON, strings with special characters, or security-sensitive data, use PowerShell/.NET or a dedicated parser instead of interpolating `%VALUE%` into CMD commands.

### 16.2. CMD has no exact equivalent to `[ -t 0 ]`

CMD has no built-in POSIX `test -t 0` with identical semantics. Do not confuse `if exist CON`, `mode con`, or running inside a `cmd.exe` window with testing whether **current stdin** is an interactive terminal. The `CON` device has special Windows semantics; attempting to open it can fail in CI/services or alter input sources against caller intent.

For automated batch scripts, design **without default prompts**: accept validated arguments, explicit input files, or explicit interactive flags. For untrusted input or complex logic, move parsing into PowerShell or a language with robust APIs.

### 16.3. PowerShell, CMD, and Bash do not share operators

| Task | POSIX sh/Bash | PowerShell | CMD |
|---|---|---|---|
| Read one stdin line | `IFS= read -r x` | Host: `Read-Host`; object pipeline: `process { }` | `set /p "X="` |
| Detect whether fd 0 is a TTY | `[ -t 0 ]` | Console API in supporting host; distinct from object pipeline | No general built-in equivalent |
| Feed file to stdin | `cmd < file` | `Get-Content` to object pipeline or native stdin API | `cmd < file` |
| Pipe output between commands | `producer \| consumer` (byte stream) | `producer \| consumer` (object/native adapter) | `producer \| consumer` (native byte/text) |
| Interactive prompt | `printf ... >&2` + `read` | `Read-Host` | `set /p`, with limitations |
| Missing input error | `printf ... >&2; exit N` | `throw` or `exit N` per contract | `echo ... 1>&2`, `exit /b N` |
| Headless script | stdin may be file/pipe/EOF | May lack host UI/Console while still having object pipeline | stdin may be file/pipe/EOF |

Never copy Bash `read -p` into PowerShell, `Read-Host` into `/bin/sh`, or assume identical redirection syntax and parameter names across all three shells.

## 17. Systematic testing: three streams, exit codes, and no prompts

A script intended for pipelines must be tested not only when **a human types valid input**, but also when stdin is a file, pipe, EOF, missing a trailing newline, and when stdout is redirected.

### 17.1. Recommended test matrix

| Scenario | How to simulate with `greet.sh` from Section 7 | Expected outcome |
|---|---|---|
| Explicit CLI value | `sh greet.sh --name Minh` | Exit 0; one output line; stdin untouched |
| Input file | `sh greet.sh --file input.txt` | Exit 0 if valid first line exists |
| Piped line | `printf 'Minh\n' \| sh greet.sh` | Exit 0; no prompt |
| Empty pipe | `printf '' \| sh greet.sh` | Exit 3; error on stderr |
| stdin at EOF | `sh greet.sh < /dev/null` | Exit 3; exits without waiting for keyboard |
| Empty line | `printf '\n' \| sh greet.sh` | Exit 3 because contract forbids empty names |
| Line missing trailing newline | `printf 'Minh' \| sh greet.sh` | Exit 0; name still accepted |
| Multiple lines | `printf 'A\nB\n' \| sh greet.sh` | Reads only first line per contract |
| Missing CLI argument value | `sh greet.sh --name` | Exit 2; clear error message |
| Two sources at once | `sh greet.sh --stdin --name A` | Exit 2; rejected |
| Output redirected to file | `sh greet.sh --name A > result.txt` | stdout contains only valid data |
| Real interactive run | `sh greet.sh` in terminal with TTY stdin | Prompt on stderr; reads one line |
| CI/cron | Run with stdin `/dev/null` or file | No prompt, never blocks for input |

`greet.sh` must contain the sample script from Section 7, and you must prepare `input.txt`. Commands using `> result.txt` **overwrite the target file**—practice only inside a demo directory.

### 17.2. Capturing stdout, stderr, and exit status separately

In Bash or POSIX sh, inspect all three at once:

```sh
sh ./greet.sh < /dev/null > './greet-out.txt' 2> './greet-err.txt'
rc=$?

printf 'Exit status: %s\n' "$rc"
printf '%s\n' '--- stdout ---'
cat './greet-out.txt'
printf '%s\n' '--- stderr ---' >&2
cat './greet-err.txt' >&2
```

This uses two dedicated test files. With stdin `/dev/null`, the sample script prints no prompt, returns exit code 3, leaves stdout empty, and writes `ERROR` to stderr. **Capture `$?` immediately after the invocation**, or you will read the status of `printf` or `cat`.

*Note on `printf`:* the header prints intentionally use a fixed `%s\n` format string because some shells/utilities parse a format argument starting with `-` as an option. Use the same pattern for other headers:

```sh
printf '%s\n' '--- stdout ---'
printf '%s\n' '--- stderr ---' >&2
```

### 17.3. Automated TTY-less test suite

The following targets Bash on Unix with compatible `mktemp`, `cmp`, and `rm`. It writes only inside a **newly created temporary directory**, checks both success and error paths, and cleans up that exact directory. Place `greet.sh` in the same working directory:

```bash
#!/usr/bin/env bash
set -u

test_dir=$(mktemp -d) || {
    printf 'FAIL: could not create test directory\n' >&2
    exit 1
}
trap 'rm -rf -- "$test_dir"' EXIT

printf 'Hello, Minh!\n' > "$test_dir/expected.txt"
printf 'Minh\n' | sh ./greet.sh \
    > "$test_dir/out.txt" 2> "$test_dir/err.txt"
rc=$?

if (( rc != 0 )); then
    printf 'FAIL: pipe input returned exit %s\n' "$rc" >&2
    exit 1
fi
if ! cmp -s "$test_dir/expected.txt" "$test_dir/out.txt"; then
    printf 'FAIL: stdout mismatch or contaminated with prompt/logs\n' >&2
    exit 1
fi
if [[ -s "$test_dir/err.txt" ]]; then
    printf 'FAIL: stderr non-empty on clean pipe run\n' >&2
    exit 1
fi

sh ./greet.sh < /dev/null \
    > "$test_dir/eof.out" 2> "$test_dir/eof.err"
rc=$?

if (( rc != 3 )); then
    printf 'FAIL: stdin EOF must return 3, got %s\n' "$rc" >&2
    exit 1
fi
if [[ -s "$test_dir/eof.out" ]]; then
    printf 'FAIL: stdout must be empty when input is missing\n' >&2
    exit 1
fi
if ! grep -q '^ERROR:' "$test_dir/eof.err"; then
    printf 'FAIL: missing ERROR message on stderr\n' >&2
    exit 1
fi

printf 'PASS: piped stdin and EOF match contract\n'
```

**Do not run this test from a directory containing precious files unless you understand its redirections.** All test outputs go inside `test_dir` created by `mktemp -d`, and the trap removes only that directory. In shared test environments, pair with proper temp permissions, timeouts, and post-crash cleanup.

### 17.4. Guarding against scripts waiting indefinitely for data

Non-interactive tests should cover the case where **a pipe still has an open writer that hasn't sent data**. While a producer keeps the write end open, `read` in the consumer can block even though `-t 0` is false.

Handling strategies depending on requirements:

- **Orchestrator-level timeouts:** e.g., GNU `timeout` on Linux to bound overall execution; do not assume it is a universal POSIX utility.
- **Read-level timeouts:** Bash `read -t` where suitable; verify shell and input type.
- **Framing protocols:** producer sends explicit byte counts, delimiters, or end messages.
- **Prefer files/arguments over streams:** when determinism and retryability matter.
- **Collect producer statuses:** avoid hanging indefinitely when a producer fails while another process still holds the descriptor open.

Setting a timeout never permits silently accepting truncated data; for JSON, CSV, or transactions, error out and never publish incomplete output.

## 18. Practice exercises with solutions

### Exercise A — Identifying whether stdin or stdout is redirected

A command runs in a terminal:

```sh
printf 'Mai\n' | sh ./greet.sh > './result.txt'
```

**Question:** Where do fd 0 and fd 1 of `greet.sh` point?

**Answer:** fd 0 receives a **pipe** from `printf`, not the keyboard; fd 1 writes to **`result.txt`**, not the screen. stderr can still go to the terminal. `[ -t 0 ]` and `[ -t 1 ]` are both normally false. `result.txt` can be overwritten.

### Exercise B — A terminal window does not prove stdin is a TTY

You run:

```sh
sh ./detect-stdin.sh < './input.txt'
```

**Answer:** Inside the script, `[ -t 0 ]` is normally false even though you typed the command inside a terminal. Descriptor 0 was redirected by the shell to a file; script prompts cannot assume the user will type into stdin.

### Exercise C — Picking the right descriptor for prompts vs. colors

**Task:** Which test checks whether you can prompt on stdin: `[ -t 0 ]` or `[ -t 1 ]`? Which check helps decide whether to color stdout?

**Answer:** Check **fd 0** for interactive stdin input; check **fd 1** for stdout formatting. Coloring also requires checking formatting policy and terminal capabilities, not `-t 1` alone.

### Exercise D — EOF vs. empty line

Compare:

```sh
printf '' | sh ./greet.sh
printf '\n' | sh ./greet.sh
```

**Answer:** The first sends stdin straight to EOF with zero lines. The second sends **one empty line**. The sample script in Section 7 returns code 3 for both because names cannot be empty, yet the **underlying causes differ**; protocols that allow blank lines must distinguish them.

### Exercise E — Final line missing a newline

```sh
printf 'Minh' | sh ./greet.sh
```

**Answer:** POSIX `read` may return nonzero on hitting EOF before a newline, even though it assigned `Minh` to the variable. The `read_name` function in the sample script accepts non-empty values, so it still outputs `Hello, Minh!` with exit code 0.

### Exercise F — Why use `IFS= read -r`?

**Answer:** `IFS=` preserves leading/trailing whitespace when reading into a single variable, and `-r` prevents `read` from treating backslashes as escapes. Both are crucial when input contains paths, backslashes, or text that must stay intact. Reads still follow line delimiters and cannot store NUL bytes in variables.

### Exercise G — Why can a pipe block even when not a terminal?

**Question:** Does `[ -t 0 ]` returning false prove `read` will never wait?

**Answer:** No. A pipe can still have an open writer that has neither sent a newline nor closed yet, causing `read` to block. `-t` only reports whether an fd is a terminal, not whether bytes are ready. Add timeouts or explicit input protocols when timing matters.

### Exercise H — Prompt polluting stdout

```sh
printf 'Enter value: '
IFS= read -r value
printf '%s\n' "$value"
```

**Task:** Fix it so stdout carries only data, and prompt only when stdin is a terminal.

**Answer:**

```sh
if [ -t 0 ]; then
    printf 'Enter value: ' >&2
fi

if ! IFS= read -r value; then
    printf 'ERROR: missing complete input line\n' >&2
    exit 3
fi

printf '%s\n' "$value"
```

In this short solution, a final line lacking a newline is treated as an error per the chosen contract. To accept it, use the `read_name` pattern from Section 7.

### Exercise I — Should a script silently fall back to reading `/dev/tty`?

An application runs in CI with stdin `/dev/null`. It hits EOF and then tries opening `/dev/tty` to prompt anyway.

**Answer:** Never by default. CI may have no controlling terminal, and doing so violates the caller's **non-interactive** choice. The script should return a clear error code when data is missing, or require an explicit `--interactive` flag for human-driven tools.

### Exercise J — Why can an SSH command receive non-TTY stdin?

```sh
printf 'ABC\n' | ssh -T example-host 'cat'
```

**Answer:** `ssh -T` disables pseudo-terminal allocation. Remote stdin is forwarded from the client's pipe over SSH, so it is not a terminal. `cat` reads the data without prompting. `example-host` is a placeholder, not a real host to connect to.

### Exercise K — Can PowerShell receive pipeline objects even when Console stdin is unredirected?

```powershell
'a', 'b' | ForEach-Object { $_.ToUpperInvariant() }
```

**Answer:** Yes. Here the PowerShell pipeline passes string objects between cmdlets/scriptblocks; `[Console]::IsInputRedirected` reports on the Console process's standard input, **not** whether a function is receiving pipeline objects. For PowerShell data, use parameter binding and a `process` block.

### Exercise L — What does CMD `set /p` read when stdin is redirected?

```bat
@echo off
set "NAME="
set /p "NAME=" < "name.txt"
```

**Answer:** `set /p` reads a line from `name.txt` rather than waiting on the keyboard. Always check file existence, encoding, EOF, and empty values. Never interpolate untrusted `%NAME%` directly into complex CMD commands due to batch metacharacters and variable expansion rules.

### Exercise M — Is `TERM=xterm` enough to permit keyboard prompting?

**Answer:** No. `TERM` is an environment declaration of terminal capabilities and can exist even when fd 0 is redirected. In POSIX sh/Bash, check `[ -t 0 ]` if policy relies on TTY stdin, and still handle EOF, interrupts, and timeouts.

### Exercise N — Designing a safe deployment CLI

A deployment script runs in headless CI and asks to confirm deleting an old environment. Should it auto-select "yes" when `[ -t 0 ]` is false?

**Answer:** No. Non-TTY stdin **must never be interpreted as approval**. Require explicit approval in the CI platform and a permission-checked confirmation flag. Without valid approval/flags, fail and stop before modifying resources. This is a business/security constraint, not merely stdin mechanics.

## 19. Summary and references

The core principle of this lesson: **"Having a terminal window" is not "fd 0 is a TTY", and "stdin is not a TTY" is not "input is immediately ready".**

Key decisions to remember:

1. **POSIX sh/Bash:** use `[ -t 0 ]` for stdin, `[ -t 1 ]` for stdout, and `[ -t 2 ]` for stderr—each can differ.
2. **Choose input sources intentionally:** CLI arguments, files, pipes, heredocs, or terminal. Never sneak back to the keyboard when the caller redirected stdin.
3. **Read text carefully:** `IFS= read -r` preserves backslashes/whitespace, while still requiring checks for EOF, blank lines, missing final newlines, and NUL bytes.
4. **Separate UI from data:** put prompts/diagnostics on stderr or appropriate host UI; keep stdout/Success stream strictly compliant with the data contract.
5. **Non-interactive never means auto-approve:** CI, cron, services, and SSH scripts must reject unanswerable prompts instead of silently taking destructive actions.
6. **A PTY does not prove a human is present:** `ssh -t`, Docker `-t`, or emulated terminals can make stdin a TTY without anyone typing.
7. **PowerShell/CMD differ from Bash:** PowerShell has object pipelines and host `Read-Host`, while CMD has `set /p` and lacks POSIX `test -t 0`.
8. **Test all three dimensions:** stdout data, stderr diagnostics, and exit codes across TTY, files, pipes, EOF, empty input, missing newlines, and timeouts.

**Conclusion:** Reliable scripts never guess input origins from how they were launched. They inspect the right descriptor, document explicit input contracts, keep output clean, and handle absent users with explicit errors or configuration—forming the foundation for tools reusable across terminals, SSH, pipelines, CI/CD, containers, and automation systems.

### Technical references

- [POSIX Shell Command Language — Redirection, Parameters, Command Execution](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX `test` — `-t` test](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/test.html).
- [POSIX `read` utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/read.html).
- [GNU Bash Manual — Bash Builtins (read)](https://www.gnu.org/software/bash/manual/html_node/Bash-Builtins.html).
- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Job Control Basics](https://www.gnu.org/software/bash/manual/html_node/Job-Control-Basics.html).
- [OpenSSH manual — ssh(1), `-t`, `-T`, `-n` options](https://man.openbsd.org/ssh.1).
- [Docker CLI reference — docker container run](https://docs.docker.com/reference/cli/docker/container/run/).
- [Microsoft Learn — about_Pipelines (PowerShell)](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipelines).
- [Microsoft Learn — Read-Host](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/read-host).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — Console.IsInputRedirected](https://learn.microsoft.com/en-us/dotnet/api/system.console.isinputredirected).
- [Microsoft Learn — Windows CMD command reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).