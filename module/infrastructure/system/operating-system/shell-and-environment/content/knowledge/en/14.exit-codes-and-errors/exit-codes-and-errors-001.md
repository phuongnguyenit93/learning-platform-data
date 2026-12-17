# Conventions for Success, Failure, and Exit Codes

> **Chapter:** Exit Codes and Errors
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate work safely and testably.

When running a command in the terminal, we usually look at **what it prints**. However, for shell scripts, CI/CD, and programs that invoke other processes, an even more important question is: **Did the command that just ran succeed or not?** On Unix/POSIX systems, programs and shells communicate results through the **exit status** (often called the *exit code*). By widespread convention, **`0` indicates success; a non-zero value indicates an unsuccessful outcome or a state that requires handling**.

A command can print nothing and still succeed. It can also print valid data and then terminate with a non-zero code. In particular, tools like `grep` use code `1` to indicate **no matching lines were found**, which may be a normal business outcome rather than a system failure. Therefore, writing reliable scripts is not just checking `$? -ne 0`, but also **understanding the command's exit code contract and preserving important statuses across processing steps**.

This lesson explains the core conventions in POSIX `sh` and Bash, differences involving pipelines, signals, and `set -e`, and then compares them with PowerShell and CMD on Windows.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the **exit code** as a control result, distinct from stdout text and stderr messages.
2. Understand the convention `0 = success`, `non-zero = failure/special status`, and why the meaning of specific codes depends on the program.
3. Read and save `$?` in POSIX `sh`/Bash **immediately after the command being checked**.
4. Use `if`, `&&`, `||`, `exit`, and `return` to turn statuses into clear branching logic.
5. Distinguish **no data found** from **execution error** when using `grep`, `test`, or similar tools.
6. Understand how pipelines choose an exit code, the limitations of `set -e`, and the difference between `pipefail` and standard POSIX rules.
7. Recognize exit codes caused by signals, command-not-found errors, permission errors, and integer range limitations.
8. Track the status of background processes using `wait`.
9. Use `$LASTEXITCODE`/`$?` in PowerShell and `ERRORLEVEL` in CMD without mechanically applying Bash rules.
10. Design scripts and automated tests so that exit codes are consistent, stderr is helpful, and errors are never masked.

## 2. Three Channels for Observing a Command's Result

A process typically has three standard descriptors: `0` (**stdin**), `1` (**stdout**), and `2` (**stderr**). In addition to the data read/written through those descriptors, a process also finishes with a **status**.

```mermaid
flowchart LR
    A["Shell invokes program"] --> B["Running process"]
    I["stdin — FD 0"] --> B
    B --> O["stdout — FD 1: data"]
    B --> E["stderr — FD 2: diagnostics"]
    B --> C["Exit status: status code"]
    C --> D["Shell / CI / parent process decides next step"]
```

These three pieces of information have different meanings:

| Channel | Purpose | Examples |
| --- | --- | --- |
| **stdout** | Normal output data for users or other programs to read. | File listings, JSON, CSV, calculation results. |
| **stderr** | Error messages, warnings, diagnostics; some tools also use it to print progress. | `permission denied`, missing config, warning messages. |
| **exit status** | Control status for the caller to evaluate the result. | `0`, `1`, `2`, `7`... depending on the program's contract. |

**Do not infer the exit code from displayed content.** A command can write warnings to stderr yet return `0` if it still completes its task; conversely, a program can return a non-zero code without printing any message.

Safe example that only spawns a child process:

```sh
sh -c 'printf "DATA\n"; printf "WARNING\n" >&2; exit 7'
status=$?
printf 'Exit status: %s\n' "$status"
```

The child program prints `DATA` to stdout, `WARNING` to stderr, and then returns code `7`. The subsequent `printf` command shows that the saved status is `7`.

## 3. Foundational Convention: `0` and Non-Zero

In shells and Unix/POSIX utilities, the primary convention is:

- **`0`**: the command succeeded according to its own definition.
- **Non-zero**: an error occurred or a result **did not satisfy the condition the command was checking**.

The second point needs to be understood carefully. Code `1` does not always mean "the program crashed"; it can indicate a **false condition**, **no results found**, **differences between two files**, or another domain status.

```sh
sh -c 'exit 0'
printf 'Code A: %s\n' "$?"

sh -c 'exit 5'
printf 'Code B: %s\n' "$?"
```

Output:

```text
Code A: 0
Code B: 5
```

Calling `sh -c` ensures `exit` runs in a **child shell** and does not close your interactive terminal session.

### What Does Success Mean?

A check command like `grep` succeeds when it finds a pattern; `cmp` succeeds when two inputs are equal; `test` succeeds when a condition is true; a file-download program succeeds when it completes according to its rules. Therefore, **success means "according to the command's contract,"** not necessarily "side effects occurred" or "output was produced."

## 4. `$?`: Reading the Status of the Last Command in POSIX sh/Bash

In POSIX shell and Bash, the special parameter **`$?`** holds the exit code of the **most recently completed pipeline or command according to shell rules**.

```sh
sh -c 'exit 9'
result=$?

printf 'Saved status: %s\n' "$result"
```

The output is `Saved status: 9`.

### Why Must It Be Saved Immediately?

Every subsequent command executed can **overwrite `$?`**:

```sh
sh -c 'exit 9'

printf 'This printf succeeds\n'
printf 'Current status: %s\n' "$?"
```

The `Current status` line typically prints `0`, because the most recent command before it was the succeeding `printf`. Code `9` from `sh -c` was overwritten in `$?`.

Good habit:

```sh
some_command
code=$?

# From here, you can log or do other work without losing the code to inspect.
printf 'some_command returned %s\n' "$code"
```

`some_command` is just an illustrative name. To test independently, replace it with `sh -c 'exit 9'`.

### `$?` Is Not a Static Environment Variable

`$?` is a **special parameter managed by the shell**, not a regular name-value variable that a child program can directly mutate in the parent shell. Each process has its own exit status; the parent shell or invoking application receives and interprets that status.

## 5. Exit Code Numbers Have Limits: Do Not Treat Them as Arbitrary Integers

Typical Unix/POSIX shells exchange exit codes within an effective range **from `0` to `255`**. According to POSIX, if an application uses `exit n`, only appropriately specified values should be chosen; values outside the standard range may behave differently across shells.

For example, Bash often applies the rule of taking the low-order bits when passing an exit code, so `exit 256` may be observed as `0`. **Do not rely on this**: an error code turning into `0` can trick CI into thinking a job succeeded.

