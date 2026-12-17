# Inheritance Relationship Between Parent and Child Processes

When you open a terminal, run a command, start a script, or invoke another program, the operating system must provide the new process with an **execution environment** (*environment*). The environment consists of **name–value** pairs such as `PATH`, `HOME`, `LANG`, and user- or application-defined variables. Understanding how a **parent process** passes its environment to a **child process** explains why one command sees a variable while another does not, why configuring PATH in one tab does not automatically propagate to another tab, and how to write testable Bash/PowerShell scripts.

In the **Environment Variables** chapter, the principle to remember is:

> **A child process receives its initial environment when it is launched. Afterward, the parent's and child's environments are independent: modifying the environment on one side does not automatically update the other.**

You must distinguish **internal shell variables**, **environment variables passed at process launch**, and **other data-passing mechanisms** such as arguments, stdin/stdout, files, or IPC. This lesson illustrates these concepts using Bash, PowerShell, script execution workflows, the `PATH` variable, pipelines, and exit codes.

## 1. Parent Processes, Child Processes, and the Environment

A **process** is a running program with its own resources and state. When program A creates program B, A is commonly called the **parent** and B the **child**. A child process has its own PID; the parent can wait for the child to finish, receive its exit code, or exchange data via pipes, files, sockets, and other mechanisms.

Example of a common model:

~~~text
Terminal application
    └── Interactive Bash (process P)
          ├── git status          (process C1)
          ├── python3 worker.py   (process C2)
          └── bash build.sh       (process C3)

Initial environments of C1, C2, C3:
constructed from the environment passed by P at the time each process is created.

After launch:
P modifies variable ──X──> running C1, C2, C3
C2 modifies variable ──X──> P or C1
~~~

The arrow `──X──>` denotes **no automatic environment updates** between already-running processes. On POSIX systems, an external command is typically launched via `fork`/`exec` or an equivalent process-creation mechanism; the OS passes the list of environment variables to the new process image. On Windows, when creating a process via an API such as `CreateProcess`, the new process receives the supplied **environment block**, usually derived from the creating process's environment.

Important point: the parent **can select, modify, or completely replace** the environment passed when creating a child. Therefore, saying "the child always receives all variables from the parent" is an oversimplification. Tools such as `env -i`, `sudo`, container runtimes, service managers, shell profiles, and process-creation APIs can restrict or rebuild the environment.

### 1.1. What Data Type Are Environment Variables?

At the standard program interface, environment variables are **string values** associated with names. In POSIX, the environment passed to a program takes the form of an array of NUL-terminated `NAME=value` strings; names cannot contain `=` and neither names nor values can contain NUL bytes. On Windows, the environment block uses strings following Windows conventions and has specific details regarding Unicode and case sensitivity.

Example:

~~~text
APP_MODE=development
LOG_LEVEL=info
APP_PORT=8080
PATH=/usr/local/bin:/usr/bin:/bin
~~~

The value `APP_PORT=8080` remains a **string**; it does not automatically become an integer. The application must parse and validate the value before using it. Having the same variable name hold different values in two processes is completely normal.

## 2. Bash: Shell Variables Differ from Exported Variables

Bash manages variables within its own context. When assigning a variable:

~~~bash
COURSE_MODE='practice'
printf 'Parent sees: %s\n' "$COURSE_MODE"
~~~

The current shell sees `COURSE_MODE`. However, if a variable has not been marked with `export`, an **executed child program** normally does not receive that variable in its environment.

Verification:

~~~bash
COURSE_MODE='practice'

# Parent Bash expands the variable before running printf.
printf 'Parent shell: %s\n' "$COURSE_MODE"

# A new Bash receives the environment passed from the parent.
bash -c 'printf "Child shell: %s\n" "${COURSE_MODE-<unset>}"'
~~~

Assuming the child shell does not create a variable with the same name via startup configuration, the expected output is:

~~~text
Parent shell: practice
Child shell: <unset>
~~~

In the example, `${COURSE_MODE-<unset>}` is Bash syntax that returns the fallback `<unset>` when the variable is undefined. Curly braces clearly separate the variable name and handle the undefined case.

Now mark the variable for the child environment:

~~~bash
export COURSE_MODE='practice'

bash -c 'printf "Child shell: %s\n" "$COURSE_MODE"'
~~~

