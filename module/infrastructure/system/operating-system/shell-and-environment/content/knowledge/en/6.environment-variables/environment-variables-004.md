# Marking Variables for Export in POSIX-Style Shells

> **Chapter:** Environment Variables  
> **Focus:** Using `export` in POSIX-style shells to place a variable into the environment of subsequently launched programs; distinguishing shell variables from environment variables, understanding value inheritance timing, process boundaries, and how to inspect safely. The main examples follow POSIX `sh` syntax; separate notes highlight differences with Bash and PowerShell.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **shell variable**, **environment variable**, the **exported** attribute, **scope**, and **lifetime**.
2. Correctly use the POSIX forms `export NAME`, `export NAME=value`, and the assignment `NAME=value command`.
3. Predict which variables a child process can read, what values exist at launch time, and why a child's variables do not automatically propagate back to the parent.
4. Explain the difference between running a file with `sh file.sh` and loading a file with `. ./file.sh`.
5. Know how to inspect shell variables and the environment separately, handle values containing spaces, empty values, and unset variables, and avoid printing secrets to logs.
6. Apply `export` to configure script environments, `PATH`, and child commands, while distinguishing the corresponding syntax in PowerShell.

**Prerequisites:** You are already familiar with command names, arguments, single/double quotes, and relative paths. All hands-on exercises use dummy variable names inside a subshell or dedicated lab directory; no administrative privileges are required.

## 2. Three Distinct Concepts Often Lumped Together as "Environment Variables"

A shell is both a **command interpreter** and a **process** with its own environment. Therefore, you must distinguish:

| Concept | Where does it live? | Who sees it? | Example |
|---|---|---|---|
| **Shell variable** | In the state of the current shell. | Commands/constructs running in that shell according to scoping rules. | `topic='shell'`. |
| **Exported attribute** | A flag attached to a shell variable name. | Used by the shell when building the environment for an executed command. | `export topic`. |
| **Environment variable** | A name/value pair passed to a process. | Received by the process, which can usually pass a corresponding copy to its children. | `sh -c 'printf "%s\n" "$topic"'`. |

**`export` does not "push immediately" to all running programs.** It marks the variable in the **current shell** so its value is placed in the environment of **commands launched afterward**. A child process created earlier is not automatically updated.

~~~text
Running Shell A
  topic=local              (unexported shell variable)
  export MODE=development  (shell variable marked exported)
              |
              | Shell A launches program / shell B
              v
Program B receives environment at startup
  MODE=development
  (typically no topic)
              |
              +-- B can modify B's own MODE
              +-- A does not automatically receive changes from B
~~~

Not every variable managed by a shell can be fully represented as an environment variable: standard environments consist of name/value strings. Data such as arrays, functions, objects, nested structures, or values containing NUL bytes require different transfer mechanisms; do not treat `export` as a serialization mechanism for arbitrary data.

## 3. POSIX `export` Syntax

### 3.1. Assigning, Marking, and Assigning-with-Mark

~~~sh
course='shell-basics'         # Create variable in the current shell.
export course                 # Mark course to be passed to child commands.

export APP_MODE='development' # Assign and mark in a single command.
APP_MODE='testing'            # Reassign; the exported attribute remains.
~~~

Three key rules:

- `NAME=value` is a variable assignment; **it does not guarantee** the variable enters the environment if the name has not been exported.
- `export NAME` marks the variable name for export when the shell launches subsequent commands. If a value was assigned earlier, the current value is used.
- `export NAME=value` both assigns and marks. Reassigning `NAME=another` later does not remove the exported attribute.

A typical POSIX shell variable name consists of letters, digits, and underscores, and does not start with a digit. Use readable names such as `APP_MODE` or `PROJECT_ROOT`; avoid names with spaces, hyphens, or dots. Environment variable names are usually case-sensitive on Unix systems; `APP_MODE` and `app_mode` are normally two distinct names.