```sh
# Use small exit codes; do not use overly large values.
sh -c 'exit 42'
code=$?
printf 'Code=%s\n' "$code"
```

**Best practice:** For scripts you design yourself, pick a small, well-defined, documented set of codes; for example, `0` for completion, `2` for invalid input, and `3` for data access errors. This is an **application contract**, not a mandatory code table for all programs.

## 6. `exit`: Terminating a Shell or Script with an Explicit Code

The `exit N` command instructs the current shell to terminate with code `N`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT\n' "$0" >&2
    exit 2
fi

printf 'Received: %s\n' "$1"
exit 0
```

Structure:

- When arguments are missing or excessive, the script prints a message to **stderr** and calls `exit 2`.
- When input is valid under the example condition, the script prints data to stdout and calls `exit 0`.
- If a parent shell invokes the script with `sh script.sh`, it can read `$?` after the script finishes.

### Do Not Run `exit` Directly in an Interactive Session to Test

If you type `exit 2` directly in your main interactive shell, you may terminate that terminal session. When practicing, invoke it via `sh -c 'exit 2'` or run a child script.

### `exit` Without Arguments

An `exit` command without a specified number uses the status of the last executed command per shell rules, but that status is easily altered by diagnostic operations. If the goal is to propagate a caught error, save and pass an **explicit code**:

```sh
sh -c 'exit 7'
code=$?

printf 'Child returned %s\n' "$code" >&2
# In a real script, if you need to preserve the child's code:
exit "$code"
```

The snippet above contains `exit "$code"` and should be run **inside a child script**, not pasted verbatim into an interactive terminal.

## 7. `return` in a Function Differs from `exit` in a Script

In POSIX `sh` and Bash, a function can use **`return N`** to finish the **function** and report a status to the caller without terminating the entire shell.

```sh
check_number() {
    case "$1" in
        ''|*[!0123456789]*)
            printf 'Expected digits only\n' >&2
            return 2
            ;;
        *)
            return 0
            ;;
    esac
}

if check_number '123'; then
    printf 'Valid number\n'
else
    printf 'Invalid input\n'
fi
```

- `return 0`: condition succeeded.
- `return 2`: the function reports a data issue.
- `exit 2` inside a function terminates the running shell/script instead of just returning control to the caller.

A function without an explicit `return` typically has the status of the last command it executed. Therefore:

```sh
do_work() {
    sh -c 'exit 7'
    printf 'Done\n'
}
```

if the `printf` line succeeds, the function can return `0` even though the previous step returned `7`. To ensure errors propagate upward, you must check or return the code deliberately.

### Do Not Arbitrarily Use `return` at the Script Level

`return` is not a direct replacement for `exit` in all contexts. In POSIX shell, it is meant for functions and cases where a shell is processing a dot-sourced script; at the top level of a normal script, `return` can cause an error. Use `exit` when you want to terminate a child script process.

## 8. `if` and `test`: Command Success Is the Condition

In the shell, `if` does not require a Boolean expression like other programming languages. It executes **a command or command list** and checks the exit status:

- **`0`**: condition is true; run the `then` branch.
- **Non-zero**: condition is not true; evaluate `elif` or `else`.

```sh
if sh -c 'exit 0'; then
    printf 'Then branch\n'
else
    printf 'Else branch\n'
fi
```

The result is `Then branch`.

The `test` builtin and the `[ ... ]` form provide test commands whose exit codes follow that convention:

```sh
count=5
limit=10

if [ "$count" -lt "$limit" ]; then
    printf 'Under limit\n'
fi
```

`[` is a command name; there must be spaces after `[` and before `]`, and data variables should be quoted appropriately.

### Difference from Boolean Numbers in Arithmetic Expressions

In C-style arithmetic expressions, **`0` usually represents false**, and non-zero represents true. However, in **shell exit status**, `0` means **success**. For example:

```sh
count=5

# The numeric value of the expression is 1 if count > 0.
numeric_truth=$((count > 0))
printf 'Numeric truth=%s\n' "$numeric_truth"

# The status of [ ... ] is 0 when the condition is true.
if [ "$count" -gt 0 ]; then
    printf 'Condition command succeeded\n'
fi
```

These two conventions belong to **two different layers**; do not invert them when switching between arithmetic expressions and conditional commands.

## 9. `&&` and `||`: Control Flow by Exit Code

POSIX shell has two operators that connect command lists based on status:

- `A && B`: only run `B` if `A` returns **`0`**.
- `A || B`: only run `B` if `A` returns **non-zero**.

Examples:

```sh
sh -c 'exit 0' && printf 'First succeeded\n'
sh -c 'exit 7' || printf 'First failed\n'
```

Output:

```text
First succeeded
First failed
```

### Pitfall: `A && B || C` Does Not Always Replace if–else

```sh
sh -c 'exit 0' &&
    sh -c 'exit 4' ||
    printf 'Fallback executed\n'
```

Even though command `A` succeeded, command `B` failed, so `C` still runs. Therefore, the `A && B || C` syntax is **not strictly equivalent** to:

```sh
if A; then
    B
else
    C
fi
```

In the `if` form, the `else` branch only depends on the result of **condition `A`**, not on an error in **branch body `B`**. For multi-step error handling, `if ...; then ...; else ...; fi` is usually clearer.

### Exit Code of the Entire Command Chain

The final status of `A && B` or `A || B` depends on the last command that was actually executed. Do not treat the chain's result as an automatic record containing every error that occurred.

## 10. `!` Inverts the Condition but Loses the Original Error Code

The `!` operator before a pipeline/command in POSIX shell inverts the **logical status**:

```sh
if ! sh -c 'exit 7'; then
    printf 'Child did not succeed\n'
fi
```

This is convenient when you only care "did it succeed or not?". However:

```sh
if ! sh -c 'exit 7'; then
    printf 'Status inside branch: %s\n' "$?"
fi
```

The value of `$?` inside the branch reflects that the **negation** succeeded (typically `0`), **no longer the `7`** from the original command.

If you want the original code:

```sh
sh -c 'exit 7'
code=$?

if [ "$code" -ne 0 ]; then
    printf 'Original code=%s\n' "$code"
fi
```

**Rule:** Use `!` to ask "did it fail?"; if you need to classify specific errors, save the status before another command or a negation changes how it is observed.

## 11. `grep` Code `1` Is Not Necessarily a System Error

`grep` is a classic example of an exit code representing a **search result**:

| `grep` Status | Common Meaning |
| --- | --- |
| `0` | At least one matching line was found. |
| `1` | No matching lines were found. |
| Greater than `1` | An error occurred (e.g., I/O, syntax); commonly `2`. |

Self-contained example without creating files:

```sh
printf 'alpha\nbeta\n' | grep -F 'alpha'
code=$?
printf 'Match code=%s\n' "$code"

printf 'alpha\nbeta\n' | grep -F 'gamma'
code=$?
printf 'No match code=%s\n' "$code"
```

Typical output includes:

```text
alpha
Match code=0
No match code=1
```

**Note:** This is a pipeline; when `grep` is in the final position, `$?` reflects `grep`'s status under normal pipeline rules. If an earlier command fails while `grep` returns `0`, the earlier error can be masked. The pipeline section below analyzes this in detail.

### Distinguishing No Match from File Read Errors

```sh
file='./sample.txt'
needle='WARN'

grep -F -e "$needle" "$file"
code=$?

case "$code" in
    0)
        printf 'Co dong khop\n'
        ;;
    1)
        printf 'Khong co dong khop\n'
        ;;
    *)
        printf 'Loi tim kiem, code=%s\n' "$code" >&2
        exit "$code"
        ;;