Expected output:

~~~text
Child shell: practice
~~~

`export` **does not send a direct message** to already-running child processes. It marks the variable so Bash includes it in the environment of **programs launched subsequently**.

There are two equivalent ways to mark a Bash variable as exported:

~~~bash
COURSE_MODE='practice'
export COURSE_MODE

# Or assign and export in the same statement:
export COURSE_MODE='practice'
~~~

Not every shell variable is an environment variable. Conversely, when Bash starts with an environment containing valid variables, Bash typically imports them as shell variables with the corresponding export attribute.

## 3. Verifying Which Variables a Child Program Actually Receives

Simply running `echo "$COURSE_MODE"` in the current shell **does not prove** that a child program receives the variable, because the parent shell expands `$COURSE_MODE` itself before invoking the command.

Place the variable read **inside the child shell**:

~~~bash
COURSE_VISIBLE='yes'
COURSE_PRIVATE='only-parent'

export COURSE_VISIBLE

bash -c '
    printf "visible=%s\n" "${COURSE_VISIBLE-<unset>}"
    printf "private=%s\n" "${COURSE_PRIVATE-<unset>}"
'
~~~

Output under normal conditions:

~~~text
visible=yes
private=<unset>
~~~

You can also use `printenv` on environments where this tool is available:

~~~bash
export COURSE_VISIBLE='yes'
printenv COURSE_VISIBLE

# If not exported, an internal shell variable does not appear in the
# environment passed to a new printenv process.
COURSE_PRIVATE='only-parent'
printenv COURSE_PRIVATE
~~~

Some commands return a non-zero exit code when a variable is not found. If you need to check in a script with `set -e`, place the operation inside an `if` condition rather than letting a "variable missing" case accidentally abort the entire script.

### 3.1. Viewing Process IDs to Understand Parent–Child Relationships

In Bash:

~~~bash
printf 'Parent Bash PID: %s\n' "$BASHPID"

bash -c '
    printf "Child Bash PID: %s\n" "$BASHPID"
    printf "Child parent PID: %s\n" "$PPID"
'
~~~

Normally, the PIDs of the two Bash processes differ, and the child shell's `PPID` is the PID of the process that directly created it. However, `PPID` can change meaning if process relationships are reparented when the parent exits; intermediate process launchers or shell command optimizations can also make observations differ from expectations.

In Bash, `$$` usually represents the PID of the main shell but can remain unchanged in some *subshells*; `BASHPID` reflects the currently executing Bash process. PIDs help you observe relationships, but **matching or differing PIDs alone do not prove all environment properties**.

## 4. Inheritance Timing: Receiving the Initial Environment at Creation

Suppose the parent sets `APP_MODE=before` and launches a child process. After the child has started, the parent changes it to `APP_MODE=after`. The child retains its own copy of the environment provided when it started, unless the child itself has a separate mechanism to receive configuration updates.

Bash experiment:

~~~bash
export APP_MODE='before'

bash -c '
    sleep 1
    printf "Child APP_MODE=%s\n" "$APP_MODE"
' &
child_pid=$!

# Modify parent Bash environment after launching the child.
export APP_MODE='after'

wait "$child_pid"
printf 'Parent APP_MODE=%s\n' "$APP_MODE"
~~~

The output is normally:

~~~text
Child APP_MODE=before
Parent APP_MODE=after
~~~

`sleep 1` only delays the child's **read and print**; it does not make the child "re-fetch" the environment from the parent when it wakes up. `wait` waits for the launched process to finish and returns its status. Message ordering is controlled here by `wait`; in real asynchronous programs, log ordering may vary depending on synchronization.

**The reverse does not happen automatically either:** if the child calls `export APP_MODE=child-value`, the value in the parent remains unchanged.

## 5. A Child Cannot Directly Modify Its Parent's Environment Variables

Bash experiment:

~~~bash
export APP_MODE='parent'

bash -c '
    export APP_MODE="child"
    printf "Inside child: %s\n" "$APP_MODE"
'

printf 'Back in parent: %s\n' "$APP_MODE"
~~~

Output:

~~~text
Inside child: child
Back in parent: parent
~~~

When the child Bash modifies its environment, that change belongs to the child process and processes created by the child **afterward**. It is not synchronized back to the parent Bash.

