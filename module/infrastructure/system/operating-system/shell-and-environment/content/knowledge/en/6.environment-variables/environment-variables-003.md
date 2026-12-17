# Why Changes in a Child Process Do Not Automatically Modify the Parent's Environment

> **Chapter:** Environment Variables
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Master the command-line environment through shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practice writing scripts, controlling processes, configuring PATH, and distinguishing Bash from PowerShell to automate tasks safely and reliably.

You open Bash, set `APP_MODE=development`, and run a script containing `export APP_MODE=production`. Inside the script, the value may be `production`, yet when the script finishes and returns to the original Bash session, `APP_MODE` is still `development`. The same thing happens when one PowerShell process invokes another PowerShell process: an environment variable modified in the new process does not automatically update the calling process's environment.

This is a **fundamental rule of process boundaries**. Understanding this rule correctly helps you predict the behavior of child shells, scripts, pipelines, command substitution, SSH sessions, build tools, and CI/CD, while choosing the right mechanism to pass data back to the parent shell.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a **per-process** environment is and why environment inheritance does not create a two-way shared variable store.
2. Observe a variable being passed from a parent Bash process to a child Bash process, and confirm that changes in the child do not flow back to the parent.
3. Distinguish shell variables from environment variables, `export`, `unset`, per-command variable assignments, and modifying `PATH`.
4. Distinguish running a script in a **child process** from `source`/`.` in the **current shell**; recognize subshells, command groups, functions, and command substitution.
5. Apply equivalent rules in PowerShell and CMD without confusing **language scoping** with **process boundaries**.
6. Choose an explicit way to receive return data using stdout, exit codes, output files, or inter-process communication mechanisms.
7. Diagnose why configuration stops taking effect after a script, CI task, or terminal session finishes.

## 2. Which Process Owns the Environment?

**Environment variables** are name–value pairs provided to a process by the operating system or launch mechanism. They are commonly used to configure programs—for example, `PATH` (directories searched for programs), `LANG` (language locale), or `APP_MODE` defined by an application.

Do not picture environment variables as "a single machine-wide table" that all processes directly read and mutate. When a program runs, it has **its own environment**. In the standard workflow, a child process's environment is **initialized from the values supplied by its parent process** at process creation time.

Three consequences follow from this:

- **Parent → child:** The parent process can pass values to the child at launch. Normally, the child receives an initial set of values matching the environment passed by the parent.
- **Child modifies itself:** The child can modify or delete variables in **its own environment**. This does not automatically turn into a command that alters the parent process's environment.
- **Child → parent:** For the parent to receive a new value, the two sides must use an **intentional exchange mechanism** such as stdout, a pipe, a file, or IPC; then **the parent process itself** updates its own environment if needed.

Example with the `APP_MODE` variable:

```mermaid
flowchart TD
    P["Parent Bash (PID 100): APP_MODE=development"] -->|Launches child Bash| C["Child Bash (PID 101): APP_MODE=development"]
    C -->|export APP_MODE=production| M["Child Bash environment: APP_MODE=production"]
    M -->|Exits| X["Child process terminates"]
    P --> A["Parent Bash continues: APP_MODE=development"]
    X -.->|Does not automatically send updates| A
```

The PIDs in the diagram are illustrative only; they are not actual values on your machine.

> **Core rule:** Environment inheritance **provides initial state for the created process**; it does not grant every child process permission to mutate a shared environment table owned by the parent.

## 3. Verifying in Bash: Child Changes, Parent Stays Unchanged

This example uses a lesson-specific variable and does not alter system configuration.

```bash
# Run line by line in a Bash session.
export LESSON_MODE='development'
printf 'Parent before: %s\n' "$LESSON_MODE"

bash -c '
    printf "Child inherited: %s\n" "$LESSON_MODE"
    export LESSON_MODE="production"
    printf "Child changed: %s\n" "$LESSON_MODE"
'

printf 'Parent after: %s\n' "$LESSON_MODE"
```

Expected output:

```text
Parent before: development
Child inherited: development
Child changed: production
Parent after: development
```

Step-by-step explanation:

1. `export LESSON_MODE='development'` gives the current Bash a variable with value `development` and marks it to be passed to child programs.
2. `bash -c '...'` starts a **new Bash process** to execute the commands inside single quotes.
3. The child process reads the passed value and sees `development`.
4. `export LESSON_MODE="production"` modifies only **the child Bash's** environment.
5. The child Bash exits. The parent Bash continues executing with its own value `development`.