esac
```

In this example, `file` is an illustrative path: before running, ensure the file exists or intentionally allow a read error to observe the `*` branch. `-F` searches for a literal string, and `-e` ensures a pattern starting with `-` is still treated as search data.

An application might consider **no WARN present** a business success even though `grep` returns `1`; the application must **interpret and translate** that condition transparently rather than applying a blanket rule that "any nonzero means a broken system."

## 12. `diff`, `cmp`, `test`, and Tool-Specific Exit Code Meanings

`grep` is not the only tool where code `1` carries domain meaning. Many utilities use statuses to express conditions:

| Command | Status `0` | Status `1` | Other Status |
| --- | --- | --- | --- |
| `grep` | Pattern found. | Pattern not found. | Usually indicates an error. |
| `diff` | Two inputs do not differ. | Two inputs differ. | Usually a comparison error. |
| `cmp` | Two inputs are identical. | Two inputs differ. | Usually an error. |
| `test` / `[ ... ]` | Condition is true. | Condition is false. | May report syntax error or invalid arguments. |

`test` example:

```sh
[ 3 -lt 5 ]
printf '3 < 5 status=%s\n' "$?"

[ 5 -lt 3 ]
printf '5 < 3 status=%s\n' "$?"
```

Output is `0` then `1`.

If a comparison tool reports a **difference** with status `1`, that may be the expected output a test suite needs to detect, not a launch error. Conversely, codes greater than `1` usually need to be handled as errors where the comparison could not be performed.

**Do not standardize the meaning of codes `2`, `3`, `4` across all programs.** They are not mandatory universal codes across every CLI; read the specific documentation for each tool.

## 13. Error Conventions in Scripts You Design

For scripts you write yourself, clearly document the **exit contract** right in the help output or documentation:

| Example Code | Application-Defined Meaning |
| --- | --- |
| `0` | Valid task completion, including when no lines needed processing. |
| `2` | Invalid input parameters or script invocation syntax. |
| `3` | Unable to read input data or environment check failed. |
| `4` | Unable to write output or data processing step failed. |

The table above is a **design example**, not a global standard. Another project may choose different codes, as long as it ensures:

1. `0` is reserved for the declared success cases.
2. Each non-zero code has an explainable meaning.
3. Codes do not needlessly conflict in confusing ways with shell/infrastructure conventions.
4. Child scripts returning errors are handled, translated, or propagated **intentionally**.
5. Diagnostic messages explain enough for investigation without leaking secrets.

### Do Not Send Output Data to stderr Just to Indicate Failure

If a program produces machine-readable output (CSV/JSON) but encounters an error, diagnostic messages should go to stderr. The exit code reports the status; stdout must still follow the data contract—for instance, remaining empty or containing partial results as designed.

## 14. Redirection Can Hide Messages Without Changing Status

Redirection changes **where data is written**; it does not automatically alter a program's exit code:

```sh
sh -c 'printf "diagnostic\n" >&2; exit 7' 2>/dev/null
code=$?

printf 'Exit status=%s\n' "$code"
```

The output is `Exit status=7`, without displaying the `diagnostic` line.

Common operators:

| Syntax | Effect |
| --- | --- |
| `command >out.log` | Write stdout to file; stderr stays on its current channel. |
| `command 2>err.log` | Write stderr to a separate file. |
| `command >all.log 2>&1` | Direct stdout to file, then duplicate stderr to stdout. |
| `command 2>/dev/null` | Discard stderr on Unix-like systems, without changing the result. |
| `command >/dev/null 2>&1` | Discard both stdout and stderr; exit code must still be checked. |

### Redirection Order Still Matters

`command >out.log 2>&1` differs from `command 2>&1 >out.log` because redirections are applied by the shell **from left to right**. To save both data and errors to the same file, the first form is typically used; however, for machine-readable data, merging stderr into stdout can **corrupt the output file with error logs**.

### Redirection Itself Can Fail

If the shell cannot open the redirection target, the intended command may **not run normally** and the shell returns a failure status. Therefore, "the program produced no output" may stem from an **I/O setup failure**, not necessarily from internal program logic.

## 15. Pipelines: By Default, Status Usually Belongs to the Last Command

A pipeline:

```sh
producer | consumer
```

normally connects `producer`'s stdout to `consumer`'s stdin. In many common POSIX shells, the **exit status of the entire pipeline is the status of the last command** (unless an option changing this rule is enabled).

Example:

```sh
sh -c 'exit 7' | cat
code=$?

printf 'Pipeline status=%s\n' "$code"
```

`cat` simply reads empty input and finishes successfully; thus `Pipeline status` is usually `0` even though `sh -c 'exit 7'` failed.

This matters when using:

```sh
grep -F 'ERROR' events.log | cut -d '|' -f 3 | sort
```

`sort` succeeding does not prove `grep` read the data successfully, let alone that an `ERROR` line existed.

### Do Not Confuse stdout with Exit Code

A pipeline can print nothing and return `0`; another pipeline can print data before failing. **Output line count is not a reliable method to infer the outcome of every step.**

## 16. Bash `pipefail`: Benefits and Limitations

Bash supports:

```bash
set -o pipefail
```

When this option is enabled, the pipeline status is the **non-zero status of the rightmost failing command**, or `0` if all commands succeed.

Bash example:

```bash
#!/usr/bin/env bash

