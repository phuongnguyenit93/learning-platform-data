# Why a Child Script Cannot Directly Activate an Environment for the Parent Application

You have an application that opens a terminal, and inside that terminal you run an `activate` script to select a Python environment, add a tool to `PATH`, or set `APP_MODE=dev`. The script reports success, yet the application that launched the terminal still uses the old variables. Or you write a program that runs a shell script containing `export`, waits for the child to exit, inspects the parent program's environment, and finds **nothing changed**.

This is not necessarily a bug in `export`, PowerShell, or the virtual environment. The root cause is **the boundary between processes**: a child process normally receives **its own separate environment** when created. Environment changes inside a child **do not automatically flow backward** to the parent; changes inside one shell also do not update a GUI application that already launched that shell.

Within the **Application Invocation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson analyzes how applications launch shells/scripts, parent–child relationships, `PATH`, environment variables, shell scopes, exit codes, and result-passing protocols. We compare **Bash, CMD, PowerShell, and Python/Node.js applications** to pick the right way to activate environments without relying on false assumptions or risky hacks.

> **Practice boundary:** examples use dummy variable names `DEMO_CHILD_FLAG`, `APP_MODE`, and illustrative paths with no real credentials. Variable-setting commands are meant only for isolated test processes/sessions. Never `source` or dot-source uninspected scripts, and never alter `PATH`, the Registry, or machine profiles just to make a running app pick up a new variable.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe a process's **environment block** and how child processes normally inherit an environment from their launcher at creation time.
- Explain why `export` in a child script does not automatically modify the environment of the parent application or an existing terminal host.
- Distinguish **running a script in a new process**, **running in the current shell**, **subshells**, and **script scope**.
- Understand key cases: Bash `source`/`.`/`bash script.sh`; CMD `call`/`cmd /c`/`setlocal`; PowerShell `&`/dot-sourcing/`Start-Process`.
- Recognize the subtle exception: **a PowerShell script invoked with `&` usually stays inside the same PowerShell process**, so `$env:NAME` can persist even after ordinary script-scoped PowerShell variables vanish.
- Explain why activating Python virtual environments, Conda, SDK managers, or toolchains requires **hooks inside the current shell** when modifying that shell itself.
- Pick reliable ways for the parent application to build the environment before spawning children via Python `subprocess`, Node.js `child_process`, or equivalent APIs.
- Design a **child outputs data → parent validates → parent sets variables** protocol instead of hoping the child will "export upward to the parent".
- Distinguish persistent `User`/`Machine` settings from an already-running process's environment.
- Handle errors, verify `PATH`, protect secrets, and test safely on Bash, CMD, and PowerShell.

## 2. Foundational Model: Every Process Has Its Own Environment

A **process environment** is a set of names and values supplied to a process. APIs and internal storage differ by OS, yet the practical model is:

```text
PARENT APPLICATION                       Parent's environment
PID 1000                                 APP_MODE=prod
  |
  | Spawns child process via launcher/API
  | Passes an environment block/array
  v
CHILD PROCESS                            Child's environment
PID 1010                                 APP_MODE=prod
  |
  | Child sets APP_MODE=dev
  v
CHILD PROCESS                            Child's environment
                                         APP_MODE=dev
                                         |
                                         x Does not write back
                                           to parent's environment

PARENT APPLICATION still holds           APP_MODE=prod
```

Normally, when creating a child process, the OS/runtime prepares the child's **initial environment** from the parent or from an environment mapping **explicitly passed** by the launcher. From then on, the two processes hold **separate state spaces**, not a shared live environment table that syncs automatically.

### 2.1. Direction of Inheritance vs. Direction of Mutation

```text
Parent sets variable BEFORE spawn
               |
               +----> New child can receive the new variable

Child sets variable AFTER spawn
               |
               X----> Parent is not automatically updated

Parent sets variable AFTER child is running
               |
               X----> Existing child is not automatically updated
```

Always distinguish **values at child-creation time** from **later changes**. A child can also be launched with a completely custom environment rather than inheriting verbatim from the parent: spawn APIs typically accept an optional variable list.

### 2.2. The Environment Is Not a System-Wide Global Variable

On Unix, `setenv()`/`export` in a shell alters the environment state **of the current process** for future children it spawns. On Windows, a process's environment block is likewise separate from persistent **User/Machine environment variables**.

Therefore:

- `export APP_MODE=dev` does not broadcast an "update event" to every running app.
- `$env:APP_MODE = 'dev'` in PowerShell does not modify the process environment of the GUI app that opened the terminal.
- `set APP_MODE=dev` in CMD does not change the environment of another CMD window.
- A script editing User/Machine registry entries does not guarantee running processes immediately patch their environment blocks.

### 2.3. Parent–Child Process Links Are Real, Not Determined by File Extensions

A script might **not create a new process** if the shell executes it inside the current process. Conversely, the exact same script file invoked via `bash file.sh`, `cmd /c file.cmd`, or `pwsh -File file.ps1` runs inside a **new process**.

To answer "does the variable persist after the script runs?", ask **where does the script execute?**, not just "is it a `.sh`, `.bat`, or `.ps1` file?".

## 3. Distinguishing Process, Shell Scope, and Language Scope

The word **scope** covers several different mechanisms:

| Concept | Boundary | Example | Typically Affects |
| --- | --- | --- | --- |
| **Process** | One OS process | App A and child B have different PIDs | OS/runtime-managed environment |
| **Shell session** | One running shell | Interactive Bash, CMD, PowerShell | Shell variables, functions, builtins, current directory |
| **Subshell environment** | Child/branched shell environment | Bash `(...)`, `bash -c` | Changes do not flow back to parent shell |
| **Script scope** | Language variable scope | PowerShell script invoked with `&` | Script variables/functions per scope rules |
| **User/Machine settings** | Persistent config outside processes | Windows Registry or shell profiles | Loaded or inherited by new processes |
| **GUI application** | One running process | IDE, terminal emulator | Holds its own environment and child-launch policy |

**Crucial insight:** a *script scope* **is not necessarily a different process**. In PowerShell, a script invoked with `& .\script.ps1` usually gets its own script scope yet runs inside **the same PowerShell process**. Hence `$env:*` can remain in effect in that process after the script scope ends; that does not contradict the rule "child processes do not modify their parent".

### 3.1. Why Does `export` Sometimes Appear to Affect the "Parent"?

Suppose you run:

```bash
source ./activate.sh
```

`source` tells **the current shell** to read and execute the script's contents. When the script sets variables, it is not an independent child process pushing variables upward to a parent: **the current shell itself is setting the variables**.

On Windows, batch files can run inside the same CMD process; PowerShell has its own rules. Check the specifics of each shell rather than applying one rule across all platforms.

## 4. Visualizing with an Isolated Process Experiment

Where Bash is permitted, you can test **without creating files** or mutating the parent shell:

```bash
unset DEMO_CHILD_FLAG
printf 'Parent before: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"

bash -c 'export DEMO_CHILD_FLAG=child; printf "Child: <%s>\n" "$DEMO_CHILD_FLAG"'

printf 'Parent after: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
```

Expected output:

```text
Parent before: <UNSET>
Child: <child>
Parent after: <UNSET>
```

Because `bash -c` spawns a **child Bash process**, `export` modifies only that child Bash's environment and any children it subsequently spawns.

**Note:** the initial `unset` modifies the dummy variable in the shell being tested; to avoid touching any variable in your current session, wrap the snippet in an **isolated subshell** `(...)` or a scratch terminal. Never test using variable names holding real credentials.

### 4.1. `export` Did Not Fail

`export DEMO_CHILD_FLAG=child` inside the child succeeded. Checking the variable **inside the child** confirms the change. Simply, **the parent process never receives an "update environment" message** from the child.

### 4.2. Exit Codes Do Not Carry New Environments Either

A child can return **exit status** `0` on success. Exit status is only an **outcome signal**, not a transport for an environment map. The caller needs a different protocol to receive configuration.

## 5. Bash: Running a New Script vs. `source`

Bash has two groups of operations to distinguish:

| Invocation | Where Script Runs | Modifies Caller Shell Variables? | Modifies Caller Environment? |
| --- | --- | --- | --- |
| `bash script.sh` | New Bash process | No | No |
| `./script.sh` | New program/script process via OS with appropriate interpreter | No | No |
| `bash -c '...'` | New Bash process | No | No |
| `( commands )` | Subshell environment | No | No |
| `source ./script.sh` | **Current Bash** | Yes, potentially | Yes, potentially |
| `. ./script.sh` | **Current shell** | Yes, potentially | Yes, potentially |
| `{ commands; }` | Command group in current shell (ordinary case) | Yes, potentially | Yes, potentially |

`source` is the common Bash name; **`.`** is the dot command supported by many POSIX shells. The shell executes whatever is in the script, so **sourcing a file runs code inside the current shell**, not a harmless config-file read.

### 5.1. Running via `bash -c` Does Not Modify the Caller

```bash
# Only the child command sets the variable; creates no files:
bash -c 'export DEMO_CHILD_FLAG=child'

# The calling shell is not updated automatically:
printf 'Caller value: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
```

If the caller already had that variable set, its value **stays unchanged**. To avoid mistaking prior values for child effects, pick a fresh dummy variable name or compare snapshots before and after.

### 5.2. Running via `source` Can Modify the Current Shell

Suppose a trusted file has hypothetical content:

```bash
# Contents of configure-env.sh — no need to create a file while reading:
export APP_MODE='development'
export APP_ROOT='/opt/example-app'
```

When the caller **intentionally** runs:

```bash
# ONLY use after inspecting the script contents:
. ./configure-env.sh

printf '%s\n' "$APP_MODE"
```

the current shell executes the `export` statements. Variables are set **inside the shell process itself**, so children spawned **afterward** can inherit them.

Conversely, running `bash ./configure-env.sh` lets the **child Bash** set its variables and exit; the calling shell does not receive those two variables.

### 5.3. `export` Differs from an Unexported Shell Variable

```bash
SHELL_ONLY='local'
export CHILD_VISIBLE='yes'

bash -c 'printf "SHELL_ONLY=<%s>\n" "${SHELL_ONLY-UNSET}"; printf "CHILD_VISIBLE=<%s>\n" "${CHILD_VISIBLE-UNSET}"'
```

Output inside the child is typically `SHELL_ONLY=<UNSET>` and `CHILD_VISIBLE=<yes>`. Both variables exist in the parent shell, yet **only exported variables** appear in the environment passed to children.

Do not confuse `source` setting a **shell variable** with an arbitrary native application being able to read it: native children normally require variables to be **exported**.

### 5.4. `source` Cannot Update the Application That Opened the Terminal

Given the process tree:

```text
IDE process
   └─ Terminal shell process
         └─ Source script (executes inside shell)
```

The script is sourced into the **terminal shell**, not the IDE process. The IDE keeps its old environment. **New terminals** opened later by the IDE inherit the IDE's (old) environment, not the environment of the earlier terminal shell that ran `source`.

### 5.5. Other Environment Isolation Constructs in Bash

```bash
# Subshell: changes do not flow back to the parent shell.
(
    export DEMO_CHILD_FLAG=inside
    printf 'Subshell: %s\n' "$DEMO_CHILD_FLAG"
)

# Command substitution also runs in a subshell environment.
captured=$(DEMO_CHILD_FLAG=inside; printf '%s' "$DEMO_CHILD_FLAG")
printf 'Captured text: %s\n' "$captured"
```

Here the caller receives **output text** via `captured`, not synchronized environment variables. In Bash pipelines, stages also usually run in subshell environments, with exceptions depending on shell and options such as `lastpipe`; **never put changes meant for the parent shell inside a pipeline and rely on incidental behavior**.

### 5.6. `exec` Replaces the Process, Never "Pushes Up to the Parent"

In a shell:

```bash
# STRUCTURAL ILLUSTRATION; running exec replaces the current shell:
export APP_MODE=dev
exec some-program
```

`exec` normally **replaces the shell's program image** with `some-program` inside the same process (on success). The replacement program receives the environment prepared by the shell. Yet **the application that launched that shell** keeps its own environment unchanged, and the original shell no longer exists to return to after `exec` succeeds.

This is a valid launcher-script pattern, not a way to activate an environment for a parent process.

## 6. `cd`, Aliases, Functions, and `PATH`: Similar Boundaries

Many shell configuration commands **are not even environment variables**:

| Operation | State Modified | Does Child Auto-Modify Caller? |
| --- | --- | --- |
| `export PATH=...` | Shell process environment | No |
| `cd /some/dir` | Shell current working directory | No |
| `alias ll=...` | Shell alias table | No |
| `function f() {...}` | Shell function table/scope | No by default |
| `umask 077` | Process file creation mask | No |
| `ulimit ...` | Process-related resource limits | No |

A child script can alter its own `cwd`, `PATH`, aliases, functions, or `umask`, then exit. **The caller does not inherit those back.**

### 6.1. Why Must `cd` Run in the Current Shell?

```bash
bash -c 'cd /; pwd'
pwd
```

The first command changes the **child's** `cwd`, so `pwd` inside the child prints `/`. The subsequent `pwd` in the calling shell still prints the caller's unchanged current directory.

This exact reason is why **shell navigation tools** require a shell function/hook or print a directory for the parent to run `cd` after the child returns.

### 6.2. Caution with `PATH`

```bash
(
    export PATH="/opt/example-app/bin:$PATH"
    command -v example-tool || :
)

# PATH outside the parentheses does not change.
```

The path here is illustrative only. A child's `PATH` governs executable lookup **inside that process**. Never prepend untrusted directories or the current working directory to `PATH`, especially when running with elevated privileges; that can cause the app to invoke **the wrong executable**.

## 7. Applications Spawning Children: Prepare the Environment on the Caller Side

When a Python, Node.js, IDE, or service application needs to run a tool under a specific environment, the direct and reliable model is **having the parent app construct the environment to pass to the child**:

```text
Application A
   |
   | Builds expected environment:
   | APP_MODE=dev
   | APP_ROOT=/some/approved/path
   | PATH=<verified tool paths>
   |
   v
spawn child with this environment
   |
   v
Child executes work using supplied env

Application A keeps its own env,
unless A's own code explicitly modifies it.
```

### 7.1. Launch Time Is When the Environment Is Supplied

The decisive factor is not the script's filename, but **the launch API**. On Unix-like OSes, functions like `execve()`/`posix_spawn()` accept an environment array or inherit from the caller depending on API variant. On Windows, `CreateProcess` accepts a dedicated environment block or inherits when none is provided.

**Never rely on a developer's global environment** when an application requires deterministic configuration: put config into the launcher/host/service via supported mechanisms.

### 7.2. When Should a Running Application Modify Its Own Environment?

If **application A's own code** calls an API to mutate process A's environment, children spawned **afterward** can receive the new variables. That differs completely from expecting an independent child to modify A. Moreover, mutating a multithreaded process's environment can cause concurrency issues or be ignored by libraries that already cached settings.

In multithreaded apps or services, prefer **passing a dedicated environment per child** rather than toggling process-wide variables between concurrent spawns.

## 8. Python `subprocess`: `env=` Is Controlled by the Caller

Python offers `subprocess.run()`, `Popen()`, and related APIs to launch child processes. The `env=` parameter lets the app **pass an explicit environment to the child**, instead of hoping the child modifies the parent.

### 8.1. Example Running Only One Python Child, Creating No Files

```python
import os
import subprocess
import sys

name = "DEMO_CHILD_FLAG_TRAINING"

# Copy parent's environment into a separate mapping.
child_env = os.environ.copy()
child_env[name] = "child-value"

# Child prints the exact variable supplied by parent at spawn time.
program = "import os; print(os.environ.get('DEMO_CHILD_FLAG_TRAINING'))"
result = subprocess.run(
    [sys.executable, "-c", program],
    env=child_env,
    text=True,
    capture_output=True,
    check=True,
)

print("Child stdout:", result.stdout.strip())
print("Parent value:", os.environ.get(name, "UNSET"))
```

When the initial environment **lacks** `DEMO_CHILD_FLAG_TRAINING`, expected output is:

```text
Child stdout: child-value
Parent value: UNSET
```

The parent app **modifies only the `child_env` copy**, leaving its own `os.environ` untouched. If the variable already existed beforehand, the parent line prints **its existing value**, not necessarily `UNSET`.

### 8.2. A Python Child Modifying `os.environ` Also Does Not Push Back to the Parent

If the app calls:

```python
import subprocess
import sys

child_code = (
    "import os; "
    "os.environ['DEMO_CHILD_FLAG_TRAINING'] = 'from-child'; "
    "print(os.environ['DEMO_CHILD_FLAG_TRAINING'])"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    text=True,
    capture_output=True,
    check=True,
)
print("Child:", result.stdout.strip())
```

Seeing the child print `from-child` proves **it set the variable inside its own process**. Nothing here updates `os.environ` in the Python parent.

### 8.3. Do Not Pass the Entire Environment Unnecessarily

`os.environ.copy()` is convenient, yet it can carry **tokens, credentials, proxy URLs, debug flags, or dangerous loader settings**. For stricter isolation, build a minimal environment **allowlist** of what the child genuinely needs while keeping baseline variables required by the runtime.

Conversely, passing too sparse a mapping can stop the child from **finding executables, encoding/locale, temp dirs, or certificates**. Base your allowlist on actual requirements and test on the target OS.

### 8.4. Avoid `shell=True` When Simply Running a Program

```python
subprocess.run(
    [sys.executable, "--version"],
    check=True,
)
```

An argument list separates **the executable** from **arguments** without assembling a shell command string. With untrusted inputs, concatenating a shell command string and setting `shell=True` risks **command injection**. Setting a custom environment via `env=` does not fix quoting/injection bugs in the command itself.

### 8.5. Environment and Working Directory Are Two Distinct Parameters

Python `subprocess.run(..., env=..., cwd=...)` lets you **specify environment** and **working directory** independently for the child. Setting `cwd` does not alter `PATH`, and setting `PATH` does not alter `cwd`.

If the child needs to operate inside a specific directory, supply the verified directory explicitly rather than relying on an earlier child having run `cd`.

## 9. Node.js `child_process`: `env` in Options

Node.js provides `spawn`, `execFile`, `spawnSync`, and similar APIs. Passing `env` in options **defines the child's environment**:

```javascript
const { spawnSync } = require("node:child_process");

const name = "DEMO_CHILD_FLAG_TRAINING";
const childEnv = {
  ...process.env,
  [name]: "child-value",
};

const script = "process.stdout.write(process.env.DEMO_CHILD_FLAG_TRAINING)";
const result = spawnSync(process.execPath, ["-e", script], {
  env: childEnv,
  encoding: "utf8",
});

if (result.error) throw result.error;
if (result.status !== 0) {
  throw new Error("Child exited with status " + result.status);
}

console.log("Child stdout:", result.stdout);
console.log("Parent value:", process.env[name] ?? "UNSET");
```

The value `child-value` exists only in **the environment Node supplied to the child**; `childEnv` is a separate object and does not modify `process.env[name]` in the parent process. This snippet uses no network and creates no files.

### 9.1. `spawn` Does Not Mean "Run Inside the Node Parent"

```text
Node process A
   |
   | spawn(executable, arguments, { env: childEnv })
   v
Node/native process B
   |
   | B may mutate its own process.env / native environment
   v
A's environment does not change automatically
```

B's `stdout`, `stderr`, exit code, and signal reach Node A over **data/control channels**, not through an invisible environment patch on the parent.

### 9.2. `execFile`, `spawn`, and `exec` Are Not Equivalent

- `spawn`/`execFile` normally pass executable and arguments **separately** without a shell by default.
- `exec` executes a command via a shell; concatenating untrusted input risks **shell injection**.
- `spawnSync` blocks the event loop while the child runs, suitable only for tiny demos or contexts that explicitly allow it.
- When the child is a script, the launcher may need to pick **the right interpreter** or executable per platform.

Never try to solve environment issues by changing calls to `exec("source ...")`: aside from injection risk, `source` inside a shell process **spawned by `exec`** cannot modify the Node parent's environment anyway.

### 9.3. Target the Real Application's Environment

If Node runs inside a service and someone opens a Bash terminal and types `export`, the **already-running** Node service does not update automatically. Set variables at the **service/runner launcher** or pass per-child `env` inside Node code—that is the actual boundary to fix.

## 10. CMD and Batch: `call` Differs from `cmd /c`

On Windows, `cmd.exe` has **internal commands** such as `set`, `call`, `setlocal`, and `endlocal`. How a batch file is invoked matters more than its `.bat` or `.cmd` extension.

### 10.1. `cmd /c` Starts a New Command Prompt Process

In an open CMD session, for example:

```bat
rem Child cmd.exe sets and prints its own variable:
cmd /d /c "set DEMO_CHILD_FLAG_TRAINING=child& set DEMO_CHILD_FLAG_TRAINING"

rem Caller keeps its original value:
set DEMO_CHILD_FLAG_TRAINING
```

The trailing `set NAME` makes **the child print its own state**. The parent CMD does not receive changes from the child once `cmd /c` exits. Running `set NAME` in the caller when unset may report the variable is not defined; that does not mean the child's operation failed. Never rely solely on `echo %NAME%` inside compound command strings to check: CMD has **parse-time variable expansion rules**, so `%NAME%` can expand before `set` executes.

### 10.2. `call child.cmd` Can Execute Within the Same CMD Process

Suppose `child.cmd` contains:

```bat
@echo off
set "APP_MODE=development"
```

From a **calling batch script**:

```bat
@echo off
call child.cmd
echo APP_MODE=%APP_MODE%
```

`call` returns control to the caller batch after `child.cmd` completes. Because both batch files normally run inside **the same CMD process environment**, a variable `set` in `child.cmd` **can remain active** in the caller unless `setlocal` or another reset is used.

In batch files, invoking another batch file **without `call`** transfers execution to the other batch file and does not return to subsequent lines of the caller the way `call` does. That is **CMD control flow**, not environment synchronization between two OS processes.

### 10.3. `setlocal` Scopes Changes Inside a Batch File

```bat
@echo off
setlocal
set "APP_MODE=development"
echo Inside=%APP_MODE%
endlocal
rem Outside, APP_MODE reverts to its state before setlocal
```

`setlocal` snapshots the environment and confines edits **locally within the batch**; `endlocal` restores the prior state. Many batch scripts wrap themselves in `setlocal` by default to avoid polluting callers, so **`call` does not guarantee variables persist** when the batch intentionally localizes changes.

When a batch finishes, open `setlocal` scopes are normally ended automatically; do not treat "invoking via `call`" as a way to bypass intentional localization.

### 10.4. `%VAR%` Expands at Parse Time

In CMD:

```bat
(
    set "APP_MODE=development"
    echo APP_MODE=%APP_MODE%
)
```

`%APP_MODE%` can expand when **the whole parenthesized block is parsed**, before `set` inside runs. Thus the output may show the old value, misleading learners into thinking `set` did not run.

Solutions involve **delayed expansion** (`!VAR!`) when properly enabled, though note `!` in data is then treated specially. Never enable delayed expansion carelessly on data containing `!` or untrusted input.

### 10.5. `setx` Does Not Update an Already-Running Parent Process

`setx` on Windows writes **persistent** environment variables to the corresponding scope rather than updating open CMD windows or running GUI apps. Contrast it with `set`:

```text
set NAME=value       → Current CMD process environment
setx NAME value      → Writes persistent setting for future sessions
```

Never run `setx PATH "%PATH%;..."` as a safe way to activate an environment: it can write a **merged Process PATH** back into persistent storage, causing duplicates, mixing, wrong ordering, and truncation risks. Editing User/Machine envs requires approval, scope snapshots, and verifying how new processes are launched.

## 11. PowerShell: Distinguishing `&`, Dot-Sourcing, and New Processes

In PowerShell, `&` is the **call operator**. It **does not always spawn a new OS process**.

| Invocation | Process | Language Scope | Effects That Can Persist in PowerShell Caller |
| --- | --- | --- | --- |
| `& { ... }` | Current PowerShell process | Child scope of script block | `$env:NAME` can persist; local PowerShell vars normally do not |
| `& .\script.ps1` | Current PowerShell process in normal call | **Script scope** | `$env:NAME` can persist; local variables/functions stay out of caller |
| `. .\script.ps1` | Current PowerShell process | **Caller's scope** | PowerShell variables, functions, and `$env:NAME` can persist |
| `powershell.exe -File script.ps1` | **New Windows PowerShell process** | That process's scope | Does not auto-update caller |
| `pwsh -File script.ps1` | **New PowerShell process** | That process's scope | Does not auto-update caller |
| `Start-Process ...` | New process on success | Not caller's script scope | Does not auto-update caller |