**Syntax note:** Assignments in POSIX shells have no spaces around `=`:

~~~sh
APP_MODE='dev'       # Variable assignment.
export APP_MODE

# Not a variable assignment:
# APP_MODE = 'dev'
~~~

### 3.2. Inspecting a Value Without Printing the Entire Environment

~~~sh
course='shell-basics'
export course

printf 'In shell: <%s>\n' "$course"
sh -c 'printf "In child shell: <%s>\n" "$course"'
~~~

Both places print `shell-basics`. The **single** quotes wrapping the command string passed to `sh -c` prevent the parent shell from expanding `$course` before the child command runs.

To view names marked exported in a POSIX shell, you can use:

~~~sh
export -p
~~~

The output format and quoting of `export -p` can vary across shells. **Do not print the entire environment or export list into public logs**, as it may contain tokens or sensitive information. When verifying a specific name, prefer testing it with a child process as shown above.

### 3.3. An Exported Name Differs from a Shell-Only Name

~~~sh
(
    unset LAB_LOCAL LAB_EXPORTED
    LAB_LOCAL='visible-here'
    LAB_EXPORTED='visible-to-child'
    export LAB_EXPORTED

    printf 'parent: local=%s exported=%s\n' "$LAB_LOCAL" "$LAB_EXPORTED"
    sh -c 'printf "child: local=<%s> exported=<%s>\n" "${LAB_LOCAL-unset}" "${LAB_EXPORTED-unset}"'
)
~~~

Expected output:

~~~text
parent: local=visible-here exported=visible-to-child
child: local=<unset> exported=<visible-to-child>
~~~

In the child shell, `${LAB_LOCAL-unset}` means "if the variable is unset, use the word `unset`." This distinguishes **a variable absent from the environment** from a variable whose value is an **empty string**.

In the example above, `unset` runs **inside the outer subshell**, so it does not remove variables of the same name if they exist in the interactive shell session. The `LAB_*` names are chosen specifically to reduce collisions.

## 4. How Variables Are Passed to Child Processes

### 4.1. The Shell Builds the Environment at Command Invocation Time

~~~sh
(
    export LAB_STAGE='first'
    sh -c 'printf "child A: %s\n" "$LAB_STAGE"'

    LAB_STAGE='second'
    sh -c 'printf "child B: %s\n" "$LAB_STAGE"'
)
~~~

Output:

~~~text
child A: first
child B: second
~~~

`export` marks the variable; whenever a child command is launched, its environment is constructed from the **current** values. Therefore, you do not need to call `export` again after each reassignment.

### 4.2. Child Modifies Its Environment; Parent Does Not Automatically Change

~~~sh
(
    export LAB_STAGE='parent'
    sh -c 'LAB_STAGE=child; printf "in child: %s\n" "$LAB_STAGE"'
    printf 'in parent: %s\n' "$LAB_STAGE"
)
~~~

Output:

~~~text
in child: child
in parent: parent
~~~

The environment is not two-way synchronized memory. When a child process modifies a variable, that is state for itself and subsequent processes that **it** launches. The parent process is not automatically updated merely by an assignment in the child.

### 4.3. Exported Variables Still Only Live Within Their Proper Lifetime

An `export` change in one terminal does not automatically persist in a new terminal or on the next login. Another terminal window opened earlier is an independent process/session and does not automatically "listen" to variables modified in the current window.

To set configuration when a new session starts, examine the appropriate **startup file/profile** and how the shell is invoked. For instance, Bash reads different startup files depending on interactive/login mode; POSIX `sh` has its own rules. Do not blindly apply `~/.bashrc` to every shell or every execution environment.

## 5. Setting Temporary Environment Variables for a Single Command

Not every setting needs to be saved in the current shell. For external commands, POSIX shells allow placing assignments **directly before the command name**:

~~~sh
(
    LAB_MODE='normal'
    printf 'parent before: %s\n' "$LAB_MODE"
    LAB_MODE='special' sh -c 'printf "child: %s\n" "$LAB_MODE"'
    printf 'parent after: %s\n' "$LAB_MODE"
)
~~~

Output:

~~~text
parent before: normal
child: special
parent after: normal
~~~

In this case, `LAB_MODE=special` is placed into the environment of **that single `sh` command**; it does not permanently alter `LAB_MODE` in the parent shell. This is especially useful when testing an application with `APP_MODE=test` without changing configuration for the rest of the session.

**Scope depends on command type:** under POSIX, an assignment before a **special builtin** follows different persistence rules than an assignment before an external program. When demonstrating "a child program receives a custom environment," use an external program like `sh -c` to avoid wrongly concluding that all builtins behave identically.

There is also the `env` utility to build an environment for a single command:

~~~sh
env LAB_MODE='temporary value' sh -c 'printf "mode=<%s>\n" "$LAB_MODE"'
~~~

`env` is useful when supplying one or more name/value pairs. Specific options depend on the OS environment. Avoid using `env` without filtering to dump the entire environment to the console or logs if secrets are present.

## 6. Export, Shell Scope, and Script-Loading Mechanisms

### 6.1. Shell Functions Execute in the Same Shell

~~~sh
(
    LAB_MODE='outer'

    set_mode() {
        LAB_MODE='from-function'
        export LAB_MODE
    }

    set_mode
    printf 'after function: %s\n' "$LAB_MODE"
    sh -c 'printf "child: %s\n" "$LAB_MODE"'
)
~~~

Output:

~~~text
after function: from-function
child: from-function
~~~

In a POSIX shell, calling an ordinary function does not automatically create an independent process; thus, variable assignments and `export` inside a function can alter the state of the shell calling it. POSIX does not require `local`; `local` exists in Bash and some other shells but **is not portable POSIX `sh` syntax**.

If a function needs to work with temporary data, prefer explicit parameters and output; if you need to isolate all variable changes, you can run the work inside a subshell `(...)`.

### 6.2. Subshells: Inherit Initial State Without Writing Back

~~~sh
(
    export LAB_MODE='outer'
    (
        LAB_MODE='inner'
        export LAB_ONLY_INNER='inside'
        sh -c 'printf "child of inner: %s / %s\n" "$LAB_MODE" "$LAB_ONLY_INNER"'
    )
    printf 'outer again: %s / <%s>\n' "$LAB_MODE" "${LAB_ONLY_INNER-unset}"
)
~~~

Output:

~~~text
child of inner: inner / inside
outer again: outer / <unset>
~~~

Parentheses `(...)` create a subshell environment according to shell rules. Assignments and export flags modified **inside the subshell** are not automatically applied to the enclosing shell when the subshell ends.

In some shells, pipelines also create subshells for their components. Therefore, do not assume that an `export` or assignment inside a `while` loop at the end of a pipeline will remain visible after the pipeline. Details can differ across Bash, dash, ksh, and shell options.

### 6.3. Running a File with `sh` vs. Sourcing with a Dot

Suppose `settings.sh` contains:

~~~sh
LAB_MODE='configured'
export LAB_MODE
~~~

In the terminal:

~~~sh
LAB_MODE='before'
export LAB_MODE

sh ./settings.sh           # A new sh process.
printf '%s\n' "$LAB_MODE"

. ./settings.sh            # Load file into the current shell.
printf '%s\n' "$LAB_MODE"
~~~

The output on the two `printf` lines is `before` and `configured`, respectively.

| Usage | Where does code run? | Who is affected by `export` inside? |
|---|---|---|
| `sh ./settings.sh` | Separate shell process. | The script process itself and its child commands. |
| `. ./settings.sh` | Current shell. | The running shell and commands launched from it afterward. |
| `( . ./settings.sh )` | Temporary subshell. | The subshell and its children; parent shell is unmodified. |