The key point is not that Bash "fails to notice" the new value. The new value lives inside **a different process**, and there is no default mechanism copying it back into the parent Bash.

To clean up the test variable in the current Bash session:

```bash
unset LESSON_MODE
```

### What If the Child Deletes the Variable Using `unset`?

```bash
export LESSON_MODE='parent'

bash -c '
    unset LESSON_MODE
    printf "Child sees: <%s>\n" "${LESSON_MODE-<unset>}"
'

printf 'Parent sees: <%s>\n' "$LESSON_MODE"
```

Expected output: the child prints `<unset>`, and the parent prints `<parent>`. **Deleting** a variable in the child process does not delete the parent's variable either.

## 4. What Does `export` Actually Affect?

In Bash, you must distinguish between **a shell variable** and **a variable exported into the environment of child programs**.

```bash
unset LESSON_LOCAL
LESSON_LOCAL='only-in-parent'

bash -c '
    printf "Child before export: <%s>\n" "${LESSON_LOCAL-<unset>}"
'

export LESSON_LOCAL
bash -c '
    printf "Child after export: <%s>\n" "${LESSON_LOCAL-<unset>}"
'
```

Expected output:

```text
Child before export: <<unset>>
Child after export: <only-in-parent>
```

The first time, `LESSON_LOCAL` is a variable of the parent Bash but has not been exported; the child Bash does not receive it as an environment variable. After `export LESSON_LOCAL`, child processes **created afterward** can receive it.

**`export` does not mean "global across the entire operating system."** It simply marks a variable to be included in the environment of appropriately launched child commands/processes. If a child process calls `export` itself, that does not change the rule: the effect stays within that child process and processes it launches later.

### Setting a Variable for Only One Statement

```bash
unset LESSON_REGION

LESSON_REGION='test' bash -c '
    printf "Child region: %s\n" "$LESSON_REGION"
'

printf 'Parent region: <%s>\n' "${LESSON_REGION-<unset>}"
```

Expected output:

```text
Child region: test
Parent region: <<unset>>
```

In Bash, the form `NAME=value command` passes a variable into **that command's environment** without permanently setting it in the calling shell. This is convenient when running a one-off command with different settings.

For example, you can run `APP_MODE=staging ./run-check.sh` once the script and execute permissions are ready. Avoid placing passwords or tokens directly on the command line if the environment records shell history or command logs.

## 5. What Happens When the Operating System Creates a Process?

The simple model above matches common execution mechanisms, even though implementation details differ by platform.

### On Unix-like Systems

A program can create a child process via a mechanism like `fork()`, and then have that process execute another program via `execve()` (or the `exec` family of APIs). `fork()` creates a process with inherited initial state; the OS may use *copy-on-write* to optimize memory. `execve()` replaces the program in the calling process and receives the environment variable list supplied by the caller.

Key points to understand:

- Two processes **do not become a single shared environment variable space editable in both directions** merely because the child was forked from the parent.
- *Copy-on-write* optimization is a memory management detail: it does not turn `export` in the child into a modification of the parent's variables.
- A program can specify a custom set of environment variables when executing another process, without being required to forward every variable it holds.
- Running `exec some-program` in a shell **replaces the running shell itself** with another program. It does not create a mechanism to modify another parent shell's environment.

### On Windows

Applications typically create processes using APIs such as `CreateProcess`. The new process is given an **environment block**, which may be inherited from the creating process or explicitly specified. After creation, modifying the environment block in the child process does not automatically update the parent's environment block.

Thus, Bash on Linux, PowerShell on Windows, and other Windows programs all share one principle: **the environment is per-process state**, and creating and passing environments must be done explicitly.

### Parent Modifies Environment After Child Is Already Running

An already-running child process does not automatically update its environment when the parent changes a variable after creation time. Each side has its own state. If ongoing configuration updates are needed, the application must use a dedicated communication mechanism (such as a pipe, socket, event, or reloaded config file), rather than expecting `export` changes in the parent to appear automatically in an existing child.

## 6. Running a Script as a Child Process vs. `source`

This is a common cause of the mistake: "Why did I run a script to set a variable, and when I returned to the terminal, the variable hadn't changed?"

Suppose you have a file `set-mode.sh` containing:

```bash
# Contents of set-mode.sh
export LESSON_MODE='production'
printf 'Inside script: %s\n' "$LESSON_MODE"
```