If you truly need to **receive data from a child program**, use an explicit channel:

- **stdout** or pipelines for output data;
- **exit codes** for success/failure status;
- **files** or databases for data that must be stored/shared;
- **sockets, pipes, IPC** for communication between long-lived processes;
- **an explicit configuration protocol**, if the system needs runtime state updates.

Example where the parent receives output from the child's stdout:

~~~bash
result=$(bash -c 'printf "computed-value"')
printf 'Parent received via stdout: %s\n' "$result"
~~~

`result=$(...)` stores the command's standard output into a variable in the parent shell. This is **passing data via stdout**, not the child process directly modifying a parent environment variable. Command substitution strips trailing newlines from the output; do not use this approach for arbitrary binary data.

To capture failure status explicitly:

~~~bash
if bash -c 'exit 7'; then
    printf 'Command succeeded\n'
else
    code=$?
    printf 'Command failed, code=%s\n' "$code" >&2
fi
~~~

Exit code `7` is a status signal, not an environment variable. Distinguishing the two is important when writing pipelines and automation scripts.

## 6. What About a Child Process Created After the Parent Changes a Variable?

If the parent Bash modifies an exported variable **before** launching a second child, the second child can receive the new value:

~~~bash
export LOG_LEVEL='info'
bash -c 'printf "First child: %s\n" "$LOG_LEVEL"'

export LOG_LEVEL='debug'
bash -c 'printf "Second child: %s\n" "$LOG_LEVEL"'
~~~

Expected output:

~~~text
First child: info
Second child: debug
~~~

The difference between the two children is **creation time**. The two processes do not exchange variables with one another.

When a terminal emulator creates a new tab, that tab is usually launched by the **terminal application**, not by the Bash process running in the old tab. Therefore, exporting `LOG_LEVEL` in tab A **does not automatically propagate** the variable to tab B. Editing a profile file and opening a new shell also does not guarantee that an already-running terminal application or service manager has picked up new OS-level environment variables.

## 7. Scoping a Variable to One Command Without Modifying the Parent Shell

In Bash, an assignment placed before an external command can set an environment variable for **that invocation**:

~~~bash
# Assume APP_MODE is not set before this snippet.
APP_MODE='test' bash -c 'printf "Child sees: %s\n" "$APP_MODE"'

printf 'Parent afterward: %s\n' "${APP_MODE-<unset>}"
~~~

Given that `APP_MODE` initially did not exist, the parent still reports `<unset>`. This syntax is very useful when testing a program with a specific configuration without changing the entire shell's setup.

Another explicit way on many Unix-like systems is to use the `env` utility:

~~~bash
env APP_MODE='test' LOG_LEVEL='debug' \
  bash -c 'printf "%s / %s\n" "$APP_MODE" "$LOG_LEVEL"'
~~~

The `env` command constructs the appropriate environment to launch the child program. It does not modify the interactive shell that invoked `env`. In Bash, prefixing variable assignments before a **builtin/function** follows special scoping rules and can differ across shells/POSIX mode; when studying process inheritance, use an **external command** or `bash -c` to observe behavior clearly.

### 7.1. When You Need to Remove a Variable from a Child's Environment

On systems with `env -u`:

~~~bash
export LOG_LEVEL='debug'

env -u LOG_LEVEL bash -c \
  'printf "Child LOG_LEVEL=<%s>\n" "${LOG_LEVEL-<unset>}"'

printf 'Parent LOG_LEVEL=%s\n' "$LOG_LEVEL"
~~~

Expected output shows that the child does not receive `LOG_LEVEL`, while the parent keeps `debug`. The `-u` option is supported by common `env` implementations, though you should not assume every system shares the exact same option set.

For a cleaner environment:

~~~bash
# Constrained example: pass only PATH and APP_MODE to the child.
env -i PATH='/usr/bin:/bin' APP_MODE='test' \
  bash -c 'printf "%s\n" "$APP_MODE"'
~~~

`env -i` discards default inherited variables. This command is just an example in a test setting: the path to `bash`, `PATH`, locale settings, or other essential variables may differ on a real system, causing applications not to work as expected.

## 8. Distinguishing Subshells, Separate Script Runs, and `source`

In Bash, constructs that look like "running another command" share state in different ways.