set -o pipefail

bash -c 'exit 7' | cat
code=$?

printf 'Pipeline code=%s\n' "$code"
```

The result is typically `Pipeline code=7`. If multiple commands fail in a pipeline, Bash selects the **rightmost failing command**, not chronologically the first error code.

**Caution:**

- `pipefail` is **not guaranteed to exist in every `/bin/sh`**; only use it when you know the target shell supports it.
- `grep` finding no matches returns `1`, which can cause a data pipeline to be treated as "failed" even though business logic considers that a normal outcome.
- When `head` reads enough lines and closes the pipe, an upstream command may receive `SIGPIPE`; `pipefail` can make the pipeline status different from what the user expects.
- `pipefail` does not replace handling errors according to **each tool's contract**.

A common Bash statement is:

```bash
set -euo pipefail
```

This combines multiple options with distinct effects: `-e` governs stopping on command failures in certain contexts, `-u` handles unset variables, and `pipefail` affects pipeline exit codes. It **does not create an "absolute safe mode"** and is not verbatim compatible with every POSIX shell.

## 17. Bash `PIPESTATUS`: Inspecting Each Code in a Pipeline

Bash provides the special array `PIPESTATUS`, containing the statuses of commands in the **most recent pipeline**. To read them, you must capture them **immediately after the pipeline**:

```bash
#!/usr/bin/env bash

bash -c 'exit 7' | cat

# Capture before any subsequent command changes PIPESTATUS.
statuses=("${PIPESTATUS[@]}")

printf 'First=%s, second=%s\n' "${statuses[0]}" "${statuses[1]}"
```

Typical output:

```text
First=7, second=0
```

Why use `statuses=("${PIPESTATUS[@]}")`? Running `printf` or another command can update `PIPESTATUS`. Copying immediately into a regular array preserves the evidence for reporting later.

**This is a Bash-specific feature.** A `#!/bin/sh` script that needs to run with Dash or other POSIX shells should not expect the `PIPESTATUS` array to exist. If you need per-step statuses on a generic POSIX shell, consider organizing steps sequentially through controlled intermediate files/channels and checking the status of each step.

### Status When Using `! pipeline`

The `!` token inverts the status of the entire pipeline. When you need to investigate individual steps, do not draw conclusions from the negated status; save the needed values before applying logical transformations.

## 18. `set -e` Is No Substitute for Deliberate Error Handling

In many shells, `set -e` (*errexit*) causes the shell to exit in certain cases when a command returns a non-zero status. However, the rule has **many contextual exceptions**, such as conditions in `if`, `while`, components of `&&`/`||` lists, negation `!`, and certain pipeline/function situations.

Bash example:

```bash
#!/usr/bin/env bash
set -e

printf 'Start\n'
bash -c 'exit 5'
printf 'End\n'
```

In this simple case, the script stops after the failing child command; the `End` line is not printed.

Conversely:

```bash
#!/usr/bin/env bash
set -e

if bash -c 'exit 5'; then
    printf 'Success\n'
else
    printf 'Handled failure\n'
fi

printf 'Continue\n'
```

The script does **not** stop at the command inside the `if` condition, because the non-zero status is being **deliberately handled**.

### Pitfalls with Functions and Command Substitution

`set -e` behavior can depend on how a function is called (for example, inside an `if` condition) and how the shell handles command substitution. Do not conclude that `set -e` guarantees every failing child command will immediately halt the script. Bash versions and POSIX shells differ significantly in these details.

**Better design:** Use `if command; then ... else ... fi`, check specific statuses, and state clearly which steps are allowed to fail. `set -e` can serve as an additional safety net, but it does not replace the application's error contract.

## 19. Common Pitfall: Bash `((...))` Expressions and `set -e`

In Bash, `(( expression ))` is an **arithmetic command**. It returns status `0` when the expression's value is non-zero, and `1` when the value is `0`. It **differs** from **arithmetic expansion** `$((...))`, which produces a numeric value for use in arguments or assignments.

Surprising example:

```bash
#!/usr/bin/env bash
set -e

counter=0
((counter++))
printf 'Counter is %s\n' "$counter"
```

`((counter++))` increments `counter`, but the value of the **postfix** expression is the old value `0`, so the command returns status `1`. In this context, `set -e` can stop the script **before the `printf` line** even though the variable increment occurred.

An approach compatible with POSIX `sh` as well:

```sh
counter=0
counter=$((counter + 1))
printf 'Counter=%s\n' "$counter"
```

An assignment using arithmetic expansion is not an arithmetic command and does not return status `1` merely because the expression evaluates to `0`.

## 20. Understanding Codes Like 126, 127, and 128+n Properly

In Unix/POSIX shells, the following codes are commonly encountered:

| Value | Typical Meaning | Notes |
| --- | --- | --- |
| `0` | Success. | The command defines what counts as success. |
| `1` | Failure / false condition in many tools. | No single universal meaning. |
| `2` | Syntax/argument error in many utilities. | Program-dependent. |
| `126` | Shell found the command name but could not execute it. | E.g., permissions or unsuitable configuration; check stderr. |
| `127` | Shell could not find the requested command. | Often tied to `PATH` or command name issues. |
| `128 + n` | Many shells report termination by signal number `n` using this convention. | Not a reverse-decodable encoding reliable in all environments. |
| `130` | Common when a process is interrupted by `SIGINT` (signal 2). | A program can also intentionally call `exit 130`. |
| `143` | Common with `SIGTERM` (signal 15). | Does not rigidly apply across every OS/invocation method. |

According to the POSIX standard, when a found command cannot be executed, the shell returns `126`, and when a command is not found, it returns `127`. However, do not treat these codes as a **system describing every failure cause** of a program. For diagnostics, you need stderr messages, context, and command documentation.

### Signals Are Not Voluntary `exit` Calls

A process can terminate due to a signal such as `SIGINT`, `SIGTERM`, or `SIGPIPE`. Shells usually report a non-zero code; Bash often uses the `128 + signal number` form (for example, `141` for `SIGPIPE` signal 13 on many Unix systems). However, encoding rules, signal numbers, and OS details vary; merely seeing status `143` does not prove with absolute certainty that `SIGTERM` occurred.

**You do not need to send signals to real processes to learn this table.** The examples in this section suffice to understand the convention; signal experiments should only be performed on test processes you create and manage yourself.