If from the parent Bash you run:

```bash
export LESSON_MODE='development'

bash ./set-mode.sh
printf 'Parent after bash script: %s\n' "$LESSON_MODE"
```

The script executes inside a **child Bash**, so the script's `export` command does not modify the variable in the interactive Bash that invoked it. The value on the last line remains `development`.

However, if you run:

```bash
export LESSON_MODE='development'

source ./set-mode.sh
printf 'Parent after source: %s\n' "$LESSON_MODE"
```

In Bash, `source FILE` (or `. FILE`) reads and executes statements in the **current shell context**. Therefore, `LESSON_MODE` after `source` can become `production`.

| Invocation from Bash | Where does it execute? | Does `export` inside change the calling Bash's variables? |
| --- | --- | --- |
| `bash ./set-mode.sh` | A new Bash process. | No. |
| `./set-mode.sh` with executable file and proper shebang | Typically a separate program/interpreter launched. | No. |
| `source ./set-mode.sh` | The current Bash itself. | Yes. |
| `. ./set-mode.sh` | The current Bash itself. | Yes. |

**Warning when using `source`:** It executes **all commands** in the file with the privileges of the current shell. Never `source` untrusted files or files containing arbitrary input. Besides changing variables, it can change directories, functions, shell options, and even call `exit` to terminate the current session.

### Why Doesn't Invoking a Script with `bash` Bring Changes Back to the Parent?

The line `bash ./set-mode.sh` is a request to **spawn another Bash to execute the script**. When the child program finishes, the parent shell only receives standard information such as the exit code and any data sent through streams or files. The OS does not inspect variables the child modified and write them back into the parent.

## 7. Bash: Functions, Subshells, and Command Groups

Not every pair of brackets or function call creates a new process. You must distinguish **execution contexts**.

### 7.1. Bash Functions Run in the Current Shell

```bash
LESSON_LEVEL='parent'

change_level() {
    LESSON_LEVEL='function'
}

change_level
printf 'After function: %s\n' "$LESSON_LEVEL"
```

Output: `function`. When calling an ordinary function within the same Bash, assigning to a shell variable (not declared `local`) can modify the calling shell's variable. **An ordinary Bash function does not need to spawn a new shell process.**

Inside a function, `local LESSON_LEVEL` creates a variable scoped locally to the function; when the function returns, that local variable does not overwrite the outer value through ordinary assignment.

### 7.2. Parentheses `(...)` Create a Subshell Context

```bash
LESSON_LEVEL='parent'

(
    LESSON_LEVEL='subshell'
    printf 'Inside parentheses: %s\n' "$LESSON_LEVEL"
)

printf 'After parentheses: %s\n' "$LESSON_LEVEL"
```

Output:

```text
Inside parentheses: subshell
After parentheses: parent
```

In Bash, commands grouped in `(...)` run in a **subshell environment**; changes to its variables do not propagate back to the parent shell. In many cases Bash uses a child process for a subshell, but what matters when reading scripts is **the context boundary and that modifications do not return**.

### 7.3. Braces `{ ...; }` Keep the Current Shell Context

```bash
LESSON_LEVEL='parent'

{
    LESSON_LEVEL='group'
    printf 'Inside braces: %s\n' "$LESSON_LEVEL"
}

printf 'After braces: %s\n' "$LESSON_LEVEL"
```

The output after the group is `group`. A `{ ...; }` group runs in the current shell under normal conditions; the `;` or newline before `}` is an important syntactic detail.

| Bash construct | Effect on variables in the calling shell |
| --- | --- |
| Direct assignment `X=value` | Changes in the current shell. |
| Normal function call | Can change variables of the current shell, depending on `local` and scope. |
| Group `{ X=value; }` | Can change variables of the current shell. |
| Group `( X=value )` | Does not propagate changes back to the calling shell. |
| `bash -c 'X=value'` | Does not propagate changes back to the parent Bash. |
| `source ./script.sh` | Executes in the current shell; can change variables. |

## 8. Command Substitution and Pipelines Can Create Their Own Boundaries

### Command Substitution `$(...)`

```bash
LESSON_STATE='parent'

result="$(
    LESSON_STATE='child'
    printf 'computed'
)"

printf 'result: %s\n' "$result"
printf 'parent state: %s\n' "$LESSON_STATE"
```