| Invocation | Process / characteristics | Effect on parent shell variables |
| --- | --- | --- |
| `bash script.sh` | Runs a new Bash in its own process | Receives only passed environment variables; edits in script do not feed back |
| `./script.sh` | Runs script as a program, using interpreter from shebang if applicable | Does not automatically modify caller shell's variables |
| `source script.sh` or `. script.sh` | Executes script contents in the current shell context | Can modify variables, functions, cwd, and options of caller shell |
| `( commands )` | Subshell environment of the current shell | Can see existing shell variables; edits inside subshell do not feed back |
| `{ commands; }` | Command group in the current shell context | Variable edits can persist after the group |
| `exec program ...` | Replaces the running program in the current process; does not spawn a child in the usual sense | Previous shell no longer exists to receive results |

### 8.1. Subshells See Unexported Variables Too

In Bash:

~~~bash
local_only='visible-in-subshell'

(
    printf 'Subshell sees: %s\n' "$local_only"
    local_only='changed-inside-subshell'
)

printf 'Parent still sees: %s\n' "$local_only"
~~~

Expected output:

~~~text
Subshell sees: visible-in-subshell
Parent still sees: visible-in-subshell
~~~

This **does not contradict** the `export` rule. A Bash subshell created from the currently running shell receives a cloned/forked shell state, so it can see unexported variables. However, a **new external program** such as `bash -c` or `python3` receives only the environment variables supplied at execution.

`$(...)` typically runs in a subshell context and does not let assignments inside it alter the parent shell. Pipelines can also run some commands in subshells; Bash has a `lastpipe` option that affects how the final component executes, so do not rely on variable assignments in a pipeline to update the parent shell when portability is required.

### 8.2. `source` Executes in the Same Shell—Use Caution

For example, suppose `settings.sh` contains:

~~~bash
COURSE_MODE='practice'
export COURSE_MODE
~~~

If you invoke:

~~~bash
source ./settings.sh
printf '%s\n' "$COURSE_MODE"
~~~

The variable can be set in the **currently running** Bash, because `source` does not spawn a new child Bash process. This is an intentional way to load shell configuration. Never source untrusted files: the file is executed as code, with the full access rights and ability to alter the state of the current shell.

## 9. PowerShell: Regular Variables and Environment Variables

PowerShell has **PowerShell variables** and **variables in the environment provider**:

~~~powershell
# Variable in the PowerShell context.
$localValue = 'only-this-session'

# Process environment variable.
$env:COURSE_MODE = 'practice'

"PowerShell local value: $localValue"
"Environment value: $env:COURSE_MODE"
~~~

Child programs receive `COURSE_MODE` via the environment block, but **do not automatically receive** the PowerShell variable `$localValue`.

If PowerShell 7 (`pwsh`) is available, try:

~~~powershell
$localValue = 'only-parent'
$env:COURSE_MODE = 'practice'

pwsh -NoProfile -Command 'Write-Output $env:COURSE_MODE'
pwsh -NoProfile -Command 'Write-Output $localValue'
~~~

In the child PowerShell, the first line normally prints `practice`. The second line does not print `only-parent` because `$localValue` is not an environment variable and the child PowerShell does not share internal variables with the parent process. In environments that only have **Windows PowerShell 5.1**, you can run the appropriate `powershell.exe` executable instead of `pwsh`; startup profiles, native command handling, and versions may differ.

Checking the process:

~~~powershell
"Parent PowerShell PID: $PID"
pwsh -NoProfile -Command 'Write-Output "Child PID: $PID"'
~~~

`$PID` is a PowerShell automatic variable. The new process normally has a different PID; changing `$env:COURSE_MODE` in the child does not modify the parent PowerShell's environment.

### 9.1. Notes on Scope and Platforms

- **`$variable`** is a PowerShell variable. Function/script/runspace scopes and **process** scope are not the same.
- **`$env:NAME`** accesses an environment variable of the current PowerShell process via the environment provider.
- On **Windows**, environment variable names are typically treated case-insensitively; on Linux/macOS, names are case-sensitive according to platform rules.
- PowerShell can access `Env:` via `Get-ChildItem Env:`, but listing the entire environment can expose tokens and sensitive configuration on screen or in logs.
- Changing `$env:PATH` in one PowerShell process does not automatically update other PowerShell tabs or already-running child processes.