**Note:** `.` (the dot command) is the standard POSIX syntax for loading a file into the session. The keyword `source` is common in Bash but is not required by POSIX. Only dot-source trusted files: the contents execute in the current session and can modify variables, `PATH`, CWD, and other shell state.

## 7. `export` and `PATH`: Common Use Case Requiring Caution

`PATH` is an environment variable listing the directories that the shell and many programs search when resolving command names. In Unix/POSIX environments, entries are typically separated by colons `:`.

~~~sh
printf 'PATH=<%s>\n' "$PATH"
command -v sh
~~~

If a program lives in a trusted directory `/opt/example/bin`, you can prepend that directory to `PATH` for the session:

~~~sh
PATH="/opt/example/bin:$PATH"
export PATH
command -v example-tool
~~~

The snippet above is illustrative: the directory and program may not exist on your machine. When writing scripts, verify beforehand that the directory actually exists and is not writable by untrusted users, and that the command resolves to the intended file.

### 7.1. Changing `PATH` in a Session vs. System-Wide Configuration

`export PATH` only ensures `PATH` is present in the appropriate environment of subsequently created processes. It **does not write** to OS configuration files, does not modify `PATH` of existing processes, and does not guarantee the change persists when opening a new terminal.

### 7.2. Do Not Put the Current Directory in `PATH` by Default

In a POSIX-style `PATH`, an empty component or `.` can cause programs to be looked up in the CWD. This carries risk: inside an untrusted directory, a familiar command name could resolve to a different program.

Example:

~~~sh
# Illustrative only of what to examine, NOT a recommended configuration:
# PATH=".:$PATH"
~~~

Prefer invoking programs by **known path**, checking with `command -v`, and adding only trusted directories to `PATH`. When you need to run a file in the CWD, use an explicit path such as `./tool` rather than altering command lookup rules for the entire session.

## 8. Quoting and Data Types When Exporting

### 8.1. Values Containing Spaces

~~~sh
(
    export LAB_CONFIG_DIR="$HOME/my projects"
    sh -c 'printf "config=<%s>\n" "$LAB_CONFIG_DIR"'
)
~~~

The result is a path string containing a space (assuming `$HOME` is set). Double quotes protect the value and allow `$HOME` to expand; thus, this syntax binds a single value to `LAB_CONFIG_DIR`.

In POSIX shells, quote variable expansions in normal arguments:

~~~sh
printf '<%s>\n' "$LAB_CONFIG_DIR"
~~~

If you omit quotes when passing a variable as an argument to another command, the shell can split the value on `IFS` and perform wildcard expansion. That is a bug **when using the variable**, not `export` dropping spaces.

### 8.2. Distinguishing Unset from Empty String

~~~sh
(
    unset LAB_OPTION
    export LAB_OPTION
    sh -c 'printf "unset or empty? <%s>\n" "${LAB_OPTION-unset}"'

    LAB_OPTION=''
    export LAB_OPTION
    sh -c 'printf "value=<%s>; is set=<%s>\n" "$LAB_OPTION" "${LAB_OPTION+yes}"'
)
~~~

With standard POSIX shells, the first part yields the fallback `unset`, whereas the second part yields `value=<>; is set=<yes>`. An empty variable and an unset variable are two cases that must be distinguished when designing configuration. POSIX parameter expansion provides these forms:

| Syntax | Used to test |
|---|---|
| `${NAME-word}` | Use `word` if the variable is **unset**. |
| `${NAME:-word}` | Use `word` if the variable is **unset or empty**. |
| `${NAME+word}` | Use `word` if the variable **is set**, even if empty. |
| `${NAME:+word}` | Use `word` only if the variable **is set and non-empty**. |

These constructs let you inspect script inputs without printing the entire environment.

### 8.3. Environment Variables Are Not an Arbitrary Data Store

On many systems, a process's environment consists of character strings that cannot contain NUL bytes within values; total size is also bounded by platform limits, particularly at process launch. Values containing newlines can be passed, but are hard to read in logs or when tools split by lines. For complex configuration, consider a config file or structured parameters.