## 21. Exit Codes of Background Processes: You Must Use `wait`

When using `&`, the shell can launch a command **asynchronously** and continue before that command finishes. The status of launching the background command **does not replace** the actual exit code of the background process.

Safe example:

```sh
sh -c 'exit 7' &
child_pid=$!

wait "$child_pid"
code=$?

printf 'Background child status=%s\n' "$code"
```

Explanation:

- `&` allows the shell to continue without waiting for the child command to finish immediately.
- `$!` is the PID of the most recent asynchronous job in the shell's context.
- `wait "$child_pid"` waits for that process and returns its status according to shell mechanisms.
- `$?` **immediately after `wait`** holds the result to save.

The output is typically `Background child status=7`.

Without `wait`, a script may report success and exit while background work has not yet finished or has already failed. With multiple background processes, save each PID and check each `wait` call rather than just waiting for "all" without knowing which process failed.

**Note:** In complex environments, exit codes from `wait` can also be affected by signals or a PID no longer belonging to the shell's job table; consult the shell's documentation and design clear lifecycle management.

## 22. `exec` and Its Effect on Where Exit Codes Go

`exec program args...` in POSIX/Bash instructs the shell to **replace the current process** with the target program if execution succeeds.

```sh
#!/bin/sh
exec some-program "$@"
```

In a wrapper script like this, once `exec` succeeds, the wrapper no longer executes its own code. The caller typically receives the exit status of the **replacement program**, rather than a wrapper layer continuing to process.

This is a clean design when the goal is solely to forward all arguments and the exit status to the real program, though you should consider:

- If the program cannot be found or executed, the shell reports an error and corresponding status.
- If the wrapper needs to clean up resources or classify errors after the target program runs, `exec` is unsuitable because code after a successful `exec` does not run.
- `"$@"` is used to preserve each individual argument—do not use `"$*"` or concatenate strings and `eval`.
- The program name must be a trusted tool; an altered `PATH` could cause the wrapper to launch the wrong program of the same name.

The name `some-program` in the example is a placeholder, not a command assumed to be installed.

## 23. Command Substitution: Output and Status Are Two Different Things

`$(command)` captures a command's **stdout** and strips trailing newlines according to command substitution rules. However, to know whether the command succeeded, you must check its status.

Example:

```sh
output=$(sh -c 'printf "partial data\n"; exit 7')
code=$?

printf 'Captured output=<%s>\n' "$output"
printf 'Captured code=%s\n' "$code"
```

Output:

```text
Captured output=<partial data>
Captured code=7
```

Having data does not mean success. A command can print partial output before failing.

### Caution When Nesting Assignment Inside Another Builtin

Some variable declaration commands like `local` in Bash are **separate builtins with their own status**, which can mask the command substitution's code if combined:

```bash
# ERROR-MASKING PATTERN:
local value="$(some-command)"
```

Inside a Bash function, separate them:

```bash
local value
value="$(some-command)"
code=$?
```

When error handling is needed, save `code` immediately after the assignment containing command substitution. This is an example of why **command layout** determines the status observed by the script.

### Command Substitution Does Not Preserve Binary Data

It is a **text/stdout** handling mechanism that can strip trailing newlines; do not use it to verify byte-for-byte copies of binary files. For data like ZIP archives or images, use appropriate byte-handling tools/APIs.

## 24. Traps and Cleanup: Do Not Accidentally Mask the Final Status

A script may use `trap` to clean up resources on exit. However, cleanup or logging commands have their own statuses, so you must preserve the original failure code before overwriting it.

Bash example illustrating how to preserve the work step's status:

```bash
#!/usr/bin/env bash

do_work() {
    bash -c 'exit 7'
}

if do_work; then
    code=0
else
    code=$?
fi

# Illustrative cleanup step.
printf 'Cleaning up temporary state\n' >&2

# Return the work result, not the status of the cleanup printf.
exit "$code"
```

If you later add temporary file deletion, FD closing, or resource reclamation, those operations must not silently turn the main task's failure into code `0`.

### `trap EXIT` Is Commonly Used in Bash

Bash provides `trap 'handler' EXIT` and techniques to capture `$?` right as the trap runs. However, be especially careful with command ordering, calling `exit` inside a trap, cleanup failures, and interactions with `set -e`. Do not treat a simple trap as a substitute for explicit exit-code design.

In POSIX shell, rules around `trap 0` and exit status apply, though implementation details and context can differ. This lesson favors the **save status → clean up resources → `exit "$code"`** pattern because it is easy for readers to inspect.

## 25. PowerShell: `$?` and `$LASTEXITCODE` Are Not the Same

PowerShell also uses success/failure concepts, but its syntax and error model differ from POSIX shells.

| Mechanism | PowerShell | Purpose |
| --- | --- | --- |
| `$?` | Boolean value `True`/`False`. | Success status of the **most recent command/statement** per PowerShell rules. |
| `$LASTEXITCODE` | Integer value. | Exit code of the most recent **native program** or applicable PowerShell scripts. |
| `$Error` | Collection of recent error records. | For diagnostics, not a single exit code. |
| `throw` | Generates a terminating error. | Used in PowerShell's exception mechanism. |
| `exit N` | Exits the script/process per context, setting the exit code. | Returns the result to the appropriate caller. |

### Checking Native Commands

On Windows, `cmd.exe` can serve as an example:

```powershell
& cmd.exe /c exit /b 7
$code = $LASTEXITCODE
$ok = $?

Write-Output "Native exit code: $code"
Write-Output "Last command succeeded: $ok"
```

**Watch the order:** In the snippet above, `$code = $LASTEXITCODE` is an assignment executed **before** `$ok = $?`, so `$ok` may reflect the **succeeding assignment** rather than the failing native command. This is a pitfall to avoid.

The right approach is to **capture `$?` before running another assignment**, or rely solely on `$LASTEXITCODE` when the target is a native numeric code:

```powershell
& cmd.exe /c exit /b 7

$ok = $?
$code = $LASTEXITCODE

Write-Output "Native exit code: $code"
Write-Output "Native success status: $ok"
```

Expected result on Windows: code `7` and `$ok` equal to `False` after the native call. On Linux/macOS, replace `cmd.exe /c exit /b 7` with `sh -c 'exit 7'` using appropriate PowerShell invocation syntax:

```powershell
& sh -c 'exit 7'
$ok = $?
$code = $LASTEXITCODE
```

When handling failure causes, prefer saving **`$LASTEXITCODE` immediately after the native command** and classify codes per the tool's own documentation.