You can delete an environment variable in the current PowerShell process via the environment provider; keep version differences in mind if assigning `$null` or an empty string, because handling has changed across PowerShell versions. For cross-version scripts, explicitly test *unset* and *empty* behavior on the target runtime.

## 10. `PATH` Follows the Same Inheritance Rules

`PATH` is a critical environment variable for **locating executables by command name**. In Bash, directories are typically separated by colons (`:`). On Windows, the usual separator is a semicolon (`;`).

A Bash example:

~~~bash
printf 'Parent PATH: %s\n' "$PATH"

# Only the child receives the additional PATH via env.
env PATH="$HOME/tools:$PATH" \
  bash -c 'printf "Child PATH: %s\n" "$PATH"'

printf 'Parent PATH after child: %s\n' "$PATH"
~~~

If `HOME` and the `tools` directory match your environment, the child sees PATH with the extra directory; the parent keeps its original PATH. Modifying PATH helps the child find commands in other directories, but **does not install** programs and does not prove that an executable actually exists.

In PowerShell:

~~~powershell
$originalPath = $env:PATH

# Change only in the current PowerShell process.
$env:PATH = "$HOME\tools$([System.IO.Path]::PathSeparator)$env:PATH"

# Check where the command is found.
Get-Command git -ErrorAction SilentlyContinue

# Restore the value for the current process.
$env:PATH = $originalPath
~~~

`[System.IO.Path]::PathSeparator` retrieves the platform-appropriate separator. The `$HOME\tools` path here illustrates PowerShell syntax and should be verified on the OS in use.

Two terminal tabs may use the same profile file or initial environment block and thus have the same PATH, but changing PATH in one tab **does not propagate** to the other. If a CI job, service, IDE, or previously opened terminal cannot find a newly installed command, inspect the environment of **the process launching the job** and how the OS/service manager creates processes.

## 11. Startup Files, Terminal Profiles, and Persistent Configuration

A common source of confusion is **the environment inherited at process creation** versus **configuration read by the shell at startup**.

For example, in Bash:

- **Interactive non-login** Bash typically reads `~/.bashrc`.
- **Interactive login** Bash reads the appropriate profile files such as `/etc/profile` and user profile files in the specified order.
- **Non-interactive** Bash does not simply read `~/.bashrc` like interactive Bash; it has separate mechanisms such as `BASH_ENV` under applicable conditions.

When a new shell starts, startup files can **create or overwrite** variables that the process just inherited from its parent. Therefore, two Bash processes passed the same initial environment may not end up with the same final state if started in different modes.

PowerShell also has profiles such as `$PROFILE` and the ability to run with `-NoProfile`. A terminal profile can specify its own executable, arguments, starting directory, and environment variables.

On Windows, changing variables at the user/machine level via the GUI or a tool like `setx` is meant to affect **processes created in the future**, rather than immediately updating every running program. An already-open terminal application may continue using its old environment block when opening new tabs; exact behavior depends on the launcher and configuration. Do not use `setx` to carelessly append to PATH in scripts without understanding its storage behavior and length limits.

**The right way to verify:** measure directly inside the process receiving the environment, rather than inferring from having edited a config file or GUI dialog.

## 12. The Environment Is Not a Two-Way Data Channel

The components below relate to processes, but are not synonymous with environment variables:

| Mechanism | Primary data flow | When to use |
| --- | --- | --- |
| Environment | Initial values passed by parent/caller at process creation | Runtime config, PATH, execution mode |
| Command-line arguments | Caller passes parameters to a command | Filenames, options, per-invocation arguments |
| stdin | Data stream fed into the process | Content to process, pipeline input |
| stdout | Output stream from the process | Machine-readable output, pipeline chaining |
| stderr | Diagnostic/error stream | Error logging separate from primary data |
| Exit status | Process reports completion outcome | Deciding the script's next step |
| File/database | Data that can outlive the process lifecycle | Config, state, persistent data exchange |
| IPC/socket | Inter-process communication channel | Dynamic state or long-lived interaction |

In Bash, a pipeline:

~~~bash
printf 'one\ntwo\n' | grep 'two'
~~~