The value of `result` is `computed`, while the parent Bash's `LESSON_STATE` remains `parent`. Here, **stdout data** is brought back via command substitution; variables modified inside the child execution context are not transferred back that way.

In Bash, command substitution also strips trailing newlines from the captured output. Therefore, do not use this mechanism to transport binary data or formats where trailing newlines are significant.

### Pipeline `|`

In Bash, multiple parts of a pipeline are run in subshell environments. For example:

```bash
LESSON_COUNT='before'

printf 'hello\n' | while IFS= read -r line; do
    LESSON_COUNT="$line"
done

printf 'After pipeline: %s\n' "$LESSON_COUNT"
```

Under standard Bash settings, the final output is `before` because the `while` loop after the pipe normally runs in a subshell environment. However, Bash has a `lastpipe` option that can alter how the final pipeline segment executes under certain conditions; other shells also have their own rules. Do not turn "every pipeline segment runs in a child process" into an absolute rule across all shells.

To update a variable directly in the current Bash, you can avoid a subshell-creating pipeline using an appropriate construct. For example, with process substitution:

```bash
LESSON_COUNT='before'

while IFS= read -r line; do
    LESSON_COUNT="$line"
done < <(printf 'hello\n')

printf 'After loop: %s\n' "$LESSON_COUNT"
```

In Bash, the `while` loop in this example runs in the shell executing the snippet; `printf` provides input via process substitution. The result is normally `hello`. The `< <(...)` syntax belongs to Bash and some other shells, and **is not universal POSIX `sh` syntax**.

## 9. PowerShell: Process Environment and Variable Scope Are Two Separate Issues

PowerShell has **PowerShell variables** like `$Mode` and **environment variables** like `$env:LESSON_MODE`. These two are different:

- `$Mode` is managed by PowerShell across scopes such as local, script, and global.
- `$env:LESSON_MODE` is an entry in the **current PowerShell process's** environment, which can be passed to child processes.
- When PowerShell spawns another `pwsh` process, that process receives the initial environment passed to it and can modify its own environment without modifying the parent PowerShell's environment.

### Example with PowerShell 7+

Run in a PowerShell session that has `pwsh`:

```powershell
$env:LESSON_MODE = 'development'
Write-Output "Parent before: $env:LESSON_MODE"

pwsh -NoProfile -Command '
    Write-Output "Child inherited: $env:LESSON_MODE"
    $env:LESSON_MODE = "production"
    Write-Output "Child changed: $env:LESSON_MODE"
'

Write-Output "Parent after: $env:LESSON_MODE"
```

Expected output:

```text
Parent before: development
Child inherited: development
Child changed: production
Parent after: development
```

On machines that only have **Windows PowerShell 5.1**, you can replace `pwsh` with `powershell.exe` to demonstrate the same boundary. The child PowerShell snippet in the example uses syntax compatible with both versions.

### Running a Script Block in the Same PowerShell Is Different

```powershell
$env:LESSON_MODE = 'development'

& {
    $env:LESSON_MODE = 'production'
}

Write-Output "After script block: $env:LESSON_MODE"
```

The result is `production`. The call operator `&` runs a **script block in the current PowerShell process**, even though the script block has its own PowerShell scope for regular variables. `$env:...` variables belong to the **process** environment, so the change is immediately observable after the script block.

Therefore, "changes in a *child scope* do not propagate back" and "changes in a *child process* do not propagate back" **are not the same rule**. Language variable scoping and process boundaries must be analyzed separately.

### PowerShell Scripts and Dot Sourcing

When calling a `.ps1` file in the same PowerShell via `& ./set-mode.ps1`, the script runs in the **same PowerShell process** with its own **script scope**; `$env:NAME` environment variables still belong to that process. Thus, assigning `$env:LESSON_MODE` inside the script can remain visible after the script finishes.

When calling `pwsh -File ./set-mode.ps1`, that is a **new process**, so changing `$env:LESSON_MODE` in the child process does not update the parent PowerShell.

The dot-sourcing operator `. ./set-mode.ps1` runs the script contents in the **current scope**, primarily affecting how **regular PowerShell variables and functions** are retained after the script runs. You do not need dot sourcing just to modify an environment variable in the same PowerShell process.