### Common Mistake: `$LASTEXITCODE` Holds Stale Values

Running a succeeding PowerShell cmdlet after a native command **does not guarantee** `$LASTEXITCODE` is reset to `0`. Thus, do not call `Get-Item` or `Write-Output` and interpret a stale `$LASTEXITCODE` as the result of the cmdlet that just ran. It tracks **native processes**, not the exit code of every PowerShell command.

## 26. PowerShell: Terminating and Non-Terminating Errors

PowerShell distinguishes errors that **do not stop the pipeline** (*non-terminating errors*) from errors that halt control flow (*terminating errors*). Some cmdlets write an error record and continue processing remaining items.

Error-handling structure example:

```powershell
try {
    Get-Item -LiteralPath './definitely-missing-file.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Read succeeded'
}
catch {
    Write-Error "Read failed: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` promotes a cmdlet's non-terminating error into an error catchable by `catch` in this case. However:

- `$ErrorActionPreference = 'Stop'` is not a uniform mechanism to convert **every non-zero native exit code** into an exception across all PowerShell versions.
- PowerShell 7 has changes/options regarding how native commands interact with `$ErrorActionPreference`; behavior must be verified against the actual runtime version.
- For native commands, checking **`$LASTEXITCODE`** directly is the clearest way to build a cross-version exit code contract.

PowerShell wrapper example propagating a native code:

```powershell
& some-native-tool @args

$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Native tool failed with exit code $code"
    exit $code
}

exit 0
```

`some-native-tool` is an illustrative name. In production code, identify the exact tool/arguments and consider where `exit` will terminate the running PowerShell process. Do not paste `exit` directly into an active interactive session just to test.

### `pwsh -File` and `pwsh -Command` Are Not Identical

When invoking PowerShell from another system, the exit code also depends on the invocation mode (`-File`, `-Command`), unhandled terminating errors, and whether an explicit `exit` was called. If CI requires an exact exit code, **set `exit N` intentionally in the script**, test from the parent process, and avoid relying on the last command coincidentally succeeding.

## 27. CMD on Windows: `ERRORLEVEL` and `exit /b`

CMD has its own mechanism for tracking program status.

```bat
@echo off
cmd /c exit /b 7
echo Exit code: %ERRORLEVEL%
```

Typically, `ERRORLEVEL` reflects the code returned by the program that just ran. For batch scripts, you can use:

```bat
@echo off

where git >nul 2>nul
if errorlevel 1 (
    echo Git was not found or could not be checked.
    exit /b 1
)

echo Git executable is visible to where.exe.
exit /b 0
```

Key points to remember:

- `exit /b N` terminates the batch script or exits the current batch context and returns code `N` without closing the entire CMD window like plain `exit`.
- The `if errorlevel N` syntax in CMD tests whether the **current code is greater than or equal to `N`**, **not strictly equal to `N`**.
- If you want to classify codes with `if errorlevel`, check thresholds in appropriate order or compare the saved value properly.
- `%ERRORLEVEL%` follows CMD variable expansion rules; inside parenthesized command blocks, `%...%` expansion can happen **before the commands inside the block execute**. Complex scripts may need delayed expansion `!ERRORLEVEL!` or restructuring to avoid reading stale values.

Do not take Bash's `$?`, `[[ ... ]]`, or `set -e` syntax verbatim into `.cmd`/`.bat` files and assume CMD understands them the same way.

### Quick Comparison

| Goal | POSIX/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Check status of last command | `$?` (numeric). | `$?` (Boolean); `$LASTEXITCODE` (native numeric). | `%ERRORLEVEL%` or `if errorlevel`. |
| Success by process contract | `0`. | Native exit code `0` usually indicates success. | `0` usually indicates success. |
| Set script exit code | `exit N`. | `exit N`. | `exit /b N`. |
| Command-based conditional | `if command; then ...` | `if (...) { ... }`, `try/catch`, or `$LASTEXITCODE`. | `if errorlevel N (...)`. |
| Pipeline interaction | `pipefail` shell-dependent, Bash `PIPESTATUS`. | PowerShell object/stream pipeline; native status has separate rules. | CMD pipelines have separate rules; Bash `PIPESTATUS` does not apply. |

## 28. How Do CI/CD, Containers, and Orchestrators Read Exit Codes?

Many systems run scripts by spawning a process and checking the **exit code**:

- `0`: the step or job is typically considered **successful**.
- Non-zero: the step or job is typically considered **failed**, unless the workflow explicitly configures a different rule.

However, this depends on the runner and invocation method. Some pitfalls:

**Error masked by the last command:**

```sh
#!/bin/sh

sh -c 'exit 7'
printf 'Done\n'

# Without checking and exiting explicitly,
# the script can terminate with printf's status, which is 0.
```

**Script called in a pipeline:** An earlier command's failure may not become the status of the whole pipeline.

**Script merely prints the word ERROR:** A stderr line containing `ERROR` does not automatically cause CI to mark a failure if the process returns `0`.

**Script returns an error with no logs:** CI sees a failure, making root-cause investigation difficult. Send a clear message to stderr without exposing secrets.

**Termination by signal or timeout:** The OS/runner may report its own codes; do not assume every runner code came from the application itself.

### Design Rule for CI

When a script acts as a check step, ensure **business rule violations return non-zero** if the workflow must stop, **no-match results** are handled according to the published contract, and read/write or child-tool errors propagate rather than being masked.

## 29. Building an Example Script with a Clear Exit Code Contract

Problem: the script `check-log.sh` takes a **log file path** and a **literal string to search**. We define:

| Code | `check-log.sh`-Specific Meaning |
| --- | --- |
| `0` | Valid input, file read succeeded; finding or not finding matching lines are both normal processing outcomes. |
| `2` | Incorrect argument count or empty search string. |
| `3` | Cannot read file, or read/search operation failed. |

Save as `check-log.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s FILE NEEDLE\n' "$0" >&2
    exit 2
fi

file=$1
needle=$2

if [ -z "$needle" ]; then
    printf 'NEEDLE must not be empty\n' >&2
    exit 2
fi

if [ ! -f "$file" ] || [ ! -r "$file" ]; then
    printf 'Cannot read regular file: %s\n' "$file" >&2
    exit 3
fi

grep -F -e "$needle" "$file"
grep_code=$?

case "$grep_code" in
    0)
        printf 'Found matching lines\n' >&2
        exit 0
        ;;
    1)
        printf 'No matching lines\n' >&2
        exit 0
        ;;
    *)
        printf 'Search failed with status %s\n' "$grep_code" >&2
        exit 3
        ;;
esac
```