**This is the easiest point to get wrong in this lesson:** "a `.ps1` script invoked with `&`" **differs from** "a script executed in a child `powershell.exe`/`pwsh.exe`". Because `$env:*` is the **process environment**, changes made by a `.ps1` in the same process persist after its script scope ends.

### 11.1. Testing `&` with a Script Block Without Creating Files

Run in a **scratch PowerShell session**:

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'DEMO_CHILD_FLAG_TRAINING', 'Process'
)

try {
    & {
        $localVariable = 'script-scope-only'
        $env:DEMO_CHILD_FLAG_TRAINING = 'same-process'
    }

    'Env after &: ' + $env:DEMO_CHILD_FLAG_TRAINING
    'Local var visible: ' + [bool](
        Get-Variable -Name localVariable -ErrorAction SilentlyContinue
    )
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_CHILD_FLAG_TRAINING', $original, 'Process'
    )
}
```

Typical output:

```text
Env after &: same-process
Local var visible: False
```

The script block creates a **new scope**, so `$localVariable` is absent in the caller. Yet `$env:*` edits the **same process's** environment, so the caller sees the new value. `finally` restores the dummy Process variable afterward.

### 11.2. Dot-Sourcing Affects Both PowerShell Variables and Functions

Suppose a trusted file `setup.ps1` contains:

```powershell
$ProjectName = 'DemoProject'
function Get-ProjectName { $ProjectName }
$env:APP_MODE = 'development'
```

If invoked with:

```powershell
# ONLY run with trusted scripts:
. .\setup.ps1
```

PowerShell runs the file in **the current scope**, so variables and functions persist in the caller alongside environment variables. If invoked with:

```powershell
& .\setup.ps1
```

`$ProjectName` and `Get-ProjectName` defined in ordinary script scope **do not persist in the caller**, whereas `$env:APP_MODE` can persist because it remains inside the same process.

**Never dot-source downloaded or unreviewed scripts.** Dot-sourcing executes code inside the caller's trusted scope; the file can alter functions, aliases, variables, working directory, `PATH`, and more.

### 11.3. Running `powershell.exe` from PowerShell Spawns a Separate Child Process

```powershell
# Creates no files, leaves caller variables unchanged:
& powershell.exe -NoProfile -Command `
    '$env:DEMO_CHILD_FLAG_TRAINING = 42; Write-Output $env:DEMO_CHILD_FLAG_TRAINING'
```

The child prints `42`, yet the calling PowerShell does not see its own variable change. The value `42` avoids **quoting differences when passing nested quotes to native `powershell.exe`** on Windows PowerShell 5.1; environment variables are still stored as text. `powershell.exe` is Windows PowerShell; to launch PowerShell 7+ when installed, the launcher is normally `pwsh`.

To verify the parent, **capture its value before and compare afterward**; if already set in the parent, it retains that prior value rather than becoming empty.

### 11.4. `Start-Process` Also Creates a Process Without Modifying the Caller

```powershell
# EXAMPLE: running this launches a new process.
Start-Process -FilePath 'notepad.exe'
```

`Start-Process` cannot act as an automatic bridge to **update the calling PowerShell's environment**. Moreover, environment parameters on `Start-Process` vary by PowerShell version; to give a child a custom env, inspect official parameters for your runtime or use `.NET ProcessStartInfo.Environment`.

### 11.5. `scope` and `Process` Are Not the Same

A PowerShell script can create a script-scoped variable:

```powershell
$script:state = 'value'
```

or set an environment variable:

```powershell
$env:APP_MODE = 'development'
```

`$script:state` is managed by **language scope**, whereas `$env:APP_MODE` belongs to the **process environment**. When a `.ps1` runs inside the same PowerShell process, those two values have different lifetimes. Never lump them together as "variables in a script".

### 11.6. Reading User/Machine Settings vs. Modifying a Running Process

```powershell
# Read each Windows scope separately:
[Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
[Environment]::GetEnvironmentVariable('APP_MODE', 'User')
[Environment]::GetEnvironmentVariable('APP_MODE', 'Machine')
```

These are read APIs. Writing `User`/`Machine` when authorized updates **persistent sources for future launches**, not the environment block of already-open apps. Even if a program listens for settings-change broadcasts, it must **explicitly react/reload**; the OS does not auto-patch every process.

## 12. Virtual Environments and Toolchains: Why "Activate" Must Run in the Right Shell

Activating a development environment is usually not "starting a VM"; it often simply:

- Sets `VIRTUAL_ENV` or an environment path variable.
- Prepends the environment's executable directory to `PATH`.
- Updates the shell prompt to show the active environment.
- Saves the old `PATH` and defines a `deactivate` shell function.

Those changes are meant to **modify the running shell** and programs that shell launches afterward.

### 12.1. Python `venv` on Bash

Common pattern on Unix-like systems:

```bash
# Assumes a .venv created from a trusted source already exists:
source .venv/bin/activate

python --version
```

`activate` is **sourced** to edit the current shell's `PATH`/prompt. If run as:

```bash
bash -c 'source .venv/bin/activate'
```

activation affects only the **child Bash**, and the outer calling shell never switches into that environment—even if the child prints an activation message.

### 12.2. Python `venv` on PowerShell and CMD

On Windows, `venv` environments provide corresponding activation scripts:

```powershell
# PowerShell: script runs in the same process, modifying $env:PATH per design.
& .\.venv\Scripts\Activate.ps1
```

```bat
rem CMD: batch activation runs in the current CMD session when called properly.
call .venv\Scripts\activate.bat
```

In PowerShell, `$env:PATH` persists after `& .\Activate.ps1` because the script **runs in the same PowerShell process**. You do not have to think every `.ps1` must be dot-sourced for `$env:*` changes to stick. In CMD, `call` returns control to the caller batch and activation updates the **same CMD process's** environment.

A venv may lack these scripts if created on a different OS or relocated/copied; never assume fixed filenames blindly across platforms.

### 12.3. Using the Right Interpreter Directly Without Activating

On Unix-like systems:

```bash
# Illustrating executable use if an environment already exists:
.venv/bin/python -m pip --version
```

On Windows:

```powershell
# Illustrating executable use if an environment already exists:
& .\.venv\Scripts\python.exe -m pip --version
```

Many Python tasks can invoke the interpreter **inside the venv** directly without altering shell `PATH` or prompt. This is often simpler and far more reproducible in CI/IDEs. Still, if child tools depend on variables set by an activation script, inspect the toolchain's contract rather than claiming activation is never needed.

### 12.4. Conda/SDK Managers and Shell Hooks

Tools like Conda, `nvm`, SDK managers, and version managers use **shell hooks/functions** to alter `PATH`, aliases, and shell state. Because a native executable running as a child cannot directly alter the parent shell, these tools typically:

- Require installing reviewed **shell integration**.
- Emit shell configuration snippets for the **caller to evaluate intentionally**.
- Use shell functions to mutate the environment directly.
- Provide a subcommand like `run` to execute **one app inside the environment** without changing the current shell.

**Warning:** running `eval "$(some-tool ...)"` executes tool-emitted code inside your current shell. Use it only when the tool/hook, provenance, and version are trusted and controlled; never `eval` output from unverified endpoints or documentation.

### 12.5. `.env` Files Are Not Automatic OS Environment Variables

A `.env` file like:

```text
APP_MODE=development
APP_PORT=8000
```

is merely **configuration data on disk**. The OS does not read it automatically to patch processes. A framework, dotenv library, shell tool, or application launcher must **explicitly parse and pass those values into the target process**.

Never treat `.env` as a **safe shell script to `source` by default**: it may use non-Bash syntax, tricky quotes, unintended expansions, or untrusted content. Never commit secret `.env` files to public repositories.

## 13. GUIs, IDEs, and Integrated Terminals: Who Is Actually the Parent?

An application opening a terminal **does not mean** the terminal controls the application's environment:

```text
Desktop/session launcher (env A)
       |
       +-- IDE / GUI app (env A)
               |
               +-- Terminal shell (env A at spawn)
                       |
                       | source ./activate.sh
                       | env becomes B
                       |
                       +-- Build command (env B)
               |
               +-- A new terminal (likely env A again)
               |
               +-- Background language server (likely env A)
```