| Invocation from PowerShell | Spawns a different PowerShell process? | Affects `$env:NAME` of the calling process |
| --- | --- | --- |
| `& { $env:NAME = 'x' }` | No. | Yes. |
| `& ./set-mode.ps1` | No, when invoking a PowerShell script in the same host. | Possibly yes. |
| `. ./set-mode.ps1` | No. | Possibly yes; also affects variables/functions in the caller scope. |
| `pwsh -File ./set-mode.ps1` | Yes. | Does not automatically update. |
| `Start-Process pwsh ...` | Yes. | Does not automatically update. |

Statements that change the environment in a **trusted script** have real effects on the running process; be careful if a script modifies `PATH` or important session variables.

## 10. CMD and Batch Files on Windows

CMD also works with the process environment, though its syntax differs from Bash and PowerShell.

Example from a `cmd.exe` window:

```bat
@echo off
set "LESSON_MODE=development"
echo Parent before: %LESSON_MODE%

cmd /c "set LESSON_MODE=production && set LESSON_MODE"

echo Parent after: %LESSON_MODE%
```

`cmd /c ...` runs **a new CMD session** and then exits. In that session, the variable is changed to `production`; back in the parent CMD, the variable remains `development`.

If those commands were placed in a batch file and invoked as a batch file in **the same CMD process**, `set` operations can alter the environment of the CMD running the batch file unless constrained by mechanisms like `setlocal`/`endlocal`. This is a difference between running a batch script in the same CMD and spawning a new `cmd /c`.

```bat
@echo off
set "LESSON_MODE=parent"
setlocal
set "LESSON_MODE=temporary"
echo Inside setlocal: %LESSON_MODE%
endlocal
echo After endlocal: %LESSON_MODE%
```

`setlocal`/`endlocal` manages an **environment scope within a CMD session**. It does not turn the running CMD into a separate process. Inside parenthesized blocks and loops, CMD's `%NAME%` expansion happens at parse time and can produce unexpected output; consider *delayed expansion* when using complex constructs.

## 11. How Can a Child Return Results to the Parent?

The rule "a child does not automatically modify the parent's environment" **does not mean the parent cannot receive data from the child**. You must use a communication channel and have the parent explicitly apply the result.

### 11.1. Using stdout: Simple and Explicit

Example of a parent Bash retrieving a value computed by a child Bash:

```bash
# Inside the child command, print only the value to stdout.
new_mode="$(bash -c 'printf "%s" "validated-staging"')"

# The parent Bash itself assigns the variable.
export LESSON_MODE="$new_mode"
printf 'Parent adopted: %s\n' "$LESSON_MODE"
```

Here, the value travels from child to parent **via stdout**, and then **the parent Bash** runs `export`. That is why the variable in the parent changes; there is no automatic reverse environment update.

When using command substitution in production scripts:

- Do not mix logs with return data on stdout; send logs to stderr instead.
- Check the child command's exit code, especially when output could be empty.
- Quote values when assigning and using them; do not re-interpret output as shell syntax with `eval`.
- For multi-field data, use a structured format and proper parser rather than splitting strings on whitespace.

### 11.2. Receiving Data in PowerShell

```powershell
# Invoke a new process, capture output, and explicitly assign in the parent.
$newMode = pwsh -NoProfile -Command 'Write-Output "validated-staging"'

if ($LASTEXITCODE -ne 0) {
    throw 'Child PowerShell failed'
}

$env:LESSON_MODE = $newMode
Write-Output "Parent adopted: $env:LESSON_MODE"
```

The example assumes PowerShell 7+ is installed with `pwsh`. If multi-line output is needed, `$newMode` may be a collection of values; defining the output schema and validating results is the parent script's responsibility.

### 11.3. Exit Codes, Output Files, and IPC

| Result channel | Suitable when | Notes |
| --- | --- | --- |
| **Exit code** | Success/failure or small agreed-upon status codes. | Conveys compact status, not a whole set of variables. In Bash check `$?`; in PowerShell `$LASTEXITCODE` for the most recent native program. |
| **stdout / pipe** | Returning strings, structured data, or transformed output. | Must define format and separate logs from data. |
| **Output file** | Returning many values or large data across processing steps. | Specify path, permissions, read timing, cleanup, and protection of sensitive data. |
| **Socket / IPC / API** | Long-running processes needing two-way exchange or real-time updates. | Requires appropriate protocol, authentication, and error handling. |
| **`source` a trusted script in Bash** | You want to alter the current shell's state directly. | Script runs with full privileges of the current shell; never treat as a channel for untrusted data. |

For output produced by a child process, never blindly run `eval "$result"` or `Invoke-Expression $result` to "re-import export commands" from output. Doing so turns data into executable code and can execute unintended content.