### Explanation

1. Validate the argument count with `$#` before accessing `$1`, `$2`.
2. Quote `"$file"` and `"$needle"` to preserve spaces, wildcard characters, and semicolons.
3. Use `grep -F -e` so the user string is treated as a **literal**, not a regex or an option starting with `-`.
4. Print **matching data** through `grep`'s stdout.
5. Print **diagnostic messages** to stderr so stdout data is not polluted.
6. Save `grep`'s code **immediately after running**, before printing messages.
7. Deliberately translate `grep`'s status `1` into script status `0`, because the application contract states **no results found is not an error**.

### Safe Experiment

Create a new test file in a separate directory you control:

```sh
mkdir './exit-status-lab' || exit 1
printf 'INFO: start\nWARN: retry\nINFO: done\n' > './exit-status-lab/demo.log'

sh ./check-log.sh './exit-status-lab/demo.log' 'WARN'
printf 'Script exit=%s\n' "$?"

sh ./check-log.sh './exit-status-lab/demo.log' 'ERROR'
printf 'Script exit=%s\n' "$?"
```

Both runs return `0` per the **script's contract**, though the first produces matching lines on stdout and the second produces none. This is an intentional design choice; a script used as an "are there errors?" check would choose a different status to fit the requirement.

**Not a complete race-condition check:** The file could change between `[ -r "$file" ]` and `grep` opening it; `grep_code` must still be checked. If the input directory is untrusted, stronger path, permission, and file-opening practices are required.

## 30. Extended Scenario: Treating "No WARN Present" as Success

Suppose a workflow must **fail if the log contains WARN**, and **succeed if there is no WARN**. This has a different goal from the previous example.

```sh
#!/bin/sh

file=$1

grep -F -e 'WARN' "$file" > /dev/null
code=$?

case "$code" in
    0)
        printf 'Validation failed: WARN exists\n' >&2
        exit 1
        ;;
    1)
        printf 'Validation passed: no WARN\n'
        exit 0
        ;;
    *)
        printf 'Validation could not read the input\n' >&2
        exit 2
        ;;
esac
```

This illustrative snippet assumes `$1` has already been validly provided; a production script must add argument-count checks, read checks, and path policy checks. Here:

- `grep` **finds** the pattern → `code=0`, but the **business check fails** → script returns `1`.
- `grep` **does not find** the pattern → `code=1`, but the **business check succeeds** → script returns `0`.
- `grep` **errors out** → script returns `2` so it does not report "passed" when it could not actually inspect the log.

This is the clearest illustration that a **tool's exit code** and an **application-level exit code** can have different meanings. The orchestrating script must translate between them according to its published contract.

## 31. How to Test Exit Codes in an Automated Test

A test should verify **both the exit code and the output content** when necessary.

Simple POSIX `sh` example using a safe child command:

```sh
#!/bin/sh

sh -c 'printf "hello\n"; exit 7' > /dev/null
actual=$?
expected=7

if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: expected=%s actual=%s\n' "$expected" "$actual" >&2
    exit 1
fi

printf 'PASS: exit status matched %s\n' "$expected"
exit 0
```

The script above **succeeds when it confirms an intentional failure result**. This is a common point of confusion when testing: the program under test returning `7` does not mean the *test harness* should return `7` if **`7` was the expected outcome**.

### Scenarios Worth Testing

| Scenario | What to Verify |
| --- | --- |
| Task completes normally | Script returns `0` and data is correct. |
| Missing required parameter | Returns documented code; stderr contains usage message. |
| Input file does not exist | Does not return a false `0`; reports diagnosable error. |
| No matching records | Handled correctly per business contract? |
| Child tool returns non-zero | Is the error caught or propagated? |
| First pipeline stage fails | Is the status masked by the last command? |
| stdout lines contain spaces/special chars | Preserved intact when passed to subsequent steps? |
| Script run from PowerShell/CMD/CI | Does the exit code propagate across shell layers? |
| Process killed / timed out | Is the outcome ever mistaken for success? |

## 32. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming "no output" means failure. | False failure on commands that succeed silently. | Read the exit status; do not infer from stdout. |
| Assuming `ERROR` on stderr always means non-zero status. | Misclassifying warnings or differently designed tools. | Check the status and command docs. |
| Calling `printf` before reading `$?` of the prior command. | Loses original code; typically sees `0` from `printf`. | `code=$?` immediately after the important command. |
| Using `if ! command; then code=$?` to capture the original code. | `code` is the post-negation status, not the original code. | Run command, save `$?`, then inspect `code`. |
| Treating every non-zero `grep` code as an I/O error. | Confusing no-match (code `1`) with an error. | Handle `0`, `1`, and `>1` separately. |
| Checking only `grep \| sort` status to learn `grep` status. | Last command can mask the first command's failure. | Bash `PIPESTATUS`/`pipefail` where appropriate, or split steps to check. |
| Enabling `set -e` and omitting all error checks. | Misses `errexit`-exempt cases or domain statuses. | Use conditional branches and explicit code contracts. |
| Using `((counter++))` in Bash under `set -e` without knowing its status. | Script can stop when the expression evaluates to `0`. | Use `counter=$((counter + 1))`. |
| `exit 256` to report an error. | Can be observed as `0` in some shells. | Choose small, valid, documented codes. |
| Launching a background job without `wait`. | Reports success before the job completes or fails. | Save `$!`, call `wait PID`, check status. |
| Using `$?` in PowerShell like Bash's numeric exit code. | `$?` is Boolean, not a native numeric code. | Use `$LASTEXITCODE` for native programs. |
| Reading `$LASTEXITCODE` after several other PowerShell commands. | May hold a stale code from an earlier native command. | Save immediately after the native command being checked. |
| Using `if errorlevel 1` in CMD to check for exact equality `1`. | Actually checks `>=1`. | Use descending thresholds or compare saved values intentionally. |
| Redirecting stderr to `/dev/null` and thinking the error is gone. | Only hides messages; exit code remains non-zero. | Keep appropriate logs and check status. |
| Ending a script with a succeeding `echo` after a failed step. | Caller may receive `0` instead of the failure. | Save/propagate status or call `exit N` explicitly. |

## 33. Self-Check Exercises

### Exercise 1 — Basic Conventions

**Question:** Why does `0` usually mean success, while `1` is not necessarily a severe system error?