passes **bytes via stdout/stdin** between commands; it does not pass environment variable changes from the left-hand command to the right-hand command. In PowerShell, a cmdlet pipeline can pass **objects** within the appropriate process/runspace, while native executables still use their standard process interface. Do not assume that a pipeline implies "sharing an updated environment."

The current directory (`pwd`/`Get-Location`) is also process/shell state; when invoking a child process, the working directory can normally be inherited or explicitly specified, but **it is not a `PWD` environment variable that is reliable in every program**. On Unix-like systems, the kernel manages the working directory; `PWD` is just how the shell represents the logical location.

## 13. Special Cases: `sudo`, SSH, Containers, and CI

The parent–child rule remains the baseline, but launch mechanisms can **filter, add, modify, or rebuild the environment**:

### 13.1. `sudo` and Identity Changes

On Unix-like systems, `sudo` typically enforces a security policy on the environment, such as preserving some variables while dropping others. Having the parent `export` a variable does not prove that a program run under `sudo` will see it. Which variables are preserved or passed depends on `sudoers` policy and host configuration.

Do not blindly pass the entire environment into privileged programs, as you could inadvertently pass `PATH` or sensitive values into an elevated context.

### 13.2. SSH

The command:

~~~bash
ssh learner@server.example.com 'printenv APP_MODE'
~~~

executes on the **remote machine**. An `APP_MODE` variable in the local shell is not sent over SSH by default; forwarding variables may require client (`SendEnv`) and server (`AcceptEnv`) configuration, and can still be altered by the shell/profile on the target machine.

### 13.3. Containers

A container runtime can construct its own environment—for instance, operators specify variables via container configuration or flags like `-e` on some CLIs. Do not assume a container receives all variables from the host shell. Similarly, a variable inside one container process does not automatically update the environment of other processes.

### 13.4. CI, Schedulers, and Service Managers

A CI runner, cron, Windows Task Scheduler, systemd, or an IDE may be **the actual process creator**. A job's environment is usually built from runtime configuration and deployment parameters, not necessarily matching the interactive terminal where a developer tests commands. When debugging `command not found` or a missing `API_URL`, inspect the failing process/job itself.

## 14. Security Considerations When Inheriting Environments

The environment is suitable for many non-secret configurations, but **is not by default a secure secret store**. On some systems, a process's environment can be written to logs, diagnostic reports, process inspection tools, or inadvertently passed to child processes that do not need those values.

Usage guidelines:

1. **Pass only necessary variables** to children, especially when invoking external programs from an environment containing tokens.
2. **Do not print the entire environment** into CI logs or support output without reviewing for secrets.
3. **Do not place untrusted data into command strings for `eval`**; pass it via arguments or stdin as data, quoting pathnames properly.
4. **Do not treat the environment as validated input:** the child must validate types, value ranges, paths, and permissions before use.
5. **Understand the difference between a secret manager, protected files, and environment variables:** choose the method based on platform capabilities, secret lifecycle, and threat model.
6. **Sanitize the environment for subprocesses when appropriate**, without accidentally stripping essential system variables like `PATH`, `HOME`, locale, or runtime settings.

For instance, a program invoking an external tool can use a process-creation API with a custom environment variable list to avoid forwarding all of the parent's secrets. Actual APIs vary across Python, Java, Go, .NET, and operating systems.

## 15. Common Pitfalls and How to Verify

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Shell prints variable, child does not receive it | Variable exists only in shell, not exported | Use `bash -c`/`printenv` to inspect inside the child |
| Tab A sees variable, tab B does not | Tab B is not a child of Bash A | Check the process launching tab B and startup profiles |
| Parent changes variable, running child still sees old value | Child's environment was created earlier | Launch a new child or use a dynamic config channel |
| Script sets variable, caller terminal does not change | Script ran in a separate process | Return data via stdout/file or source a trusted script when truly needed |
| Script run in CI cannot find a command | Runner's PATH differs from interactive terminal | Print PATH safely and check `command -v`/`Get-Command` |
| Bash subshell sees unexported variable | Subshell clones shell state | Distinguish `( ... )` from `bash -c` |
| Command run via `sudo`/SSH does not receive variable | Environment policy at security boundary | Check variable forwarding settings at the launch boundary |
| Child exits with error, but `$?` in parent changed | Another command ran before reading exit code | Capture exit code immediately or use `if command` |
| Two children have different PATHs | Created at different times or under different configs | Inspect PATH inside each child |
| PowerShell does not see `$variable` in new `pwsh` | PowerShell variables do not automatically become environment | Use `$env:VARIABLE` where appropriate |