## 9. `export`, Exit Codes, and Errors in Scripts

### 9.1. Do Not Conflate Assignment Status with Child Command Status

In some shells, the statement:

~~~sh
export LAB_VALUE="$(some_command)"
~~~

can mask a non-zero exit code from `some_command` if you only inspect the status of `export`. Separate value generation from marking the variable:

~~~sh
value=$(printf '%s' 'generated') || {
    printf '%s\n' 'Failed to obtain value' >&2
    exit 1
}
export value
~~~

The example uses `printf` so it runs in many environments; in practice, `printf` can be replaced by a command that fetches data or reads configuration. Checking the exit code separately prevents scripts from falsely reporting "success" when the value-generation step fails.

### 9.2. Validate Variable Names and Required Values Before Running Programs

~~~sh
if [ -z "${APP_CONFIG-}" ]; then
    printf '%s\n' 'APP_CONFIG must be set and non-empty' >&2
    exit 2
fi

export APP_CONFIG
~~~

Here `[ -z ... ]` checks for an empty value after using parameter expansion safe against unset variables. Export only once configuration requirements are met. Some cases require distinguishing "unset" from "set empty"; in those cases, use the expansion forms in Section 8.2.

### 9.3. `unset` vs. "Removing the Exported Flag"

~~~sh
unset LAB_MODE
~~~

`unset` deletes the variable/definition in the current shell per applicable rules; child processes created afterward no longer receive that value from the shell via this variable name. In **Bash**, `export -n NAME` can remove the export attribute while keeping the shell variable; **`export -n` is not portable POSIX syntax**, so do not use it in scripts intended to run on cross-platform `/bin/sh`.

`set -a` (allexport) is another POSIX mechanism: while enabled, the shell automatically marks variables assigned/created during that mode as exported; `set +a` disables that behavior for subsequent assignments. Disabling the mode does not automatically strip existing export flags. This is a powerful tool that can accidentally leak unwanted variables into the environment, so prefer explicit `export` whenever possible.

## 10. Bash, `dash`, and PowerShell: Same Goal, Different Mechanisms

### 10.1. The Portable Subset of POSIX `sh`

Constructs designed for POSIX-compliant shells:

~~~sh
APP_MODE='test'
export APP_MODE
export APP_ROOT='/srv/app'
APP_MODE='once' sh -c 'printf "%s\n" "$APP_MODE"'
. ./config.sh
( export APP_MODE='isolated' )
~~~

If an exercise or project requires `/bin/sh` compatibility, avoid relying on Bash-only features. For instance, `local`, `[[ ... ]]`, Bash arrays, `source`, `export -f`, and `export -n` are not part of the required POSIX feature set.

Bash supports `export -f function_name` for Bash functions in some scenarios, but **it is not a standard POSIX environment export mechanism** and should not be used to pass functions across heterogeneous shells. To share utilities, use scripts or explicit parameter interfaces.

### 10.2. Comparison with PowerShell

In PowerShell, regular variables and environment variables reside in different namespaces:

~~~powershell
$mode = 'test'            # Regular PowerShell variable.
$env:APP_MODE = 'test'    # Process environment variable in PowerShell.

Write-Output $mode
Write-Output $env:APP_MODE
~~~

No POSIX-style `export` command is needed to move `$mode` into the environment. Instead, set `$env:APP_MODE` or use an appropriate process-creation API/option.

| Goal | POSIX sh / Bash | PowerShell |
|---|---|---|
| Regular variable | `mode='test'` | `$mode = 'test'` |
| Variable passed to child process | `export MODE='test'` | `$env:MODE = 'test'` |
| Supply temporary value for one command | `MODE=test command` | Use PowerShell mechanisms to save/set/restore `$env:MODE` or configure the child process; do not copy POSIX shell syntax literally. |
| Read environment variable value | `"$MODE"` | `$env:MODE` |
| Load file in current shell/session | `. ./config.sh` | `. './config.ps1'` |
| Run file in new process | `sh ./script.sh` | `pwsh -File ./script.ps1` (if `pwsh` is available). |