The running IDE is the **parent/launcher** of the terminal shell or a branch in the process tree. The terminal shell cannot use `source` to patch the running IDE's environment block. If the IDE later launches a language server, it can pass **env A**, not env B from an earlier terminal tab.

### 13.1. Why Does "Opening a New Terminal" Lose Activation?

A new terminal is typically created by the **running terminal emulator/IDE**, not by cloning all state from an old terminal tab. The new shell reads startup files, venv auto-activation, or configs, yet **does not automatically inherit shell variables/functions from the previous tab**.

On Windows, desktop launchers, Explorer, and IDEs can hold separate environment snapshots. Updating User/Machine variables after an IDE started does not guarantee children launched later by the IDE see the new values.

### 13.2. Valid Ways to Give an Application the Right Environment

1. **Launch the application from a pre-configured shell**, if the app supports that launch mode and actually starts a new process:

   ```bash
   # PATTERN: tool runs only if installed and permitted.
   export APP_MODE=development
   some-application
   ```

   An app spawned **after** the shell sets the variable inherits that environment.

2. **Configure the application's launcher** through supported mechanisms: run/debug configs, task definitions, service managers, container manifests, or job runner env settings.
3. **Update the parent app's code** to pass the proper environment to the spawn API.
4. **Restart the right app/launcher** after updating persistent sources if required by the platform/app.

Never use process memory manipulation, reckless Registry edits, or privilege escalation just to "force" an environment into an already-running app.

### 13.3. IDE Processes and Terminal Processes May Not Have a Simple Direct Parent–Child Link

An IDE can use **helper processes, terminal servers, pty hosts, or process managers**. The tree diagram above is logical; real PID trees can span several layers. Diagnostics aim to find **which component actually spawns the target process** and how it builds its environment.

Never assume "because the terminal tab is a child of the IDE, every plugin is a child of the terminal tab". Each plugin/task can be spawned by the IDE or a separate helper.

### 13.4. Do Not Extrapolate from `$PATH` Inside a Terminal

Running in a terminal:

```bash
printf '%s\n' "$PATH"
```

shows only **that shell's** `PATH`. If a language server, debugger, formatter, or extension is spawned separately by the IDE, it may use a different `PATH`. Inspect the **run configuration/actual process**, instead of editing global `PATH` to mask launcher boundaries.

## 14. Services, CI, and Containers: Fix at the Workload Launch Point

In automation, each layer can maintain its own environment:

```text
CI Controller
   |
   +-- Runner agent
          |
          +-- Job shell
          |      +-- Setup script
          |      +-- Build script
          |
          +-- Container runtime
                 +-- Container process
                         +-- Test process
```

A setup script running as a runner child **cannot modify the runner's environment**. If two CI steps run in **two separate shell processes**, `export` in step A does not persist into step B.

### 14.1. CI Steps Do Not Always Share a Shell

Example of **two job steps**:

```text
Step A:
  export TOOL_HOME=/opt/tool

Step B:
  tool --version
```

This works only if the CI engine provides an env-sharing mechanism across steps. Many CI systems spawn **a new shell per step**, so process variables in Step A vanish when Step A ends.

Use the CI platform's **official output/environment propagation mechanism**, or set variables in the **job/step** configuration. Never manually mimic an internal CI env-file path without reading that provider's docs; syntax varies across providers.

### 14.2. `systemd` Services

On Linux systems using `systemd`, a service unit may configure:

```ini
[Service]
Environment=APP_MODE=development
```

or controlled environment files per `systemd` docs. This snippet is **a format example only**, not a prompt to edit real units.

Running `export` in a personal terminal does not modify a `systemd`-managed service's environment. Editing units requires admin privileges, proper reload/restart procedures, and avoiding plaintext credentials inside unit files.

### 14.3. Docker: Container Env Is Supplied at Creation Time

```bash
# EXAMPLE CREATING A CONTAINER IF EXECUTED:
docker run --env APP_MODE=development example-image:tag
```

Variables are passed to container processes per runtime mechanics. Yet a script running **inside a container** cannot alter variables of the Docker daemon, host shell, or host GUI apps.

`docker exec` spawns a new process inside a running container without patching the main container process's environment. If a workload needs new env vars, use approved config/redeploy/recreate workflows.

### 14.4. Windows Services and Scheduled Tasks

These can run under a **service account** or identity different from the developer's login. Setting a developer's User environment variable does not deliver it to the service even on the same machine.

Configure variables on the **service/Task Scheduler/application launcher** via official mechanisms. Never expect an interactive user's PowerShell profile to be loaded by a service.

### 14.5. Launch Order Matters

A rule applicable to Bash, CMD, PowerShell, and services alike:

```text
Configure env in host or parent
            |
            v
Launch process that needs the variable
            |
            v
Process reads variable / loads config
```

If set after the workload started, the app may need a **reload** or **restart** per contract. Some programs read environment variables once at startup and cache config; even calling `setenv` in-process does not necessarily refresh already-initialized subsystems.

## 15. Need a Child to "Return" an Environment? Use a Data Protocol and Update in the Parent

If a child script computes **configuration values** for the parent application, treat it as a **data producer**:

```text
Parent app
   |
   +--> Child computes configuration
           |
           +--> stdout / JSON / IPC / controlled temp file
   |
   +<-- Parent receives data
   |
   +--> Parent validates
   |
   +--> Parent explicitly updates its own env
   |
   +--> Parent spawns subsequent workload
```

**Decisive rule:** the update step must execute in **parent code (or the parent shell's scope)**. Children neither need nor should be given arbitrary power to mutate another process's environment.

### 15.1. Bash: Capture Output and Assign in the Current Shell

```bash
# bash -c only prints an illustrative value; creates no files.
if mode=$(bash -c 'printf development'); then
    case "$mode" in
        development|production)
            export APP_MODE="$mode"
            printf 'Caller set APP_MODE to an approved value\n'
            ;;
        *)
            printf 'Unexpected mode from child\n' >&2
            ;;
    esac
else
    printf 'Child failed\n' >&2
fi
```

This snippet **modifies `APP_MODE` in the current shell if run**, so test only with dummy variables in a scratch shell—better yet, wrap in `(...)` to keep your real shell untouched.

The value is captured via **command substitution**. It is text data, not automatic environment synchronization. The caller validates against an **allowlist** before running `export`.

### 15.2. Never `eval` Unvalidated Output Directly

Risky pattern:

```bash
# ANTI-PATTERN — never use with untrusted sources:
eval "$(untrusted-child)"
```

`eval` turns the child's `stdout` into **shell code inside the caller**. If output contains command substitutions, redirections, or dangerous commands, the caller executes them with its own privileges.

Even when the "expected format" is `KEY=value`, you would still have to validate variable names, values, newlines, control characters, and target usage. Prefer **JSON/structured output parsed by a trusted API**, schema/allowlist checks, and updating variables via parent APIs instead of dynamically evaluating shell code.

### 15.3. Output and Exit Code Are Two Separate Channels

A child can produce:

```text
stdout: {"mode":"development"}
stderr: Warning: using fallback
exit:   0
```

The parent must **read the output**, check success/failure status, and verify validity. A child returning status `0` with schema-invalid `stdout` **must not be treated** as supplying valid configuration.

In Bash, `mode=$(tool)` captures the call's exit status provided no subsequent command overwrites it. In PowerShell/Python/Node.js, handle exit code and output separately and explicitly.

### 15.4. PowerShell: Child Prints Value, Caller Sets `$env:`

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'DEMO_CHILD_FLAG_TRAINING', 'Process'
)