## 12. Real-World Scenario: A Script Sets PATH, but the Terminal Does Not See It

Suppose you have `setup-toolchain.sh`:

```bash
#!/usr/bin/env bash
export PATH="/opt/toolchain/bin:$PATH"
printf 'In setup script, PATH starts with: %s\n' "/opt/toolchain/bin"
```

You run:

```bash
bash ./setup-toolchain.sh
command -v compiler
```

If `compiler` only resides in `/opt/toolchain/bin`, the lookup command in the parent Bash **will not necessarily find it**. Reason: `PATH` was added in the **child Bash** running the script, not applied to the parent Bash.

If you need to modify the current Bash session and trust the script's contents, you can run:

```bash
source ./setup-toolchain.sh
command -v compiler
```

Before doing so, verify whether `/opt/toolchain/bin` exists, whether it contains the right tool, and whether it fits your current session's goals. `source` can produce side effects beyond `PATH`.

**A less invasive option:** Run a program directly with `PATH` scoped to that invocation only:

```bash
PATH="/opt/toolchain/bin:$PATH" compiler --version
```

This example assumes `compiler` is installed in the appropriate location. It is useful when you do not want to alter `PATH` for the entire shell session.

## 13. Terminals, SSH, CI/CD, and Containers

### Terminal Sessions and Startup Files

If a terminal runs Bash and then spawns a child Bash, values passed at process creation can be received by the child Bash. However, the new shell can also read startup files depending on **login shell**, **interactive shell**, invocation mode, and configuration. That can modify values in the **new shell**, without automatically updating the parent shell.

Editing `~/.bashrc`, `~/.profile`, or a corresponding shell config file affects only sessions/launch modes that read that file. It does not automatically alter the environment of any already-running processes.

### SSH and Remote Machines

```bash
ssh example-host 'export LESSON_MODE=remote; printf "%s\n" "$LESSON_MODE"'
```

This is a syntax example requiring a valid target host and SSH access. The command executes in the **remote environment** and does not modify variables in the local terminal. When the remote command exits, environment changes made there do not automatically propagate back to the local shell.

### CI/CD

Many CI systems run **steps** or **jobs** in separate processes or shells. For example, `export LESSON_MODE=staging` in one step may not appear in the next step. To pass configuration between steps, use the mechanisms supported by the CI platform, such as output variables, CI-designated environment files, or artifacts. Do not assume all statements in a workflow share the same parent shell.

### Containers

The environment configured when creating or starting a container affects processes launched with that configuration. A process inside a container calling `export` only modifies its own environment and child processes it spawns later; it does not propagate back to the host's environment or other container processes.

## 14. Why Changing System Settings Does Not Update the Current Session

On Windows, some tools can save environment variables at the **user or machine scope** for future processes to use. For instance, `setx` sets persistent environment settings according to Windows rules, but **does not modify the environment of an already-running CMD/PowerShell window**. Whether a new process sees the value right away depends on its parent launcher and environment refreshes.

On Unix-like systems, editing shell startup files likewise does not broadcast updates to live processes. Each process must be recreated, re-read its configuration, or be updated through an application-supported mechanism.

Therefore, distinguish three layers:

1. **Values in the current process** — immediately readable in the active shell.
2. **Values the process will pass to a new child** — dependent on the launcher process's environment state and how it spawns children.
3. **Values saved in persistent configuration** — can affect future sessions elsewhere, but do not automatically alter already-running processes.

Confusing these three layers often leads to editing `PATH` or app variables repeatedly while the running tool retains its old configuration.

## 15. Misconceptions to Avoid

| Misconception | Correct understanding |
| --- | --- |
| "`export` creates a global variable that every process immediately sees." | `export` in Bash puts the variable into the environment of appropriate child commands/processes, not a machine-wide table. |
| "When a child Bash changes a variable, the parent Bash picks up the value after the child exits." | A child usually has no channel to mutate the parent's environment; the parent must explicitly read output and assign. |
| "`source` and `bash script.sh` are the same." | `source` runs in the current shell, whereas `bash script.sh` spawns another Bash. |
| "Every command inside a PowerShell script runs in a child process." | Script blocks and `.ps1` scripts normally run in the same PowerShell process; language scoping is a separate matter. |
| "PowerShell variable `$Mode` is the same as environment variable `$env:MODE`." | `$Mode` is a scoped PowerShell variable; `$env:MODE` is the process environment. |
| "Changing `PATH` inside a script is enough for the interactive shell to find the tool." | That is true only if the change occurs inside the exact shell/process that needs it. |
| "Changing `PATH` in the parent immediately changes an already-running child." | A running child has its own environment and does not automatically receive updates after creation. |
| "To bring variables back from a child, just `eval` its output." | `eval` can execute untrusted code; use a data channel with a parser and explicit variable assignment. |