**PowerShell note:** functions or `.ps1` files invoked with `&` can run in a child scope **within the same process**, so assigning `$env:APP_MODE` can still be visible upon returning to the caller. Only spawning a new PowerShell process creates an independent environment boundary in the process sense.

## 11. Safe Hands-On Lab with POSIX `sh`

The following lab demonstrates both which variables are passed to a child and the difference between executing a file and dot-sourcing it. You can run the entire block in a shell supporting POSIX syntax. **Preparation:** pick a writable directory and confirm no `export-lab` directory exists yet. The lab creates that directory and `config.sh` inside it. The whole lab is wrapped in a subshell so it does not modify variables in the parent terminal session.

~~~sh
(
    mkdir export-lab || exit 1
    cd export-lab || exit 1

    unset LAB_ONLY_SHELL LAB_EXPORTED LAB_FROM_FILE
    LAB_ONLY_SHELL='shell-only'
    LAB_EXPORTED='initial'
    export LAB_EXPORTED

    printf 'parent: local=%s exported=%s\n' "$LAB_ONLY_SHELL" "$LAB_EXPORTED"

    sh -c 'printf "child: local=<%s> exported=<%s>\n" "${LAB_ONLY_SHELL-unset}" "$LAB_EXPORTED"'

    LAB_EXPORTED='updated'
    sh -c 'printf "child after reassignment: %s\n" "$LAB_EXPORTED"'

    LAB_EXPORTED='temporary' sh -c 'printf "one command: %s\n" "$LAB_EXPORTED"'
    printf 'parent after one command: %s\n' "$LAB_EXPORTED"

    cat > ./config.sh <<'SH'
LAB_FROM_FILE='configured'
export LAB_FROM_FILE
printf 'script sees: %s\n' "$LAB_FROM_FILE"
SH

    sh ./config.sh
    printf 'after sh: <%s>\n' "${LAB_FROM_FILE-unset}"

    . ./config.sh
    printf 'after dot-source: %s\n' "$LAB_FROM_FILE"

    sh -c 'printf "child after dot-source: %s\n" "$LAB_FROM_FILE"'
)
~~~

### 11.1. Expected Output

~~~text
parent: local=shell-only exported=initial
child: local=<unset> exported=<initial>
child after reassignment: updated
one command: temporary
parent after one command: updated
script sees: configured
after sh: <unset>
script sees: configured
after dot-source: configured
child after dot-source: configured
~~~

**Why?**

- `LAB_ONLY_SHELL` was not exported, so it does not appear in the child's environment.
- `LAB_EXPORTED` was marked exported; after reassignment to `updated`, the new child process sees the new value.
- Assignment prefix `LAB_EXPORTED='temporary' sh -c ...` changes only that child command's environment.
- `sh ./config.sh` runs in a new process, so `LAB_FROM_FILE` does not appear in the parent when the script exits.
- `. ./config.sh` runs in the lab's shell, so `LAB_FROM_FILE` exists there and continues to be passed to the final child command.
- The outer `(...)` subshell isolates the lab's changes from the calling terminal.

### 11.2. Try Changing One Detail

Try predicting the output before running in **another subshell**:

~~~sh
(
    unset LAB_TEST
    LAB_TEST='alpha'
    export LAB_TEST

    LAB_TEST='beta'
    sh -c 'printf "first child=%s\n" "$LAB_TEST"'

    unset LAB_TEST
    sh -c 'printf "second child=<%s>\n" "${LAB_TEST-unset}"'
)
~~~

You will get `first child=beta` and `second child=<unset>`. Remember that the exported attribute remains in effect after a reassignment, whereas an `unset` variable no longer has a value to pass under that name.