**Suggested Answer:** `0` is the command success convention; non-zero means failure or an unmet condition. For example, `grep` code `1` means no matching lines were found, which can be a normal outcome.

### Exercise 2 — Saving `$?` at the Right Moment

```sh
sh -c 'exit 7'
printf 'Logged\n'
printf 'Status=%s\n' "$?"
```

**Question:** Why does the last line usually print `Status=0`? How do you fix it to print `7`?

**Suggested Answer:**

```sh
sh -c 'exit 7'
code=$?
printf 'Logged\n'
printf 'Status=%s\n' "$code"
```

### Exercise 3 — stdout, stderr, and Exit Status

**Question:** When running `sh -c 'printf "WARN\n" >&2; exit 0'`, did the program succeed?

**Suggested Answer:** Yes, according to its exit status (`0`), even though it printed `WARN` to stderr. Stderr content and exit codes are two separate pieces of information.

### Exercise 4 — `grep` No Match

**Question:** `grep` returns `1` when there are no matching lines. In a system where "no errors means pass," should that case be treated as failed or passed?

**Suggested Answer:** **Passed** according to the business contract. The orchestrating script can translate `grep`'s status `1` into status `0` for the check step, while still distinguishing statuses greater than `1` caused by errors.

### Exercise 5 — Pipeline Masking Errors

```sh
sh -c 'exit 9' | cat
printf 'Code=%s\n' "$?"
```

**Question:** Why is `Code` usually `0`? How can Bash track the first command's error?

**Suggested Answer:** By default, pipeline status reflects the last command, `cat`, which succeeded. In Bash, you can use `set -o pipefail` or capture `"${PIPESTATUS[@]}"` immediately after the pipeline.

### Exercise 6 — `set -e` and Arithmetic

**Question:** In Bash, why can `set -e; count=0; ((count++))` stop the script?

**Suggested Answer:** An arithmetic command returns status `1` when the expression evaluates to `0`; the postfix operator yields the **old value**, which is `0`. Use `count=$((count + 1))` to increment the variable via a normal assignment.

### Exercise 7 — `!` Losing the Original Code

**Question:** Why doesn't `if ! sh -c 'exit 7'; then printf '%s\n' "$?"; fi` print `7`?

**Suggested Answer:** Because `!` inverts the result; the `then` branch runs when the original command fails, but the post-negation status is `0`. To get `7`, save `$?` before negating or use an `else` branch to capture the original result appropriately.

### Exercise 8 — Background Processes

**Question:** Write how to get the exit code of `sh -c 'exit 5'` when run in the background, rather than just the launch status.

**Suggested Answer:**

```sh
sh -c 'exit 5' &
pid=$!
wait "$pid"
code=$?
printf 'Child code=%s\n' "$code"
```

### Exercise 9 — PowerShell

**Question:** In PowerShell, how do `$?` and `$LASTEXITCODE` differ?

**Suggested Answer:** `$?` is the success Boolean of the most recent command/statement per PowerShell rules; `$LASTEXITCODE` is the numeric exit code of a native program or applicable script. To get a native error code, read `$LASTEXITCODE` immediately after the native command.

### Exercise 10 — CMD

**Question:** Does `if errorlevel 2` in CMD test whether the exit code is **equal to `2`** or **greater than or equal to `2`**?

**Suggested Answer:** Greater than or equal to `2`. To distinguish `1`, `2`, and higher codes, order the threshold conditions properly or compare the saved value appropriately.

### Exercise 11 — Designing a Contract

A record-counting program returns `0` when there are 10 records, but returns `1` when there are no records.

**Question:** Is this design always right?

**Suggested Answer:** You cannot conclude without knowing the business contract. If "no records" is a valid state, returning `0` is usually easier to integrate; if having records is mandatory, `1` may be a reasonable failure. What matters is **documentation and consistency**.

### Exercise 12 — CI/CD

**Question:** A script prints `ERROR: connection failed`, then runs `printf 'Done\n'`, and exits with code `0`. Will CI necessarily mark that step as failed?

**Suggested Answer:** No. Many runners rely on the process exit status. A script must return a non-zero status when an error condition needs to fail the step; the `ERROR` string is just text.

## 34. Checklist for Writing Scripts That Return Reliable Exit Codes

Before putting a script on a schedule, into CI, or into an environment others depend on, verify:

- [ ] Is **success** clearly defined by business requirements, and are any "no data" cases allowed?
- [ ] Are the codes `0`, `1`, `2`... returned by the script clearly documented and within a reasonable range?
- [ ] Is every critical command checked with `if` or saved from `$?` **immediately**?
- [ ] Are tools whose status represents a **no-match condition** (`grep`, `diff`, `test`) handled separately?
- [ ] Can any pipeline mask an upstream error? If so, has a check suited to the target shell been chosen?
- [ ] If using `set -e`, are contextual exceptions understood, especially in `if`, functions, and pipelines?
- [ ] Does the script spawn background processes? If so, is `wait` used to collect their statuses?
- [ ] Do stderr logs contain enough diagnostic detail without leaking tokens, passwords, or sensitive data?
- [ ] Does stdout data keep a machine-readable format without accidentally mixing stderr into JSON/CSV?
- [ ] If there is cleanup, does the script still preserve and propagate the **main task's status**?
- [ ] When run via PowerShell/CMD/CI, does the exit code forward properly across shell layers?
- [ ] Have you tested success, invalid input, I/O errors, and **no matching lines**?

This checklist is a technical self-review tool; it does not replace real testing or the project's subject-matter review process.

## 35. Summary

**The exit code is a control channel**, not output text. In POSIX shell and Bash, **`0` usually indicates success**, while **non-zero requires interpretation per each command's documentation and goal**. `$?` only holds the most recent status and must be saved at the right moment; `exit N` terminates the script, while `return N` reports a function's result.

When writing multi-step workflows, pay special attention: **pipelines can mask errors**, `set -e` has exceptions, `grep` returns `1` on no match, `wait` provides the true outcome of background processes, and `2>/dev/null` only hides stderr without fixing the status. On Windows, PowerShell uses **`$LASTEXITCODE`** for native codes and **`$?`** as a Boolean, while CMD uses **`ERRORLEVEL`** with its own conditional rules.

A reliable script always has a **clear success–failure contract**, checks the right return codes, keeps data separate from logs, and forwards errors intentionally to the parent program, CI/CD, or orchestrator. This is the foundation for safe, observable, and diagnosable shell automation.