### Security Issues When Passing Variables

Do not record tokens or passwords in learning examples, stdout, CI logs, or diagnostic reports. Some systems may allow processes or accounts with appropriate privileges to inspect portions of another process's environment. When launching third-party tools, consider restricting which variables are inherited; a child process's environment should not automatically receive all secrets if it does not need them.

For commands taking paths or external content, use proper shell quoting and pass data as arguments rather than building command strings and re-executing them.

## 16. Hands-On Exercises

### Exercise 1 — Predict Bash Output

```bash
export X='one'
bash -c 'X=two; printf "child=%s\n" "$X"'
printf 'parent=%s\n' "$X"
```

**Question:** What are the two output lines?

**Suggested answer:** `child=two` and `parent=one`. The child Bash process receives `one` and modifies its own copy to `two`. The parent Bash is unchanged.

### Exercise 2 — Distinguish Unexported vs. Exported

```bash
unset LESSON_TEMP
LESSON_TEMP='visible-in-parent'
bash -c 'printf "child=<%s>\n" "${LESSON_TEMP-<unset>}"'
```

**Question:** Why does the child not print `visible-in-parent`? Fix it in one step so the child receives the value.

**Suggested answer:** The shell variable was not `export`ed, so it is absent from the passed environment. Add `export LESSON_TEMP` in the parent Bash **before** invoking the child Bash.

### Exercise 3 — `source` or Child Program?

Contents of `set-env.sh`:

```bash
export LESSON_PROJECT='demo'
```

**Question:** If you want the variable available in the interactive Bash right after running the file, should you choose `bash ./set-env.sh` or `source ./set-env.sh`?

**Suggested answer:** Choose `source ./set-env.sh` if the file is **inspected and trusted**, because it runs in the current Bash. `bash ./set-env.sh` runs in a child Bash.

### Exercise 4 — Subshells and Command Groups

```bash
VALUE='start'
( VALUE='round' )
printf '%s\n' "$VALUE"
{ VALUE='brace'; }
printf '%s\n' "$VALUE"
```

**Question:** What are the two printed lines?

**Suggested answer:** `start` then `brace`. Parentheses create a subshell context, whereas braces run in the current shell in this example.

### Exercise 5 — Distinguish PowerShell Script Scope from Child Processes

From a running PowerShell, you invoke:

```powershell
$env:LESSON_MODE = 'development'
& { $env:LESSON_MODE = 'production' }
Write-Output $env:LESSON_MODE
```

**Question:** What is the output? Does it contradict the rule "a child does not modify the parent's environment"?

**Suggested answer:** `production`. The script block executes in the **same PowerShell process**, so the change to `$env:...` is observable after the call. No child process modified a parent here.

### Exercise 6 — Returning Results to the Parent

A child program computes the branch name to build and prints `release-test`. The parent Bash wants to store it in `BUILD_BRANCH`.

**Question:** Which approach is appropriate: (a) the child runs `export BUILD_BRANCH=release-test` and exits, or (b) the parent captures stdout from the child and assigns `BUILD_BRANCH` itself?

**Suggested answer:** (b). The child program only provides output over a data channel; the parent Bash must read, validate, and assign the value itself, e.g., `BUILD_BRANCH="$(command-that-prints-branch)"` and then `export BUILD_BRANCH` if it must be passed to subsequent child processes.

## 17. Key Takeaways

**Environment variables belong to each process.** When creating a child process, the parent can pass a set of variables as the child's initial environment. Afterward, `export`, `unset`, or assignments in the child only modify the state of the child and subsequent processes created from it; **they do not automatically modify the parent's environment**.

In Bash, `bash script.sh` differs from `source script.sh`; `(...)` differs from `{ ...; }`. In PowerShell, distinguish script scope from spawning a new `pwsh` process. When you want results back from a child, have the child emit clear output or exit codes and have **the parent explicitly update its own variables**. This is the foundation for controlling `PATH`, quoting, scripts, pipelines, and exit codes in safe automation workflows.