## 12. Sample Script Receiving Configuration from the Environment

A program often reads configuration from the environment because the caller (terminal, CI, launcher, or service) can set values before launch. The following script requires `APP_MODE` to be non-empty; if valid, it prints the validated information:

~~~sh
#!/bin/sh
# run-app.sh: illustrative sample only; does not write files or call external services.

if [ -z "${APP_MODE-}" ]; then
    printf '%s\n' 'APP_MODE is required' >&2
    exit 2
fi

case "$APP_MODE" in
    development|testing|production)
        printf 'Starting with APP_MODE=%s\n' "$APP_MODE"
        ;;
    *)
        printf 'Unsupported APP_MODE\n' >&2
        exit 2
        ;;
esac

exit 0
~~~

You can run the script via:

~~~sh
APP_MODE=testing sh ./run-app.sh
~~~

Or:

~~~sh
export APP_MODE=testing
sh ./run-app.sh
~~~

In both approaches, the process executing `run-app.sh` receives `APP_MODE` in its environment and returns exit code `0` when configuration is valid. If the value is missing or outside the allowed set, it returns exit code `2` and reports an error on stderr.

### 12.1. When Should You Choose Arguments Over Environment?

Choose **command-line arguments** if a value belongs to a specific invocation and should be explicit in how the command is called. Choose **environment** if a value acts as environment-dependent configuration such as stage or shared paths. For complex data or secrets, consider protected configuration files or dedicated secret mechanisms. Both arguments and the environment can end up in logs, command history, or process inspection tools depending on the platform; do not assume either is a secure vault for secrets.

## 13. Common Pitfalls

### 13.1. "I Assigned It, Yet the Child Shell Doesn't See It"

~~~sh
LAB_VAR='hello'
sh -c 'printf "<%s>\n" "${LAB_VAR-unset}"'
~~~

Check whether the variable was exported. If the caller is a POSIX-style shell, `export LAB_VAR` before spawning the child places its value in the child's environment.

### 13.2. "I Exported It in a Script, Yet Back in the Terminal It's Missing"

`sh ./set-env.sh` runs in a separate process; `export` only affects the shell running the script and its children. If you want to modify the current shell, load the file with `. ./set-env.sh`, provided the file is trusted and you accept its effects on the session state.

### 13.3. "If I Export Once and Reassign, Do I Need to Export Again?"

No; within the same shell, the export flag is attached to the **variable name** and stays in effect on reassignment. However, if you `unset` the variable and recreate it, you must check/re-set the exported attribute for the new state.

### 13.4. "`export -n` Works in Bash, Fails on `/bin/sh`"

`export -n` is a Bash extension, not required by POSIX. For portable scripts, prefer explicit assignment/export/unset operations; do not rely on shell-specific options.

### 13.5. "`export VAR=$(...)` Looks Successful Even When the Data-Fetching Tool Failed"

Separate the assignment with command substitution from `export`, check the exit code of the value-fetching step, and only then mark the variable.

### 13.6. "Values with Spaces or Wildcards Split into Multiple Arguments"

`export` does not split values. The bug occurs when using unquoted `$VAR` in contexts subject to word splitting and pathname expansion. When passing paths or strings as arguments, use `"$VAR"`.

### 13.7. "Updated PATH, Yet the Command Still Won't Run"

Check `command -v tool`, whether the directory in `PATH` contains a suitable executable, whether permissions and program name are correct, which environment the shell/script runs in, and whether you exported `PATH` if needed by child processes. Do not prepend `.` to `PATH` as a workaround.

### 13.8. "Exported a Variable, Assuming It Appears Automatically in Cron, CI, Services, or Other Terminals"

Each runtime environment has its own rules for supplying environments at process creation. An `export` command in a personal terminal is not global configuration for every job. Configure variables at the exact launch site and verify inside the target process by printing only **non-sensitive names** you need to check.