### Short Diagnostic Workflow

1. Identify **which process** is reading the variable and which process spawned it.
2. Determine whether the value comes from the **environment at process creation** or from a startup script/profile.
3. Inspect the variable directly **inside the child** instead of only checking the parent shell.
4. Compare **launch timing**, identity, PATH, and shell configuration.
5. Check whether there is a boundary such as `sudo`, SSH, a container, CI, or a service manager.
6. Distinguish **environment, stdout, exit codes, arguments, and files** as data channels.

## 16. Hands-On Exercises

### Exercise A — Shell Variables and `export`

In Bash, set `STUDY_TOPIC=environment` without exporting. Run a child Bash to print the variable, then export it and run again.

~~~bash
STUDY_TOPIC='environment'
bash -c 'printf "Child A: %s\n" "${STUDY_TOPIC-<unset>}"'

export STUDY_TOPIC
bash -c 'printf "Child B: %s\n" "$STUDY_TOPIC"'
~~~

**Prediction:** Child A normally does not see the variable; Child B sees `environment`. Explain why `echo "$STUDY_TOPIC"` in the parent cannot verify the inheritance mechanism.

### Exercise B — Process Creation Timing

Set `STUDY_LEVEL=basic` and run a child that delays before printing. After launching the child, change it in the parent to `advanced`. Predict the value in each process and explain using the spawn-time environment copy model.

**Expected:** The already-created child keeps the initial value; the parent holds the new value.

### Exercise C — Child Modifies Variable, Parent Unchanged

~~~bash
export STUDY_STATUS='parent'
bash -c 'export STUDY_STATUS=child; printf "child=%s\n" "$STUDY_STATUS"'
printf 'parent=%s\n' "$STUDY_STATUS"
~~~

**Expected:** Child prints `child`, parent prints `parent`. Propose a way for the child to send data back to the parent without directly altering the parent's environment.

### Exercise D — Subshell vs. New Bash

~~~bash
STUDY_PRIVATE='shell-only'

( printf 'subshell=%s\n' "$STUDY_PRIVATE" )
bash -c 'printf "new bash=%s\n" "${STUDY_PRIVATE-<unset>}"'
~~~

**Expected:** The subshell in parentheses sees the variable; the new Bash does not see the unexported variable. Explain why these are not two contradictory rules.

### Exercise E — PowerShell

In PowerShell 7, create `$studyLocal='private'` and `$env:STUDY_PUBLIC='exported'`. Invoke a new `pwsh -NoProfile` and try reading both.

**Expected:** The new PowerShell receives `STUDY_PUBLIC` via the environment, and does not automatically receive `$studyLocal`. Inspect the PID to confirm it is a different process.

### Exercise F — Debugging PATH in a Script

A tool works normally in an interactive terminal, but CI reports that it cannot be found. Explain how to determine the CI process's PATH and investigate whether the runner/profile provides the right directory containing the executable. Do not assume that adding to PATH in an open tab fixes the CI runner's environment.

## 17. Summary of Core Knowledge

- **A parent spawns a child with an initial environment**; which variables are passed depends on the shell and launch method.
- **`export` in Bash** places a variable into the environment of programs launched subsequently; regular assignment only creates a variable in the current shell.
- **`$env:NAME` in PowerShell** manipulates process environment variables; ordinary PowerShell variables like `$name` are not automatically passed to new processes.
- **Environments do not auto-synchronize:** changes in the parent after the child starts, or changes in the child, do not directly alter the other side.
- **Subshells, `source`, child scripts, and `exec`** are distinct execution mechanisms; understand them before reasoning about state.
- **PATH, new tabs, CI, SSH, `sudo`, and containers** all require verifying which process spawns which and what environment is actually supplied.
- **Arguments, stdout, stderr, pipelines, and exit codes** are information channels distinct from the environment and should be used for their intended purposes.

When automating tasks with Bash or PowerShell, explicitly define which variables are passed to child processes, verify values directly inside the process that consumes them, and handle returned data through clear channels. That approach makes scripts predictable, maintainable, and testable.