try {
    $value = & powershell.exe -NoProfile -Command `
        'Write-Output development'
    $exitStatus = $LASTEXITCODE

    if ($exitStatus -ne 0) {
        throw "Child exited with code $exitStatus"
    }
    if (@('development', 'production') -cnotcontains $value) {
        throw 'Child returned an invalid mode'
    }

    # The caller itself updates its own Process environment:
    $env:DEMO_CHILD_FLAG_TRAINING = $value
    'Caller set its own environment variable'
}
finally {
    [Environment]::SetEnvironmentVariable(
        'DEMO_CHILD_FLAG_TRAINING', $original, 'Process'
    )
}
```

This example targets Windows PowerShell called from a scratch PowerShell session with `powershell.exe` on `PATH`. `-NoProfile` reduces startup dependencies; it **does not** prove every child process is safe. When run, the parent receives the value, checks the exit code, accepts only allowlisted values, and updates its own variable.

### 15.5. Python/Node.js: Parse Structured Results

In real applications, a child can return a bounded JSON object:

```json
{
  "version": 1,
  "environment": {
    "APP_MODE": "development",
    "TOOL_HOME": "/opt/example-tool"
  }
}
```

The parent must validate **schema, variable count, key allowlist, types, lengths, paths, encoding, allowed values, and child provenance**, then choose to:

- Update the parent's own environment only if truly needed.
- Pass those variables only to **subsequent children** without mutating process-wide state.
- Persist config via a controlled API if persistence is needed.

**Never blindly apply arbitrary JSON keys to the environment**: variables like `PATH`, `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, or loader/runtime flags alter code execution and require dedicated policy.

### 15.6. IPC and Config Files Are Other Options

For ongoing parent–child exchange, use:

- Pipe/`stdout` with a defined protocol.
- Sockets, named pipes, or application-supported IPC channels.
- Configuration files written **securely** with controlled permissions, formats, and explicit reloads.
- Managed databases, service APIs, or message buses.

**None of these make the OS automatically update the parent's environment block.** The parent must *receive and process the message*, or reload its configuration itself.

## 16. Trust Boundaries and Common Security Pitfalls

Wanting to "activate an environment" can lead to **granting a script permission to modify the user's shell process**. Thus, this is both a process-lifecycle topic and a **code-vs-data trust** issue.

### 16.1. `source`/Dot-Sourcing Executes Code Inside the Caller

```bash
# DO NOT do this with unreviewed files:
source ./unknown-setup.sh
```

Never think of `source` as "loading an environment variable file" like a pure read operation. A sourced file can:

- Delete/write files, make network calls, or change configurations.
- Override `PATH`, aliases, functions, shell options, or trap handlers.
- Change `cd`, `umask`, environment, or exit the shell itself.
- Read secrets currently in the process.
- Spawn child processes inheriting exported secrets.

PowerShell dot-sourcing and CMD `call` must likewise run **only on trusted files**. An unverified `.env` file should never be promoted into a sourced script just for convenience.

### 16.2. `eval "$(child)"` Grants Execution Rights to `stdout`

Printing shell code as an "activation hook" can be an **officially designed mechanism of a trusted tool**. Yet if the source can be influenced by another party, `eval` creates **code injection**. Never `eval` network content, unreviewed plugin output, or config files with overly broad write permissions.

A safer choice for ordinary data is **a non-executable format**: parse it, validate schema and allowlist, and update variables via host APIs.

### 16.3. `PATH` and Loader-Controlling Variables Carry High Risk

Not every environment variable is passive app data. Some directly control **executable, library, module, or hook resolution**:

```text
PATH
PYTHONPATH
NODE_OPTIONS
LD_LIBRARY_PATH
LD_PRELOAD
JAVA_TOOL_OPTIONS
```

Exact effects depend on OS/runtime and security restrictions, yet **never accept arbitrary values from untrusted children**. For `PATH`, prefer verified absolute directories in deliberate order, and avoid putting world-writable or untrusted folders at the front.

### 16.4. The Environment Is Not a Secure Secret Vault

Credentials can leak via **child inheritance, debug logs, privileged process introspection, crash reports, build logs, or container configs**. A program receiving a secret via environment can accidentally forward it to every child if it copies `environ` unfiltered.

Use secret stores, scoped credentials, file descriptors, or secure APIs; never print `env`, `printenv`, `set`, or `Get-ChildItem Env:` verbatim in error reports. For diagnostics, check only **required variable names**, without exposing values.

### 16.5. Mutating Process-Wide Environment in Multithreaded Apps

If multiple threads spawn children concurrently:

```text
Thread A: set APP_MODE=dev
Thread B: spawn worker B
Thread A: restore APP_MODE=prod
```

Worker B can inherit an **unintended** value due to timing. Avoid this by constructing **a separate environment per spawn call** instead of toggling process-global env across threads. Check your runtime's APIs and synchronization model.

### 16.6. OS Permissions Still Apply After Activation

Changing `PATH` or `APP_MODE` grants no extra ACL read/write rights, does not make the process Administrator/root, and bypasses no application controls. If a child needs resource access, resolve **proper identity, ownership, tokens, and permissions** rather than treating environment activation as privilege elevation.

### 16.7. Avoid Persistent Env Edits to Fix One Subprocess

If only one child tool needs a variable, writing **User/Machine** variables widens blast radius across programs and can leak settings into future sessions. Pick the narrowest process/job/child scope, snapshot before any real edits, and verify how launchers load configuration.

## 17. Isolated Practice: Using Only Dummy Variables and Test Processes

The cases below write no files. They verify **changes do not cross process boundaries automatically**. Pick the right shell on your test host; never copy Bash syntax verbatim into CMD or PowerShell.

### 17.1. Bash: Child Inherits at Spawn, Does Not Push Back

```bash
(
    export DEMO_PARENT_FLAG='from-parent'

    bash -c '
        printf "Child inherited: %s\n" "$DEMO_PARENT_FLAG"
        export DEMO_CHILD_FLAG="from-child"
        printf "Child set: %s\n" "$DEMO_CHILD_FLAG"
    '

    printf 'Parent child-flag: <%s>\n' "${DEMO_CHILD_FLAG-UNSET}"
)
```

Expected:

```text
Child inherited: from-parent
Child set: from-child
Parent child-flag: <UNSET>
```

Wrapping in `(...)` keeps dummy variables inside a subshell, leaving the outer interactive shell intact. This tests **Bash on Unix/Git Bash**, not every kernel/host nuance.

### 17.2. Bash: Command Group in the Current Shell

```bash
(
    DEMO_SAME_SHELL='before'

    {
        DEMO_SAME_SHELL='after'
    }

    printf 'Within the same shell: %s\n' "$DEMO_SAME_SHELL"
)
```

Output `after` shows `{ ...; }` runs in the current shell (here the outer parentheses' subshell). It does not show another process modifying a parent: **all commands execute inside the same logical shell environment**.

### 17.3. CMD: Difference Between Current CMD and Child CMD

In a **scratch CMD session**, using an unused dummy variable name:

```bat
rem Child cmd.exe sets variable and prints it itself.
cmd /d /c "set DEMO_CHILD_FLAG_TRAINING=child& set DEMO_CHILD_FLAG_TRAINING"

rem Caller checks only its own value:
set DEMO_CHILD_FLAG_TRAINING
```

The child prints `DEMO_CHILD_FLAG_TRAINING=child`. The caller keeps its own value (or reports the variable is undefined). No `.bat` file needs to be created to observe child-process behavior.

### 17.4. PowerShell: Same Process vs. Child Process

```powershell
$name = 'DEMO_CHILD_FLAG_TRAINING'
$old = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    & { $env:DEMO_CHILD_FLAG_TRAINING = 'same-process' }
    'After script block: ' + $env:DEMO_CHILD_FLAG_TRAINING

    & powershell.exe -NoProfile -Command `
        '$env:DEMO_CHILD_FLAG_TRAINING = 42; Write-Output $env:DEMO_CHILD_FLAG_TRAINING'

    'After child process: ' + $env:DEMO_CHILD_FLAG_TRAINING
}
finally {
    [Environment]::SetEnvironmentVariable($name, $old, 'Process')
}
```

Expected outputs in order:

```text
After script block: same-process
42
After child process: same-process
```

This shows `& { ... }` runs **inside the same PowerShell process** and edits `$env:*`, while calling `powershell.exe` launches a child process with its own environment. `finally` restores the dummy variable.

### 17.5. Python: Passing Per-Child `env` Only

Use Section 8's `subprocess.run(..., env=child_env)` example. Expect the parent environment to remain unchanged while the child prints the supplied value. No User/Machine edits or Administrator rights are required.

### 17.6. Testing Without Modifying Real `PATH`

To verify **a child can receive a custom `PATH`**:

```bash
(
    PATH="/opt/example-tool/bin:$PATH"
    printf 'This subshell has a modified PATH\n'
)
```

The shell outside the parentheses keeps its old `PATH`. Note `/opt/example-tool/bin` is a **placeholder**, not guaranteed to exist. Never execute binaries from arbitrary directories without verifying provenance.

## 18. Diagnostic Workflow: At Which Boundary Was the Variable Lost?

Someone reports "the activate script succeeded, yet the app still doesn't see the variable". Never immediately edit User/Machine settings. Follow this sequence:

```text
          Variable missing where app needs it?
                         |
                         v
            Identify the process needing the variable
                  (the app or a child?)
                         |
                         v
            Who spawned that process, and when?
                         |
                         v
          Did the script run in the SAME process or a NEW process?
                  /                    \
             Same process            New process
                  |                    |
                  v                    v
           Check scope/export/     Cannot auto-return
           app caching             env to parent
                  \                    /
                   \                  /
                         v
            Pick: parent sets env / passes env
              at spawn / shell integration
                         |
                         v
             Verify consumer and rollback
```

### 18.1. Symptoms and Causes Table

| Symptom | Common Explanation | Proper Fix |
| --- | --- | --- |
| Bash script runs `export` yet caller lacks variable | Invoked as `bash script.sh` or `./script.sh` in child process | `source` trusted script to modify shell, or have parent set variable |
| `source activate.sh` succeeds yet IDE plugin misses it | IDE started earlier, not a child of the sourced shell | Configure IDE/run config, or launch IDE after preparing env |
| `bash -c 'cd ...'` leaves shell in old directory | `cwd` is per-process state | Run `cd` in current shell, or return path for caller to `cd` |
| Pipeline `producer \| read variable` loses variable | `read` may run in a subshell environment | Use command substitution/read in caller; mind shell and `lastpipe` |
| PowerShell `& { $env:NAME=... }` keeps `NAME` | Script block ran in the same PowerShell process | Expected behavior, not a child OS process writing backward |
| PowerShell `& .\setup.ps1` drops `$LocalName` | Script scope differs from caller scope | Dot-source trusted script if variables/functions are truly needed |
| PowerShell `& .\setup.ps1` keeps `$env:NAME` | `$env:*` is shared process environment | Spawn a new PowerShell process if isolation is needed |
| PowerShell `powershell.exe -File ...` leaves caller unchanged | Separate child OS process | Parent sets env or parses data from child |
| CMD `cmd /c` sets variable then vanishes | New CMD process exited | Parent CMD uses `set`/`call` properly or launcher supplies env |
| CMD `call child.cmd` still drops variable | Batch uses `setlocal` or resets it | Check `setlocal`/`endlocal`; avoid editing unauthorized files |
| CMD `echo %VAR%` after `set` inside `( ... )` prints old value | `%VAR%` expanded when parsing the whole block | Account for expansion timing / delayed expansion |
| CI step A sets variable, step B misses it | Step B usually spawns a new shell process | Use CI's env-propagation mechanism or job env |
| `.env` has variable yet app misses it | `.env` is not auto-loaded by the OS | Point a dotenv loader/launcher at the right process |
| Python `subprocess` child sets `os.environ`, parent unchanged | Process isolation | Caller parses output or builds `env=` itself |
| Node `spawn` child mutates `process.env`, parent unchanged | Process isolation | Pass per-child `env` or use IPC |
| `venv` activated inside `bash -c`, caller shell unchanged | Activated inside child Bash | `source` in target shell or invoke venv interpreter directly |
| App updated User env yet old terminal unchanged | Persistent config differs from live environment blocks | Launch new process from updated launcher |
| Changing `PATH` in terminal does not update service | Service has its own process/identity/launcher | Configure service scope and restart/reload per runbook |
| Tool received env yet still uses old settings | App/library caches config or higher-priority CLI/config overrides | Check config precedence and reload timing |
| Child received `PATH` yet reports executable missing | Wrong OS path, bad quoting, or missing binary | Verify exact path/executable, env allowlist, and permissions |
| Sourcing a script causes weird shell behavior | Code ran in caller with side effects | Review/rollback; avoid sourcing untrusted files |

### 18.2. Collecting Evidence Without Leaking Secrets

| What to Check | Bash/Unix | PowerShell/Windows |
| --- | --- | --- |
| Shell/runtime | `printf '%s\n' "$BASH_VERSION"` in Bash | `$PSVersionTable.PSVersion`, `$Host.Name` |
| Current process | `printf '%s\n' "$$"` in Bash | `$PID` |
| Parent process | `ps`/appropriate OS API when permitted | Appropriate OS process inspection |
| CWD | `pwd` | `Get-Location` |
| Is a specific variable set? | `test "${NAME+x}" = x` (prints no value) | `[Environment]::GetEnvironmentVariable('NAME', 'Process') -ne $null` |
| Which interpreter runs | `command -v bash` or absolute path | `Get-Command powershell.exe,pwsh -ErrorAction SilentlyContinue` |
| Exit status | `$?` right after command, before overwriting | `$LASTEXITCODE` after native child; corresponding error/exception |

**Check only the specific variables needed.** Even `PATH` or proxy settings can expose internal paths; never dump the whole process environment into logs or tickets.

### 18.3. Seven Steps to Fix at the Right Point

1. **Identify the process missing the variable:** GUI app, terminal, worker service, or native child command?
2. **Identify its parent/launcher and spawn time:** must the app receive the env **before launch**, or does it expose a reload API?
3. **Identify the exact invocation:** `source`, `bash -c`, `cmd /c`, `call`, PowerShell `&`, dot-source, or `Start-Process`?
4. **Capture before/after state inside the right process**, using dummy names or existence checks without printing secrets.
5. **Distinguish env from shell-local scope:** `export`, `$env:*`, `set`, PowerShell variables, `PATH`, `cwd`, and aliases.
6. **Pick the least-invasive fix:** source a trusted file, parent `env` mapping, job/service config, direct interpreter path, or parse child output.
7. **Verify the real consumer:** confirm the tool locates the right executable, reads the variable, and returns the expected exit code; clean up/roll back within scope.

### 18.4. "Child Printed Success" Is Not Enough

If a child prints:

```text
Environment activated successfully
```

that message can be completely true **inside the child's process**. If the caller did not update its own env or pass that env to subsequent workloads, the message does not prove **the parent app was activated**.

### 18.5. When Is Admin Help Required?

Setting Process variables for your own shell/child normally requires no elevated privileges. If the task requires editing service configs, persistent User/Machine environments, global `PATH`, container orchestrators, or another user's IDE-managed settings, follow proper administrative permissions and change procedures. **Elevation does not change the nature of process isolation.**

## 19. Practice Exercises with Solutions

### Exercise 1 — Why Can a Child Not Modify Its Parent?

**Question:** App A spawns shell B. B runs `export APP_MODE=dev` and exits `0`. Why does A still see `APP_MODE=prod`?

**Answer:** B has **its own environment** prepared at spawn time. `export` inside B updates B and new children of B, never writing back to A's environment block. Exit code `0` only means B finished per its rules.

### Exercise 2 — Bash `bash script.sh` vs. `source script.sh`

**Answer:** `bash script.sh` spawns a new Bash process, so `export` inside the script does not survive into the caller shell. `source script.sh` executes code inside the current shell, so shell/env changes persist. Source only **trusted** scripts.

### Exercise 3 — Bash `export` vs. Shell Variable

```bash
SHELL_ONLY=abc
export EXPORTED=xyz
```

**Answer:** Native children spawned afterward normally receive `EXPORTED=xyz`, whereas `SHELL_ONLY` is not placed in the child environment merely because it exists in Bash. `export` is required per shell semantics.

### Exercise 4 — Parentheses in Bash

```bash
(
    APP_MODE=development
)
```

**Answer:** Bash runs this inside a **subshell environment**, so `APP_MODE` outside the parentheses does not change. This is handy for **isolating temporary changes** within a command group.

### Exercise 5 — Does `exec some-program` Modify the Parent?

**Answer:** No. `exec` replaces the shell process with the new program and passes the prepared environment to it. The parent process that launched the shell **is not modified**; and the original shell no longer exists once `exec` succeeds.

### Exercise 6 — Why Does `cd` in a Child Not Change the Caller's Directory?

**Answer:** Current directory is per-process state. The child can `cd` and exit; the caller stays in its own working directory. To move the caller, run `cd` inside the caller or return the path from the child and have the caller `cd`.

### Exercise 7 — Is CMD `call` the Same as `cmd /c`?

**Answer:** No. `call child.cmd` executes the child batch inside **the same CMD process** and returns to the calling batch; `cmd /c child.cmd` spawns a **new CMD process**. Variables set in the new process do not update the parent CMD.

### Exercise 8 — What Does CMD `setlocal` Do?

**Answer:** It begins a **local environment scope** inside the batch file; `endlocal` or exiting the batch restores the prior state. Thus a batch invoked via `call` may still leave caller variables untouched if it uses `setlocal`.

### Exercise 9 — When Can `%NAME%` in a CMD Block Look Wrong?

**Answer:** Inside `(...)` blocks, CMD can expand `%NAME%` **when parsing the block** before an inner `set` executes. Account for parse-time vs. delayed expansion rather than diagnosing parent/child isolation from a single `echo`.

### Exercise 10 — Is PowerShell `& .\setup.ps1` a Separate Process?

**Answer:** Usually **no**. The file runs inside the same PowerShell process with its own script scope. Thus `$env:APP_MODE` can persist in the caller, whereas `$LocalName` or script-scoped functions normally stay out of caller scope.

### Exercise 11 — How Does PowerShell Dot-Sourcing Differ from the Call Operator?

**Answer:** `. .\setup.ps1` runs the script in **the current scope**, so variables and functions persist in the caller. `& .\setup.ps1` uses a **script scope** ordinarily, yet still modifies process environment because it runs in the same PowerShell process. Only dot-source reviewed scripts.

### Exercise 12 — Does PowerShell `powershell.exe -File` Modify the Caller?

**Answer:** No. `powershell.exe` is a separate process receiving its initial environment at launch. `$env:NAME` set inside that process does not sync back to the calling PowerShell.

### Exercise 13 — When to Use PowerShell `Start-Process`?

**Answer:** When you need to create a new process. It is not "sourcing a script in the caller". If a separate child environment is needed, use parameters/APIs **supported by your PowerShell version** or the host launcher instead of expecting a child to update the parent.

### Exercise 14 — Whose Environment Does Python `subprocess.run(env=...)` Change?

**Answer:** `env` supplies the environment for **the spawned child**. If `env = os.environ.copy()` is modified in a separate dict, the Python parent's `os.environ` stays untouched. The child can alter its own environment without affecting the parent.

### Exercise 15 — Node.js `spawn` and `process.env`

**Question:** A Node child runs `process.env.APP_MODE='dev'`; does the Node parent see the update after the child exits?

**Answer:** No. If the parent wants the child to run with `dev`, the parent passes `{ env: { ...process.env, APP_MODE: 'dev' } }`. If the parent needs a value computed by the child, receive it as data via `stdout`/IPC and have **the parent process it**.

### Exercise 16 — Does a Python `venv` Always Need `source activate`?

**Answer:** No. For many tasks, you can invoke `.venv/bin/python` or `.venv\Scripts\python.exe` and `-m pip` directly. Activation is useful when you want to **modify the current shell's `PATH`/prompt** or variables required by a toolchain.

### Exercise 17 — Why Does an Activate Script in One CI Step Not Affect the Next Step?

**Answer:** Many CI systems launch **a separate shell process per step**. `export`/activation in an earlier step updates only that shell and its children, not the runner or the next step's shell. Use the **CI provider's supported output/environment persistence mechanism** or job-level configuration.

### Exercise 18 — IDE Already Open Before Activation

**Question:** In the IDE's integrated terminal, you run `source .venv/bin/activate`; why does an IDE extension still use the old Python?

**Answer:** The extension/language server may be launched by **the IDE process/helper**, not by the sourced terminal shell. Configure the IDE's interpreter/run settings or launch the IDE from a pre-configured environment per official workflow.

### Exercise 19 — Is `eval "$(child)"` Safe If the Child Only Prints `export`?

**Answer:** Only when the tool/hook **is trusted and its source is controlled**. `eval` executes any shell code printed by the child under the caller's privileges. For ordinary app data, use **structured output, schema/allowlist checks, and parent APIs** instead of `eval`ing untrusted output.

### Exercise 20 — Designing Safe Automation

**Scenario:** A Python desktop app needs to run `analyze.py` inside a `venv` with `APP_MODE=production`, while keeping the desktop app's own environment untouched and preventing secret leaks in logs.

**Proposed solution:**

1. Resolve **the exact interpreter** inside the `venv`, avoiding reliance on another shell's `PATH`.
2. Call `subprocess.run([venv_python, script_path], env=child_env, cwd=approved_dir, ...)` with an argument list, never building a shell string.
3. Construct `child_env` from a required allowlist or filtered copy, set `APP_MODE=production`, and validate paths.
4. Never mutate the desktop app's process-wide `os.environ` to avoid races with other workers.
5. Supply only strictly required secrets via secure mechanisms; never log full `child_env`.
6. Check `returncode`, `stdout`/`stderr`, and timeouts properly; never print tokens into output.
7. If `analyze.py` computes further config for the parent, emit **schema-structured output** and validate in the parent before applying.
8. Test on the target OS/launcher; confirm parent env **stays unchanged** and the child receives the right interpreter and variables.

## 20. Key Takeaways

- **A child process normally has its own environment supplied at spawn time.** It can inherit values from the parent, yet calling `export`/`set`/`os.environ` inside the child never syncs back to the parent's environment.
- **To alter the current shell, commands must run inside that shell or the shell must read data and update itself.** Bash `source`/`.` runs code in the caller, rather than a child pushing variables upward.
- **In CMD, `call child.cmd` differs from `cmd /c child.cmd`; `setlocal` can revert edits.** Never assume persistence just from a `.bat` extension or from an `echo` affected by parse-time expansion.
- **In PowerShell, `& .\script.ps1` normally stays in the same process yet uses a separate script scope.** `$env:*` can persist while PowerShell variables/functions follow script-scope rules. Dot-sourcing `. .\script.ps1` intentionally runs inside the caller's scope.
- **`powershell.exe -File`, `pwsh -File`, Bash `bash -c`, Python `subprocess`, and Node.js `spawn` create child processes** per their launchers/APIs; they do not update a running parent.
- **Parent applications should prepare environments before spawning** or pass per-child mappings. In multithreaded apps, avoid mutating and restoring process-wide environments due to races.
- **IDEs, CI, services, containers, and integrated terminals have separate launchers/processes.** Activating inside one terminal tab does not propagate to the IDE or other steps/jobs.
- **Activating a `venv`/toolchain mainly configures `PATH` and shell state.** If prompt/shell state is unneeded, invoke the environment's executable/interpreter directly.
- **When a child computes config for the parent, use schema-validated `stdout`/IPC/file/API and update in the parent.** Exit code `0` never carries an environment; never `eval` untrusted output.
- **Environments have security boundaries.** Never source/dot-source unreviewed scripts, never let untrusted children control `PATH`/loader flags, never dump credentials in env/logs, and never edit global User/Machine settings to paper over process isolation.
- **Diagnose by real process and scope**, comparing before/after inside the actual launcher and verifying exit codes, command resolution, and real consumers instead of trusting an `"activated"` message.

## References

The sources below describe platform-specific mechanics. When implementing, consult documentation for your **exact runtime version** and follow application security policies:

- [GNU Bash Manual — Command Execution Environment](https://www.gnu.org/software/bash/manual/html_node/Command-Execution-Environment.html): command execution environments, `export`, and child execution.
- [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): dot command, `eval`, `exec`, `umask`.
- [Python Documentation — subprocess](https://docs.python.org/3/library/subprocess.html): child creation APIs, `env`, `cwd`, output, and exit status.
- [Python Documentation — venv](https://docs.python.org/3/library/venv.html): activation and invoking virtual environment interpreters directly.
- [Node.js Documentation — child_process](https://nodejs.org/api/child_process.html): `spawn`, `execFile`, `env`, and process output handling.
- [Microsoft Learn — about_Scopes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_scopes): script scope, call operator, and dot-sourcing.
- [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): Process/User/Machine environments and `$env:`.
- [Microsoft Learn — call](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/call): calling one batch file from another.
- [Microsoft Learn — setlocal](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): local environments in batch processing.
- [Microsoft Learn — Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process): process creation and version-dependent parameters.

**Conclusion:** The practical rule is **"the parent decides the child's environment; the child returns results as data rather than mutating the parent's environment"**. Cases like Bash `source`, CMD `call`, and PowerShell `&` persisting in the caller require understanding **process and scope boundaries**, rather than viewing them as exceptions allowing an arbitrary child process to modify its parent.