### 13.9. "Environment Variables Protect Secrets"

No. The environment can appear in dumps, diagnostic logs, process inspection tools, error reports, or core files depending on OS and privileges. Do not print the entire environment to logs, do not commit files containing secrets, and use a secret management service when needed.

## 14. Self-Check Questions

1. How do `NAME=value` and `export NAME=value` differ in a POSIX shell?
2. Why cannot a child shell automatically read every variable of the parent shell?
3. Does `export NAME` create a synchronization channel so running programs see all subsequent changes?
4. If you run `export NAME=one` and then assign `NAME=two`, what does a child shell created afterward receive?
5. Why does `NAME=temporary sh -c '...'` normally not alter `NAME` in the parent shell?
6. Does a POSIX shell require support for `export -n` and `source`?
7. How do `sh ./config.sh` and `. ./config.sh` differ in terms of processes and retained variables?
8. If you run `export TOKEN=...`, should you print `export -p` to a public log to verify?
9. Why can `export PATH=".:$PATH"` be dangerous?
10. When writing `export NAME="$(command)"`, what must you watch out for regarding exit codes?
11. Are an "unset" variable and a "set to empty string" variable always treated the same when validating configuration?
12. What syntax does PowerShell use for the equivalent goal of "providing MODE to a child process"?

### 14.1. Answers and Explanations

1. Assignment creates/updates a shell variable; `export` also marks the variable name to pass its value to child processes.
2. A child process receives the environment passed by the parent, and does not automatically inherit all regular variables and internal scopes of the parent shell.
3. No; the environment is typically formed at process creation and does not automatically synchronize in two directions.
4. `two`, because the exported flag persists when the variable name is assigned a new value.
5. The assignment prefix is applied to the child command in this case, while ordinary variables in the parent shell are not permanently altered.
6. No. `.` is the standard POSIX file-sourcing mechanism, whereas `source` and `export -n` are extensions of certain shells.
7. `sh` opens a separate process; `.` executes the file's contents in the current shell and can leave behind assignments, exports, or directory changes.
8. No; the exported list may contain sensitive data. Inspect only specific dummy/required names.
9. Because the shell could prioritize programs in the CWD, creating a risk of accidentally invoking an executable in an untrusted directory.
10. Check the exit status of the value-generation step separately, so `export`'s success status does not mask an error.
11. No. Parameter expansions `${NAME-word}` and `${NAME:-word}` reflect this distinction.
12. Set `$env:MODE = 'value'` in the PowerShell process or configure a dedicated environment for the launched process.

## 15. Quick Reference Table Before Using `export` at Work

| What do you want to do? | Approach |
|---|---|
| Set a variable for use in the current shell | `NAME=value`. |
| Place an existing variable into child commands' environment | `export NAME`. |
| Both assign and export | `export NAME=value`. |
| Pass a value only to one external command | `NAME=value command` or `env NAME=value command`. |
| Prevent a child command from receiving a variable | Do not export it; if already exported and you want to clear name/value, consider `unset NAME`. |
| Keep config file changes in the current session | `. ./trusted-config.sh` once you have inspected and trusted the file. |
| Keep experiments from affecting the parent shell | Wrap in a subshell `( ... )` or launch a new process. |
| Need portable POSIX `sh` | Use `export`, `.`, `sh`; avoid `source`, `local`, `export -n` unless the target shell is confirmed. |
| Encounter "missing variable in job" error | Check the environment at **where the job is launched**, not just in your personal terminal. |
| Pass sensitive data | Use an appropriate secret management mechanism, restricting logs and access permissions. |

**Final takeaway:** In POSIX-style shells, `export` marks a variable name so the shell includes that variable's **current value** in the environment when launching subsequent commands. To predict results accurately, you must know whether code runs in the same shell, a subshell, or a separate process; whether the variable has been marked exported; and when the child process was created. This is the basis for passing configuration to scripts, controlling `PATH`, and automating work testably.
