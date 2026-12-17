# Observing Environment Inheritance Across Two Process Generations

Imagine a terminal with `APP_MODE=dev`. The terminal launches a child shell to run a script; the child shell changes `APP_MODE=staging` and launches yet another program. What value does the **second-generation** program see? After all child processes finish, does the original terminal automatically pick up `staging`? Does a shell variable that is only assigned—not `export`ed—reach the second generation? In PowerShell and CMD, where do these rules align and differ?

This **Hands-On Exercise** belongs to the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. While mastering shells, paths, quoting, environment variables, pipelines, and exit codes, learners will actually create a **parent → child → grandchild** chain, observe data inherited across two process creations, compare mutations across generations, and explain the behavior using the environment snapshot model. The labs can be run independently on a POSIX shell (Linux/macOS/WSL), PowerShell 7+ (Windows/Linux/macOS), or CMD (Windows); having all three platforms is not required.

> **Safety:** all examples use variable names prefixed with `LAB_` and dummy data—no credentials, and no writes to User/Machine PATH, the registry, profiles, `.bashrc`, or system shell configurations. Save test scripts only in a directory you own. Do not use `source`, dot-sourcing, or `call` in place of a **child process** when measuring environment inheritance. Do not run scripts from untrusted sources with administrative privileges.

## 1. Observation goals and completion criteria

After the lab, learners must prove via output or assertions:

1. A parent **supplies an environment** to the child when spawning the child.
2. The child receives the values present **at spawn time**.
3. The child can change the values the grandchild receives when the child spawns the grandchild.
4. When a child modifies or `unset`s a variable, **the parent is not automatically altered**.
5. A shell-local variable not `export`ed in a POSIX shell **does not automatically propagate** into a new shell process.
6. In PowerShell, a regular variable `$local` differs from `$env:NAME`; they must not be treated as the same source.
7. In CMD, `set` modifies the CMD process's environment; there is no separate `export` keyword like in POSIX shells.
8. Environment changes in the parent **after spawn** do not automatically update an already-existing child.
9. A pipeline, subshell, function, sourced script, or `call` **does not necessarily** create the same kind of process boundary.
10. Tests must distinguish **unset**, **present-empty**, and **nonempty** variable states on supporting OSes/runtimes.

**This exercise requires observing two inheritance edges:** `parent → child` and `child → grandchild`. If you merely launch two shells and print `$PATH`, you have not completed observation across **two generations**.

## 2. Three-process model

```mermaid
flowchart TD
    P["Parent (P)\nLAB_TRACE=P1\nLAB_REMOVE=parent-value"] -->|"spawn: P's environment at creation time"| C["Child (C)\nreceives P1, parent-value"]
    C -->|"child sets LAB_TRACE=C2 and unsets LAB_REMOVE"| CC["Child after mutation\nLAB_TRACE=C2\nLAB_REMOVE absent"]
    CC -->|"spawn: C's environment at creation time"| G["Grandchild (G)\nreceives C2\nlacks LAB_REMOVE"]
    G -.->|"exits; returns status / stdout"| C
    C -.->|"exits; returns status / stdout"| P
    P --> A["Parent after child exits\nstill has LAB_TRACE=P1\nLAB_REMOVE=parent-value"]
```

Notation:

- **P**: the initial shell/launcher of the experiment.
- **C**: the child process created by P.
- **G**: the grandchild process created by C.
- **Environment**: a mapping from variable names to strings supplied to a process/OS via process-creation mechanisms.
- **Shell variable**: an internal shell variable that may or may not be marked for inclusion in the environment of new processes.
- **Snapshot**: the child is given an environment state captured at spawn time, **not** a shared table that automatically syncs changes back to the parent.

### 2.1. How literally should “a copy” be understood?

On Unix-like systems, the shell passes an environment to a program via mechanisms such as `execve` (typically after process creation). On Windows, `CreateProcess` receives or inherits an environment block per launcher configuration. The two mechanisms differ in API/encoding/case sensitivity, yet both yield the same observable rule: **a child has its own environment**.

A copy does not mean the kernel must naively copy all bytes physically at once. The key takeaway for script authors is that **changing one process's environment does not automatically propagate to another already-running process**. An application can exchange data via pipes, files, sockets, or IPC, but those are **explicit mechanisms**, not reverse-propagating environment inheritance.

## 3. Distinguishing process environment from other “environments”

| Component | Automatically passed to child process? | Notes |
| --- | --- | --- |
| Exported environment variable in POSIX shell | Normally yes, unless launcher overrides or supplies a new env. | Only variables marked for the child environment. |
| Unexported shell variable | Does not automatically pass to a new executable process. | Still exists within shell/functions/subshells per semantics. |
| Regular PowerShell variable `$name` | Does not automatically pass as an environment key. | Scope and closures are separate concepts. |
| PowerShell environment variable `$env:NAME` | Can be inherited by children via process environment. | Can be altered/filtered by the launcher. |
| CMD variable `set NAME=value` | Part of the CMD process environment; children typically inherit. | `setlocal` is batch scope, not “unexported.” |
| Argument list / argv | Data distinct from the environment. | Passed through process-creation APIs. |
| Working directory | Typically inherited by children unless launcher sets another. | Not an environment variable. |
| stdin/stdout/stderr | Handles/FDs can be redirected or inherited. | Does not imply any environment key is synced. |
| Shell alias/function | Not automatically passed as standard env vars. | Bash has a specialized function-export feature that is non-portable and carries risks. |
| Windows User/Machine settings | Can contribute to building future processes' env. | Does not update already-running processes. |

**Key terms to remember:** `export` differs from `set`; `$HOME` differs from `$env:HOME`; calling a function differs from spawning a process; `setlocal` differs from isolating an application.

## 4. Preparing the test workspace

Choose **one** appropriate track:

- **POSIX shell/Bash** on Linux, macOS, WSL, or a Unix-like image: has `/bin/sh`, `printf` builtin, and permission to save scripts.
- **PowerShell 7+** on Windows/Linux/macOS: has `pwsh`, permission to save `.ps1`, no module installs required.
- **Windows CMD** on Windows: has `cmd.exe`, permission to save `.cmd`, no admin required.

The scripts use the names:

```text
env-generations.sh
Env-Generations.ps1
env-generations.cmd
```

You can complete **one platform** and compare predictions against the other two. Do not create these files outside your practice directory.

### 4.1. Do not use real secrets or real PATH as test variables

The labs use only:

```text
LAB_TRACE       string P1 then C2
LAB_REMOVE      marker to be removed by the child
LAB_PRIVATE     shell-local variable (in POSIX lab)
LAB_CHILD_ONLY  new variable declared by the child (in CMD lab)
```

Do not use `API_TOKEN`, `HOME`, `PATH`, `LD_PRELOAD`, `BASH_ENV`, `PSModulePath`, or system-impacting variables. Those are **discussed**, not modified in the sample runs.

### 4.2. Invocations must create new processes

For the experiment to measure real process boundaries:

- POSIX: use `sh ./env-generations.sh`, and the script itself invokes `/bin/sh` for child/grandchild.
- PowerShell: use `pwsh -NoProfile -NonInteractive -File ./Env-Generations.ps1`, and the script invokes `pwsh` for child/grandchild.
- CMD: run the batch file in CMD, and the script invokes `cmd.exe /D /C` at each edge.

**Do not substitute** `. ./env-generations.sh`, `. ./Env-Generations.ps1`, or `call env-generations.cmd` and assume they created new processes. Those invocations have different semantics.

## 5. POSIX shell lab — one file, three generations

Save the following verbatim as **`env-generations.sh`** in a directory you manage. Only one file is needed; the parameter `parent`, `child`, or `grandchild` selects each process's role.

```sh
#!/bin/sh

# Use LAB_ names and dummy values to avoid interfering with real environments.
shell_bin=/bin/sh
script_path=$0

show_state() {
    printf 'stage=%s TRACE=%s REMOVE=%s PRIVATE=%s pid=%s\n' \
        "$1" \
        "${LAB_TRACE-__UNSET__}" \
        "${LAB_REMOVE-__UNSET__}" \
        "${LAB_PRIVATE-__UNSET__}" \
        "$$"
}

case "${1-parent}" in
    parent)
        # Clean this process only before setting up the fixture.
        unset LAB_TRACE LAB_REMOVE LAB_PRIVATE
        LAB_TRACE=P1
        LAB_REMOVE=parent-value
        export LAB_TRACE LAB_REMOVE

        show_state parent-before

        # First edge: P spawns a new shell process C.
        "$shell_bin" "$script_path" child
        child_status=$?

        # After C and G finish, verify P is unchanged.
        show_state parent-after
        exit "$child_status"
        ;;

    child)
        # Values come from P's environment at child creation time.
        show_state child-before

        # Child modifies its own environment.
        LAB_TRACE=C2
        export LAB_TRACE
        unset LAB_REMOVE

        # This is a shell variable, intentionally NOT exported.
        LAB_PRIVATE=child-shell-only
        show_state child-after

        # Second edge: C spawns a new shell process G.
        "$shell_bin" "$script_path" grandchild
        grandchild_status=$?

        show_state child-finish
        exit "$grandchild_status"
        ;;

    grandchild)
        # G receives C's environment at the time G is created.
        show_state grandchild
        exit 0
        ;;

    *)
        printf '%s\n' 'Usage: sh env-generations.sh [parent|child|grandchild]' >&2
        exit 64
        ;;
esac
```

### 5.1. Test run

In a POSIX-compatible shell on a machine with `/bin/sh`, from the directory containing the script:

```sh
sh ./env-generations.sh
```

`chmod +x` is unnecessary because the `sh` interpreter is invoked explicitly. If the system lacks `/bin/sh`, choose an interpreter appropriate to the OS/image rather than applying this path verbatim.

### 5.2. Predict results before viewing output

| Line | `LAB_TRACE` | `LAB_REMOVE` | `LAB_PRIVATE` |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-shell-only` |
| `grandchild` | `C2` | `__UNSET__` | `__UNSET__` |
| `child-finish` | `C2` | `__UNSET__` | `child-shell-only` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

PIDs **vary across runs**. Do not assert fixed PIDs.

### 5.3. An illustrative output

```text
stage=parent-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=101
stage=child-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=102
stage=child-after TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only pid=102
stage=grandchild TRACE=C2 REMOVE=__UNSET__ PRIVATE=__UNSET__ pid=103
stage=child-finish TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only pid=102
stage=parent-after TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__ pid=101
```

**This is expected output for comparison**, not evidence that a command was executed on your machine. The PID numbers will differ.

### 5.4. Why does `LAB_TRACE` cross two generations?

In P, `export LAB_TRACE` marks the variable so P's environment passes the value to a new child. C sees `P1`, edits it to `C2`, and exports it; when C spawns G, G receives `C2`.

**P still holds `P1`** because C modified C's environment, not P's environment.

### 5.5. Why does `LAB_PRIVATE` disappear in G?

`LAB_PRIVATE=child-shell-only` only creates a **shell variable** inside C. Because it is not exported, it does not appear in the environment used to spawn the new shell G. C itself still sees the variable before and after G.

This is the core check distinguishing “a variable in the current shell” from “a variable inheritable by child processes.”

### 5.6. Why does `LAB_REMOVE` reappear in P?

C ran `unset LAB_REMOVE` in C's environment, so G does not receive that key. However, P did not run `unset`: P's copy still holds `parent-value`.

**`unset` does not send a deletion message up to the parent process.**

## 6. POSIX lab — automated assertions on stable values

After visually verifying the example, you can use a small check script in the test workspace. To avoid relying on PIDs, test **prefixes without the PID**.

```sh
#!/bin/sh
set -u

if output=$(/bin/sh ./env-generations.sh); then
    status=0
else
    status=$?
fi

if [ "$status" -ne 0 ]; then
    printf 'FAIL: script exit=%s\n' "$status" >&2
    exit 1
fi

expect_line() {
    pattern=$1
    if printf '%s\n' "$output" | grep -F "$pattern" >/dev/null; then
        :
    else
        printf 'FAIL: missing expected state: %s\n' "$pattern" >&2
        exit 1
    fi
}

expect_line 'stage=parent-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'
expect_line 'stage=child-before TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'
expect_line 'stage=child-after TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only'
expect_line 'stage=grandchild TRACE=C2 REMOVE=__UNSET__ PRIVATE=__UNSET__'
expect_line 'stage=child-finish TRACE=C2 REMOVE=__UNSET__ PRIVATE=child-shell-only'
expect_line 'stage=parent-after TRACE=P1 REMOVE=parent-value PRIVATE=__UNSET__'

printf '%s\n' 'PASS: both environment inheritance edges verified'
```

**Limitations:** this is an assertion smoke test depending on `grep -F` being available in the test environment. It does not verify line count, exact order, unique PIDs, or all process attributes; add stricter tests if building a production library. Do not print environments containing secrets when adapting demos to real systems.

### 6.1. Do not let a pipeline mask the main program's exit code

If you write:

```sh
# Do not use this to infer original status when the shell lacks pipefail:
# /bin/sh ./env-generations.sh | grep 'grandchild'
```

the final pipeline status is typically `grep`'s status, not necessarily the script's. In the runner, we **capture the script's status first**, then inspect output.

### 6.2. Checking whether all six states appear

To upgrade further:

- Count lines starting with `stage=`.
- Verify `parent-before` appears first.
- Verify `parent-after` appears last.
- Do not depend on PID values.
- Assert the exact exit code.
- Ensure stderr has no unexpected errors.

## 7. POSIX lab — three mutations to understand the rules

**Back up your practice copy** before editing the guided lines.

### 7.1. Remove `export LAB_TRACE` in the parent

Predict: will C still see `P1`? Why?

If you remove **only** `export LAB_TRACE` while keeping `export LAB_REMOVE`, C can receive `LAB_REMOVE=parent-value` without `LAB_TRACE`. Because P only created a shell variable for `LAB_TRACE`.

Re-check `child-before`, then restore the original code.

### 7.2. Export `LAB_PRIVATE` in the child

Add:

```sh
export LAB_PRIVATE
```

right after the child assigns `LAB_PRIVATE=child-shell-only`. G will see this variable because at the moment G spawns, C's environment includes it. P still does not receive this value backward.

### 7.3. Swap the order of `unset` and `spawn`

If the child spawns G **before** `unset LAB_REMOVE`, G receives `parent-value`. If the child unsets the variable **before** spawning G, G sees `__UNSET__`. This demonstrates the **point-in-time snapshot** when the environment is handed to the new process.

Do not change `LAB_REMOVE` in the parent and expect G to detect it automatically; only the moment the child spawns G and C's state at that moment decide.

## 8. POSIX lab — single-invocation variables

In a POSIX-compliant shell, assignment syntax preceding a command normally supplies environment entries for **that command invocation**:

```sh
LAB_TRACE=one-shot /bin/sh -c 'printf "child sees <%s>\n" "$LAB_TRACE"'
```

This command does not intend to alter `LAB_TRACE` in the parent shell once the command finishes. Verify safely inside a subshell so the working session is untouched:

```sh
(
    LAB_TRACE=outer
    export LAB_TRACE

    LAB_TRACE=one-shot /bin/sh -c 'printf "child=<%s>\n" "$LAB_TRACE"'

    printf 'parent-after=<%s>\n' "$LAB_TRACE"
)
```

Expected:

```text
child=<one-shot>
parent-after=<outer>
```

**Important exception:** an assignment prefix with certain POSIX special builtins affects the shell environment under different rules. The example intentionally invokes **an external shell executable**, rather than generalizing from special builtins.

### 8.1. Why does `VAR=value command` not “leak backward”?

Because the entry is placed into the environment for that command invocation, with no mechanism for the child to write back to P's environment. `VAR=value` before a command also differs from `export VAR=value` in the parent when the goal is affecting **multiple subsequent children**.

## 9. POSIX lab — `env -i` and a clean environment

When you need to strip inherited environment entries in a test process, you can use `env -i` **if the utility is present on the OS**:

```sh
# Only for Unix test images with /usr/bin/env and /bin/sh.
# Do not run with real secrets.
# /usr/bin/env -i PATH=/usr/bin:/bin LAB_TRACE=isolated \
#     /bin/sh -c 'printf "TRACE=%s\n" "$LAB_TRACE"'
```

`env -i` typically creates an empty environment and adds only the specified entries. It does not change UID, file permissions, working directory, mount namespace, or network access.

### 9.1. Why this control experiment matters

If `LAB_PRIVATE` happens to be set from your terminal/profile before running the exercise, the output might mislead you into thinking it propagated even without `export`. Using uniquely named variables and `unset` at the start of the parent already reduces that risk; `env -i` further removes parent-launcher effects in an isolated test environment.

### 9.2. Do not call `env -i` a security sandbox

A child with a clean environment **can still delete files or open network connections** under its UID/privileges. When testing untrusted code, separate sandboxing/permissions are required.

## 10. POSIX lab — distinguishing three ways to “invoke code”

| Shell invocation | Creates a new process? | Can affect calling shell's variables? |
| --- | --- | --- |
| `./program` with external executable | Normally creates a process, unless the shell `exec`s to replace itself. | Does not directly alter parent environment. |
| `/bin/sh ./script.sh` | Invokes a child shell process. | Does not directly alter parent environment. |
| `. ./script.sh` | Dot-sources inside the current shell. | **Can** modify current shell variables, functions, and environment. |
| `my_function` defined in shell | Runs code inside the current shell per shell semantics. | **Can** modify variables. |
| `( command-list )` | Subshell environment/context per shell rules. | Changes do not automatically propagate to outer shell. |
| `command &` | Runs async child/job per shell rules. | Changes in child do not propagate backward. |
| `exec /path/tool` | Replaces the current process image. | No separate existing parent remains to receive data. |

A subshell may be optimized or implemented differently across shells, yet programmatically **changes inside a subshell environment do not return to the outer shell**. To confirm process IDs, use tools appropriate for each shell.

### 10.1. Why not source the demo file for testing?

If you use:

```sh
# DO NOT use to measure two process generations:
# . ./env-generations.sh
```

the code runs inside your current shell, can `unset` real variables or `exit` and close your session, and fails to demonstrate spawn rules. For this lesson's demo script, use `sh ./env-generations.sh`.

## 11. PowerShell 7+ lab — parent, child, grandchild processes

PowerShell distinguishes:

```powershell
$localValue = 'inside-runspace'
$env:LAB_TRACE = 'process-environment'
```

`$localValue` is a PowerShell variable scoped to the runspace; `$env:LAB_TRACE` belongs to the **PowerShell process** environment. When spawning a child `pwsh`, environment keys can be passed along, whereas an ordinary PowerShell variable is not automatically sent to the new process.

### 11.1. Creating `Env-Generations.ps1`

Save the following in your test directory. The sample targets PowerShell 7+ and resolves the **binary of the same PowerShell installation** from `$PSHOME` to reduce the risk of `pwsh` on `PATH` pointing to a different version.

```powershell
#requires -Version 7.0
param(
    [ValidateSet('parent', 'child', 'grandchild')]
    [string]$Stage = 'parent'
)

$ErrorActionPreference = 'Stop'
$exeName = if ($IsWindows) { 'pwsh.exe' } else { 'pwsh' }
$pwsh = Join-Path -Path $PSHOME -ChildPath $exeName

if (-not (Test-Path -LiteralPath $pwsh -PathType Leaf)) {
    throw "Unable to locate trusted PowerShell executable in PSHOME"
}

# This is an ordinary script-scoped variable; not exported automatically.
$script:ChildLocal = $null

function Show-State {
    param([string]$Label)

    $removed = if (Test-Path -LiteralPath 'Env:LAB_REMOVE') {
        $env:LAB_REMOVE
    } else {
        '__UNSET__'
    }

    $localValue = if ($null -eq $script:ChildLocal) {
        '__UNSET__'
    } else {
        $script:ChildLocal
    }

    'stage={0} TRACE={1} REMOVE={2} LOCAL={3} pid={4}' -f `
        $Label, $env:LAB_TRACE, $removed, $localValue, $PID
}

switch ($Stage) {
    'parent' {
        Remove-Item -LiteralPath 'Env:LAB_TRACE' -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath 'Env:LAB_REMOVE' -ErrorAction SilentlyContinue

        $env:LAB_TRACE = 'P1'
        $env:LAB_REMOVE = 'parent-value'

        Show-State 'parent-before'

        # P -> C: spawns a real child PowerShell process.
        & $pwsh -NoProfile -NonInteractive -File $PSCommandPath -Stage child
        $childCode = $LASTEXITCODE

        Show-State 'parent-after'

        if ($childCode -ne 0) { exit $childCode }
        break
    }

    'child' {
        Show-State 'child-before'

        $env:LAB_TRACE = 'C2'
        Remove-Item -LiteralPath 'Env:LAB_REMOVE' -ErrorAction SilentlyContinue
        $script:ChildLocal = 'child-script-only'

        Show-State 'child-after'

        # C -> G: grandchild receives C's environment after modifications.
        & $pwsh -NoProfile -NonInteractive -File $PSCommandPath -Stage grandchild
        $grandchildCode = $LASTEXITCODE

        Show-State 'child-finish'

        if ($grandchildCode -ne 0) { exit $grandchildCode }
        break
    }

    'grandchild' {
        Show-State 'grandchild'
        break
    }
}

exit 0
```

### 11.2. Running from PowerShell 7+

Open PowerShell 7+ in the test environment and invoke:

```powershell
pwsh -NoProfile -NonInteractive -File ./Env-Generations.ps1
```

Calling `-File` instructs PowerShell to run the file with the chosen interpreter. The script spawns two additional child `pwsh` processes, each simply printing markers and exiting.

**Do not dot-source** this sample file with `. ./Env-Generations.ps1`: it contains `exit`, can affect the session, and no longer measures real process boundaries.

### 11.3. Expected table

| Stage | TRACE | REMOVE | LOCAL |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-script-only` |
| `grandchild` | `C2` | `__UNSET__` | `__UNSET__` |
| `child-finish` | `C2` | `__UNSET__` | `child-script-only` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

Changing the environment in a PowerShell child **does not** modify `$env:` variables in the already-running parent.

### 11.4. Why use `$PSHOME`?

A machine can have multiple PowerShell versions installed. If the child merely calls `pwsh` via `PATH`, we might accidentally measure a different PowerShell version. The sample pins the executable to the currently running installation. However, **a correct path is not itself a security guarantee**: only use trusted installations.

### 11.5. Why include `-NoProfile -NonInteractive`?

So the child does not load personal PowerShell profiles or prompt the user. These flags **do not clear the inherited environment**, are not a sandbox, and do not make a script safe if the file contains unreviewed code.

## 12. PowerShell lab — observing from inside and outside

PowerShell distinguishes different concepts:

- `$env:LAB_TRACE`: process environment variable.
- `$script:ChildLocal`: script-scoped PowerShell variable.
- `Get-Variable`: inspects PowerShell variables, not the environment dictionary.
- `Get-ChildItem Env:`: inspects environment provider entries.
- `[Environment]::GetEnvironmentVariable`: .NET API reading the environment per selected scope/semantics.

### 12.1. Running a check without printing sensitive values

```powershell
$regular = 'local-only'
$env:LAB_DEMO = 'exported-value'

'ordinary variable: ' + $regular
'environment value: ' + $env:LAB_DEMO

Remove-Item -LiteralPath 'Env:LAB_DEMO' -ErrorAction SilentlyContinue
```

This only modifies the current process environment and removes a demo key. In a standalone test script, if `LAB_DEMO` might already exist beforehand, save and restore its **presence/value** per version or run the entire example in a separate child process.

### 12.2. A PowerShell function is not a child process

Calling a PowerShell function typically executes in the same process/runspace; `$env:...` modified in a function can affect subsequent calls in that process. This is not the C → G spawn mechanism.

### 12.3. PowerShell scopes are not OS environment snapshots

`$script:`, `$global:`, and `$local:` are scopes within the PowerShell engine. They differ from **OS process boundaries**: a variable in the current runspace's global scope does not automatically appear in a child `pwsh` as `$global:...`.

## 13. PowerShell lab — overriding a child's environment via API

On compatible PowerShell 7+ and .NET versions, `System.Diagnostics.ProcessStartInfo` can be used to start a process with an explicitly specified environment without modifying variables in the parent.

The snippet **only illustrates** how to prepare the process; no need to run it unless you have a trusted test executable:

```powershell
# Pseudocode/preparation skeleton:
# $start = [Diagnostics.ProcessStartInfo]::new()
# $start.FileName = $pwsh
# $start.UseShellExecute = $false
# $start.ArgumentList.Add('-NoProfile')
# $start.ArgumentList.Add('-NonInteractive')
# $start.ArgumentList.Add('-File')
# $start.ArgumentList.Add($PSCommandPath)
# $start.ArgumentList.Add('-Stage')
# $start.ArgumentList.Add('child')
# $start.Environment['LAB_TRACE'] = 'override-for-this-child'
# # Only launch the process in tests after reviewing env and working directory.
```

### 13.1. Why is this a useful control experiment?

If P has `LAB_TRACE=P1` while only child C is overridden with `LAB_TRACE=override-for-this-child`, then G receives C's value at the time C spawns (unless C changes it again). P still holds `P1`.

### 13.2. Do not log the environment dictionary

`ProcessStartInfo.Environment` may contain inherited secrets. Print only the demo keys; never dump the entire dictionary into CI logs.

### 13.3. Version note on empty environment values

PowerShell 5.1 and PowerShell 7.x, especially newer releases, can differ in how `$env:NAME = ''` retains or removes an entry. The main lab uses **nonempty values** and `Remove-Item` to avoid false equivalence between unset and empty. Follow-up exercises must record the OS/version before testing empty values.

## 14. Windows CMD lab — `set`, `setlocal`, and `cmd /D /C`

In CMD, `set "NAME=value"` modifies the CMD process's own environment; children spawned afterward normally receive that value. CMD has no separate `export` marker like POSIX shells.

`setlocal` creates an environment scope inside a batch session; while the scope is active, **child processes can still inherit the currently set values**. `endlocal` restores the environment for the current batch, without undoing changes in an already-spawned child.

### 14.1. Creating `env-generations.cmd`

Save a file with the following contents in your Windows test directory. Demo values use ASCII only to avoid code-page issues when reading output.

```bat
@echo off
setlocal DisableDelayedExpansion

if /I "%~1"=="child" goto child
if /I "%~1"=="grandchild" goto grandchild

:parent
set "LAB_TRACE=P1"
set "LAB_REMOVE=parent-value"
set "LAB_CHILD_ONLY="

call :show_state parent-before

rem P -> C: create a new cmd.exe process, NOT just CALL batch.
"%ComSpec%" /D /C ""%~f0" child"
if errorlevel 1 exit /b 1

call :show_state parent-after
exit /b 0

:child
call :show_state child-before

set "LAB_TRACE=C2"
set "LAB_REMOVE="
set "LAB_CHILD_ONLY=child-cmd-env"
call :show_state child-after

rem C -> G: again create a new cmd.exe process.
"%ComSpec%" /D /C ""%~f0" grandchild"
if errorlevel 1 exit /b 1

call :show_state child-finish
exit /b 0

:grandchild
call :show_state grandchild
exit /b 0

:show_state
if defined LAB_REMOVE (
    set "lab_remove_view=%LAB_REMOVE%"
) else (
    set "lab_remove_view=__UNSET__"
)
if defined LAB_CHILD_ONLY (
    set "lab_child_view=%LAB_CHILD_ONLY%"
) else (
    set "lab_child_view=__UNSET__"
)
echo stage=%~1 TRACE=%LAB_TRACE% REMOVE=%lab_remove_view% CHILD_ONLY=%lab_child_view%
exit /b 0
```

### 14.2. Running in CMD

From a CMD window opened in the test directory:

```bat
env-generations.cmd
```

The script only sets demo variables under `setlocal`, launches two child CMD processes, and prints values. `/D` in the child CMD disables execution of CMD AutoRun registry commands per the option's behavior. It **does not clear the entire inherited environment**.

If the file path contains spaces, `%~f0` produces the full path and the quotes in the `cmd /C` syntax prevent whitespace splitting in standard cases. Paths with complex quotes/metacharacters or multi-layer launchers require separate testing.

### 14.3. Expected table for CMD

| Stage | TRACE | REMOVE | CHILD_ONLY |
| --- | --- | --- | --- |
| `parent-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-before` | `P1` | `parent-value` | `__UNSET__` |
| `child-after` | `C2` | `__UNSET__` | `child-cmd-env` |
| `grandchild` | `C2` | `__UNSET__` | `child-cmd-env` |
| `child-finish` | `C2` | `__UNSET__` | `child-cmd-env` |
| `parent-after` | `P1` | `parent-value` | `__UNSET__` |

**Difference from the POSIX lab:** `LAB_CHILD_ONLY=child-cmd-env` set via `set` in the child CMD is an **environment variable**, so the grandchild receives it. It is not equivalent to an unexported `LAB_PRIVATE` in a POSIX shell.

### 14.4. Why does `call :show_state` not create a new generation?

`call :label` runs a batch subroutine **within the same CMD process**. It is used to print state cleanly and does not represent a parent→child edge. Only the **`cmd.exe /D /C`** invocations above actively create new CMD processes.

### 14.5. Note on `setlocal`

`setlocal` helps a batch script restore the environment when its scope ends and reduces pollution of the calling session. However, a child that already received an environment at spawn **does not lose keys** simply because the parent later runs `endlocal`.

## 15. CMD lab — what happens if `cmd /C` is changed to `call`?

Suppose you edit:

```bat
rem Main experiment version:
rem "%ComSpec%" /D /C ""%~f0" child"

rem Same-process control version:
rem call "%~f0" child
```

When invoked via `call`, the batch runs under the **currently executing CMD**, without spawning a new `cmd.exe` as `cmd /C` does. `setlocal` on each entry can restore the environment upon return, which may make the output look similar in some stages, yet **it does not prove two process generations existed**.

The way to confirm a process boundary is to **observe process creation** using an appropriate tool/runner, or call a program that prints its own PID. CMD does not provide a portable built-in PID variable equivalent to PowerShell's `$PID`.

### 15.1. Do not infer from identical output lines

Two implementations can both print:

```text
TRACE=C2
```

yet one ran in the same process while the other ran in a grandchild. To conclude environment inheritance, you must know **who created which process**.

## 16. Comparing the three labs at the same measurement points

| Action | POSIX shell | PowerShell 7+ | CMD |
| --- | --- | --- | --- |
| Set env var in P | `LAB_TRACE=P1; export LAB_TRACE` | `$env:LAB_TRACE='P1'` | `set "LAB_TRACE=P1"` |
| Spawn new process C | `/bin/sh file.sh child` | `& $pwsh -File file.ps1 -Stage child` | `cmd.exe /D /C "file.cmd child"` with proper quoting |
| C mutates env | `LAB_TRACE=C2; export LAB_TRACE` | `$env:LAB_TRACE='C2'` | `set "LAB_TRACE=C2"` |
| C removes key | `unset LAB_REMOVE` | `Remove-Item Env:LAB_REMOVE` | `set "LAB_REMOVE="` |
| Spawn new G | `/bin/sh file.sh grandchild` | `& $pwsh -File file.ps1 -Stage grandchild` | `cmd.exe /D /C ... grandchild` |
| Internal var absent in G | Unexported variable. | PowerShell `$script:ChildLocal`. | No `set` syntax equivalent to unexported. |
| P after C | Still P1. | Still P1. | Still P1. |
| C returns data to P | Explicit exit code/stdout/IPC. | Explicit exit code/output/IPC. | Explicit exit code/stdout/IPC. |

The shared takeaway is more valuable than syntax differences: **the environment is an input at spawn time, not a real-time shared state table**.

## 17. Extension: child `unset` does not delete from parent

Scenario:

```text
P environment: LAB_REMOVE=parent-value
P spawns C
C unsets LAB_REMOVE
C spawns G
G sees LAB_REMOVE missing
C exits
P sees LAB_REMOVE=parent-value
```

### 17.1. Analyzing via “write authority”

C has authority to modify **C's own environment** (and determine the env passed to G). C has no authority to write directly into P's environment table simply via `unset`.

If application P needs to change based on C's processing result, P must **explicitly receive data** and update P's own state.

### 17.2. Example exchanging results via stdout

In POSIX shell:

```sh
# Child output is read as data:
new_value=$(/bin/sh -c 'printf "%s" "from-child"')
printf 'received result=<%s>\n' "$new_value"

# Only here does the parent explicitly update its own variable:
LAB_TRACE=$new_value
export LAB_TRACE
```

This is **communication via stdout + parent assignment**, not backward environment propagation. If child output were spliced into shell code via `eval`, an injection risk would exist. Handle it strictly as validated data.

### 17.3. Subprocess status differs from output

A child can return `exit 0` while emitting no new value, or emit a value and `exit 1`. The parent must check **both exit code and data contract** before using the result, especially in automation.

## 18. Extension: snapshot at process creation time

Assumed timeline:

```text
t0: P has LAB_TRACE=P1
t1: P spawns C
t2: P sets LAB_TRACE=P3
t3: C spawns G with LAB_TRACE=C2
t4: G prints C2, P prints P3
```

**C does not automatically see P3** because C was created at `t1`. If C changed nothing, G would still receive the value C inherited from P at `t1`.

### 18.1. Do not use `sleep` to prove ordering

The synchronized three-stage script in section 5 already proved changes in C do not flow backward. To prove **parent mutations after spawn do not affect a live child**, the child must stay alive long enough for the parent to mutate the variable and then ask the child to re-read. However, timers should not be used to guess ordering because scheduler timing is non-deterministic.

A stronger test should use **two IPC channels** (pipes or coordinated signals) so that:

1. Child signals “initialized.”
2. Parent modifies `LAB_TRACE` and sends a continue signal.
3. Child reads its own variable.
4. Child sends the result back to P.
5. Parent compares without relying on `sleep 1`.

### 18.2. Why is there no “shared variables” default?

If all processes shared an environment by default, one job could alter `PATH` or tokens while another process is running. Per-process environments provide baseline state isolation; data intended to be shared needs an explicit mechanism such as files, databases, IPC, or service configuration.

## 19. `export` and shell variables: inspect directly in the shell

In a test POSIX subshell:

```sh
(
    unset LAB_LOCAL LAB_EXPORTED
    LAB_LOCAL=plain-value
    LAB_EXPORTED=exported-value
    export LAB_EXPORTED

    printf 'shell local=<%s>\n' "$LAB_LOCAL"
    printf 'shell exported=<%s>\n' "$LAB_EXPORTED"

    /bin/sh -c '
        printf "child local=<%s>\n" "${LAB_LOCAL-__UNSET__}"
        printf "child exported=<%s>\n" "${LAB_EXPORTED-__UNSET__}"
    '
)
```

Expected:

```text
shell local=<plain-value>
shell exported=<exported-value>
child local=<__UNSET__>
child exported=<exported-value>
```

### 19.1. Why not use `printenv` to view shell-local variables?

`printenv` is an external program on many systems, so it sees the environment supplied when **`printenv` itself** was spawned. An unexported shell variable is visible via the shell's `printf "$VAR"` but **does not appear** in the environment `printenv` receives.

### 19.2. `set` and `export -p` carry logging risks

In a shell, `set` or `export -p` can print many variables, including sensitive data. In CI with secrets, print only **controlled demo markers** rather than dumping full state.

## 20. Parent mutates a variable, then spawns two separate children

Example in a POSIX subshell:

```sh
(
    LAB_TRACE=P1
    export LAB_TRACE

    /bin/sh -c 'printf "first-child=%s\n" "$LAB_TRACE"'

    LAB_TRACE=P2
    export LAB_TRACE

    /bin/sh -c 'printf "second-child=%s\n" "$LAB_TRACE"'
)
```

Expected:

```text
first-child=P1
second-child=P2
```

These are **two independent children**, not child then grandchild. It helps distinguish environment mutation **between two spawns** from mutation **inside the child**. Do not call this a two-generation test if no child spawns a grandchild.

## 21. Empty, unset, and whitespace: an edge case to separate

In POSIX process environments, these states are commonly distinguished:

```text
LAB_VALUE absent
LAB_VALUE=""
LAB_VALUE=" "
LAB_VALUE="abc"
```

A value is passed as a string; absent means no entry exists. `LAB_VALUE=""` can still be an **entry with an empty value**.

### 21.1. POSIX shell observation

```sh
(
    unset LAB_VALUE
    printf 'unset marker=<%s>\n' "${LAB_VALUE+x}"

    LAB_VALUE=
    export LAB_VALUE
    printf 'empty marker=<%s> len=%s\n' \
        "${LAB_VALUE+x}" "${#LAB_VALUE}"
)
```

Expected:

```text
unset marker=<>
empty marker=<x> len=0
```

### 21.2. PowerShell 5.1, 7.x, and CMD differences

- Windows PowerShell 5.1 and some older PowerShell versions remove the entry when assigning `$env:NAME=''`.
- PowerShell 7.5 changed the environment provider behavior to allow representing empty strings under updated rules.
- CMD `set "NAME="` normally **deletes the variable**, so `if defined NAME` treats it as non-existent.
- Windows/.NET process APIs and Unix environment APIs have distinct rules; test on the exact runtime/OS the product supports.

**The main lab intentionally uses only nonempty and unset** to focus on inheritance; clearly note version/launcher before testing empty strings.

## 22. Checking PID and PPID responsibly

To prove a new process was created, PIDs are useful:

- POSIX shell: `$$` normally gives the shell's PID per shell semantics, though **Bash subshells have cases where `$$` stays unchanged**; Bash provides `$BASHPID` to observe the current Bash context's PID.
- PowerShell: `$PID` gives the process ID of the running PowerShell instance.
- CMD: no guaranteed built-in PID variable equivalent to `$PID`; use authorized process-observation tools rather than inferring from `%ComSpec%`.
- Linux: `/proc` or `ps` lets you view the process tree when permitted.
- Windows: `Get-Process`, Process Explorer, or appropriate administrative tools.

### 22.1. A PID is not a durable identifier

The OS can reuse PIDs. If a log records PID=123 and `ps` later shows PID=123, you cannot assume it is the same process. Production runbooks need creation timestamps/process handles or privileged tracers.

### 22.2. Do not use test PIDs to send arbitrary signals

Experiments only need to read PIDs for identification. Never run `kill -9`, `Stop-Process -Force`, or `taskkill /F` just to “watch a child die” on a shared machine.

## 23. Permissions and startup files affect measurements

Environment entries can come from:

- Shell login/interactive startup profiles.
- Existing terminal/IDE processes.
- SSH servers and remote shells.
- Cron/systemd/launchd/Task Scheduler.
- CI runners/container orchestrators.
- Toolchain managers/virtualenvs.
- App launchers overriding child environments.

In the lab, we **`unset` our custom markers** at entrypoint P, use explicit interpreter paths, and deliberately spawn children. In real systems, inherited environments also include `PATH`, locale, proxies, runtime flags, and potentially secrets.

### 23.1. Note on Bash `BASH_ENV`

Non-interactive Bash can read a file pointed to by `BASH_ENV` under applicable conditions. If you use `bash -c` as a test process in CI where an untrusted `BASH_ENV` is set, startup code could run before the demo.

The POSIX lab uses `/bin/sh` per OS/image specifics; do not assume that creates a sandbox or disables all startup hooks in every implementation.

### 23.2. Limits of PowerShell `-NoProfile`

`-NoProfile` does not strip the environment passed by the parent. The child still receives `LAB_TRACE` from P; **that is precisely what the lab demonstrates**.

### 23.3. Limits of CMD `/D`

`cmd /D` skips CMD AutoRun registry startup commands per option semantics; `PATH` and other environment variables are still inherited. `cmd /D` also does not mitigate risks from an attacker-controlled `.cmd` script.

## 24. Lab on `PATH` — predict only, do not alter real PATH

The same model applies to `PATH`:

```text
P PATH = trusted dirs A:B
P spawns C
C prepends a new tool dir X
C spawns G
G sees X:A:B
P remains A:B
```

However, **do not use real `PATH` to practice these mutations**: doing so can alter command lookup, cause hijacking, or break scripts finding tools. Use a dummy text variable `LAB_PATH_TEXT`:

```sh
(
    LAB_PATH_TEXT='A:B'
    export LAB_PATH_TEXT
    /bin/sh -c '
        LAB_PATH_TEXT="X:$LAB_PATH_TEXT"
        export LAB_PATH_TEXT
        /bin/sh -c '\''printf "grandchild sees <%s>\n" "$LAB_PATH_TEXT"'\''
    '
    printf 'parent sees <%s>\n' "$LAB_PATH_TEXT"
)
```

This snippet involves nested shell quoting to illustrate parser boundaries; if hard to read, **prefer the multi-stage script file in section 5**, and never use `eval` to rebuild strings. On Windows `PATH` separators are typically `;`, while `LAB_PATH_TEXT` is just a demo string and is never used for executable lookup.

## 25. Environment differs from command-line arguments

There are two ways to pass data into a child:

```text
Environment: LAB_TRACE=C2
Arguments:   ["grandchild", "--verbose"]
```

A program can read both, but they differ structurally and in security:

- Environment: name/value mapping; inheritable by children.
- Arguments: ordered list; received at process creation invocation.
- CWD: working directory set by OS/launcher.
- Streams: file descriptors/handles for input/output data.

### 25.1. An argument bearing a variable's name does not create an environment variable

Calling:

```sh
/bin/sh ./env-generations.sh grandchild
```

only passes the string `grandchild` as an argument so the script selects a stage. It **does not** create the `LAB_TRACE` key in the child. That key is present because of P/C `export` and environment inheritance.

### 25.2. Quoting protects argument boundaries, not variable export

In a POSIX shell, `"$LAB_TRACE"` keeps the value as a single argument when passed to a command, whereas `export LAB_TRACE` puts the key/value into the environment. The two operations serve different purposes and can be used together.

## 26. Shell variables and environment when using pipelines

Consider:

```sh
counter=0
printf 'x\n' | while IFS= read -r line; do
    counter=$((counter + 1))
done
printf 'counter=%s\n' "$counter"
```

In many shells, the `while` body in a pipeline runs in a subshell context, so changes to `counter` **do not return to the outer shell**. Bash has the `lastpipe` option and job-control conditions that can alter behavior.

### 26.1. This is not the same issue as `export`

`counter` is a shell variable; pipelines using a subshell context relate to the **shell's execution environment**, whereas process G receiving an environment snapshot from C occurs when C spawns an executable.

### 26.2. More portable pattern when keeping variables in the current shell

You can use input redirection:

```sh
counter=0

# Only use with a trusted text file you own:
# while IFS= read -r line; do
#     counter=$((counter + 1))
# done < ./lines.txt
#
# printf 'counter=%s\n' "$counter"
```

The loop body is not placed in a pipeline because the command uses redirection; still check shell/implementation if relying on corner cases. Do not modify real files just to test.

## 27. Command substitution: child emits data, parent explicitly consumes it

In POSIX/Bash:

```sh
captured=$(/bin/sh -c 'printf %s "child-result"')
printf 'parent received=<%s>\n' "$captured"
```

This is a **stdout stream captured by the parent**, not the child directly altering the parent's environment.

### 27.1. Note on trailing newlines

POSIX command substitution strips one or more trailing newlines from output per shell semantics. If a value contains meaningful trailing newlines, do not use command substitution as an arbitrary byte channel.

### 27.2. Exit status still matters

A child can print text and still exit nonzero. For critical configuration values, check status before trusting output:

```sh
if captured=$(/bin/sh -c 'printf %s "ok"; exit 0'); then
    printf 'accepted=<%s>\n' "$captured"
else
    printf '%s\n' 'child failed' >&2
fi
```

Never turn the result into shell code via `eval`.

## 28. Testing the model with two parallel children

If P creates two children C1 and C2 from P's environment at different times:

```text
P LAB_TRACE=P1
    +-- spawn C1: gets P1
    +-- P changes LAB_TRACE=P2
    +-- spawn C2: gets P2
```

C1 does not automatically receive P2. If C1 changes `LAB_TRACE=C1`, that does not change C2's environment to C1.

### 28.1. Do not rely on scheduling order

Two concurrently running children may print stdout in different orders. In tests, tag output with `stage` and `request-id` and use synchronization channels rather than guessing C1 always prints before C2.

### 28.2. Crucial when designing worker pools

Worker processes spawned before a config change can retain the old config, while newly spawned workers receive the new config. Thus a “hot configuration update” in the parent does not equate to updating the environment of the entire worker pool.

To apply changes consistently, design an explicit restart/reload or IPC protocol.

## 29. Counterexample: exported variable still absent in grandchild

If C uses a launcher that supplies a **custom environment** to create G (e.g., `env -i`, a cleared `ProcessStartInfo.Environment`, or a sandbox launcher allowlist), a variable in C—even if exported—can still **fail to reach G**.

Accurate model:

```text
G.environment = environment supplied by C/launcher at spawn
```

Not:

```text
G.environment = every variable that ever appeared in C, regardless of launch options
```

### 29.1. Ways the environment gets altered along the path

- `env -i` or `env -u` when supported by the utility.
- Docker/Kubernetes container env specifications.
- systemd `Environment`/`UnsetEnvironment` or service manager policies.
- CI runners constructing per-step environments.
- PowerShell/.NET `ProcessStartInfo.Environment`.
- Windows `CreateProcess` with an explicit environment block.
- `sudo`/privileged launchers with `env_reset`/`secure_path` per policy.

Do not blame a shell bug for a missing variable until you verify whether **the launcher actively filtered it**.

## 30. Operating systems and variable name case sensitivity

On many Unix-like systems, environment keys are **case-sensitive**:

```text
LAB_TRACE
lab_trace
```

can be two distinct keys.

On Windows, environment variable lookup in common APIs is typically **case-insensitive**. Passing two keys differing only in case may not preserve both as on Linux.

### 30.1. Portable practice rules

- Use uppercase ASCII names like `LAB_TRACE`.
- Never define two variables differing only in case.
- Do not rely on environment dictionary iteration order.
- Do not assume variables can contain NUL bytes.
- Do not measure character counts by byte stream length when input contains Unicode.

### 30.2. Avoiding comparison bugs from differing value encodings

An environment value can contain Unicode while a terminal/log renders it poorly. Before concluding “the variable did not inherit,” check **presence and code points/bytes per the encoding contract**, not just font display.

## 31. Empty variables, unset variables, and version differences

**Missing** and **present-empty** can produce the same result when using only `${VAR:-default}` or `if defined` in CMD. To distinguish:

- POSIX shell: `${VAR+x}` yields a marker when set, even if empty.
- POSIX shell: `${VAR:-default}` conflates unset and empty.
- POSIX shell: `${VAR-default}` applies default only when unset.
- PowerShell: consider version/OS/environment provider; use process APIs to test presence if needed.
- CMD: `set "VAR="` typically removes it; `if defined` does not check value validity.

### 31.1. The test uses dummy values only

The lab's purpose is **observing inheritance**, not writing a validator. Still, when a grandchild reports “missing variable,” distinguish:

1. The key was genuinely not passed.
2. The key is present with an empty value.
3. The key was cleared by a startup script or launcher.
4. The key holds a different value due to an override.
5. The process is accidentally printing a similarly named variable.

## 32. Startup files: measured state can change before main code runs

A child shell may read startup files or receive a different environment from its parent:

- Non-interactive Bash has `BASH_ENV` depending on mode.
- zsh has `.zshenv` and corresponding profiles.
- PowerShell has `$PROFILE` unless disabled and when applicable to host/mode.
- CMD has AutoRun registry commands under matching invocations.
- SSH remote shells have their own startup/login rules.

### 32.1. Why must the lab restrict startup?

If a startup file sets `LAB_TRACE=other`, C/G output no longer reflects pure inheritance rules. In PowerShell, `-NoProfile` and CMD `/D` reduce two sources of variation. In the POSIX lab, non-interactive `/bin/sh` is called with an explicit path; depending on implementation, a launcher may still have custom startup hooks.

### 32.2. Do not edit profiles to “make the test pass”

If output differs, verify the exact shell/version/startup first. Do not edit `~/.profile`, `.bashrc`, `$PROFILE`, or the registry to force outcomes on a shared machine.

## 33. Observing across SSH: two generations on a remote host

A command:

```text
local shell -> ssh client -> remote server -> remote shell -> remote program
```

is not a single simple process tree on **one machine**. The local SSH client and remote server reside on different hosts; the environment is not automatically copied verbatim over the network.

### 33.1. Common misconception

The local shell has `LAB_TRACE=P1`; a user SSHs into a remote host and expects the remote shell to see it automatically. SSH typically forwards **a configured/permitted subset of variables**, not every local variable by default.

### 33.2. Proper testing approach

- Inspect `AcceptEnv`/`SendEnv` and SSH server policy when authorized.
- On the remote host, run the lab **locally on the remote host** to measure C → G.
- Never print environments containing secrets to SSH logs.
- Never build a command string from untrusted input.
- Distinguish local shell parsing from remote shell parsing.

### 33.3. SSH and sudo can break the inheritance chain

A remote shell invoking `sudo`, `su`, `container exec`, or a scheduler can construct a different environment. When a grandchild misses a variable, inspect **each launcher boundary**, not only `export` on the local host.

## 34. Observing in cron/systemd/Task Scheduler

In automation, the chain might be:

```text
Scheduler / service manager
      |
      +-- job shell process
              |
              +-- helper child
                      |
                      +-- grandchild program
```

### 34.1. Cron

Cron typically supplies a different environment than an interactive terminal. `.bashrc` is not read by default; cron's shell may be `/bin/sh`.

Diagnosing `LAB_TRACE` under cron requires knowing **SHELL, PATH, HOME, user, CWD**, and the exact executable the job calls. A variable assigned only in a user's terminal does not enter a cron job launched by a separate daemon.

### 34.2. systemd

The service manager can launch processes with an environment specified by the unit/manager. `ExecStart` does not have to go through a shell. If the service invokes the app directly, there is nowhere for an `export` in `.bashrc` to be inherited from.

### 34.3. Windows Task Scheduler

A Task Action can invoke `cmd.exe`, `powershell.exe`, or `pwsh.exe`, under a different account and working directory. Setting `$env:LAB_TRACE` in an open PowerShell terminal does not alter the environment of an independent task later launched by the scheduler.

### 34.4. Do not modify real schedulers in the lab

To compare, use a test job/sandbox you own or simulate the launcher via child processes as in sections 5/11/14. Do not install cron jobs/tasks or restart production services merely to inspect environment variables.

## 35. Containers and CI: environments are built in stages

In a container, the runtime creates an **initial environment** for the entrypoint process. Children of the entrypoint normally inherit it unless the launcher overrides it.

### 35.1. Dockerfile ENV and process runtime

```dockerfile
# Illustrates setting a demo key inside an image:
ENV LAB_TRACE=P1
```

`ENV` configures the image/container layer per Docker semantics; it is not an `export` running retroactively inside already-started processes.

While the container runs, a process can change `$LAB_TRACE`/`$env:LAB_TRACE` and spawn children. Other pre-existing processes do not automatically receive the change.

### 35.2. Container entrypoint vs `docker exec`

`docker exec ... sh` starts a **new** process, typically with an environment defined by the runtime for the exec context. It does not automatically mirror environment mutations PID 1 performed **after PID 1 started**.

Therefore, running `printenv` via `docker exec` and concluding PID 1 currently holds the exact same values can be wrong.

### 35.3. CI step boundary

Two CI steps can run in separate shells/processes, even on the same runner:

```text
step A: export LAB_TRACE=P1
step B: echo "$LAB_TRACE"
```

If the runner spawns a fresh process per step without an official persistence mechanism, B may not see the variable A exported. **One step is not automatically the parent process of the next step.**

CI providers have dedicated mechanisms to pass values across steps/jobs: environment files, outputs, artifacts, variable/secret stores. Use the **provider's contract**, rather than assuming `export` in step A modifies the running CI runner's environment.

## 36. Process tree and trust boundaries

A parent holding secrets in its environment can typically pass those secrets down to children. This is a **security consequence** of inheritance:

```text
CI deploy runner (secret present)
       |
       +-- build script from untrusted PR
                |
                +-- arbitrary grandchild
```

If a job executes untrusted code with secrets present, children/grandchildren can read keys passed by the OS/launcher. The environment is **not** a secret vault protected from the process that receives it.

### 36.1. Risk-reduction principles

- Do not supply production secrets to PR/untrusted build steps.
- When launching a tool that needs no token, construct an environment allowlist.
- Never print `env`, `printenv`, `Get-ChildItem Env:`, or `set` to public logs.
- Avoid tracing like `set -x` when tokens appear in arguments/env.
- Control executable paths and write permissions on `PATH` directories.
- Rotate/revoke credentials per policy if exposure is detected.
- Never test inheritance with real secrets.

### 36.2. A clean environment is still not a sandbox

Even if a child does not receive a token, it can still read files accessible to its account. Protecting secrets requires combining filesystem permissions, account isolation, network policy, and appropriate process sandboxing.

## 37. When to use environment, argv, files, or IPC?

| Goal | Typical suitable mechanism | Reason |
| --- | --- | --- |
| Stable startup configuration | Env/CLI/config file. | Easy to declare in launcher, testable. |
| Passing arguments to a command | Separated argv elements. | Preserves boundaries, minimizes shell parsing. |
| Passing large data or binary payloads | File/pipe/byte protocol. | Environment is not meant for large/binary data. |
| Child returning results to parent | stdout/pipe/IPC + exit status. | Explicit return data channel. |
| Updating config of long-running workers | IPC/reload protocol/service config. | Env snapshots do not auto-sync. |
| Secrets | Secret manager/secure platform handles. | Env can only be part of a mechanism, not a vault. |

### 37.1. Do not store arbitrary binary data in the environment

Common process environment APIs operate on strings and disallow embedded NULs in ways a byte stream permits. To send arbitrary bytes or large files, use a channel designed for binary data.

## 38. Diagnostic workflow when the grandchild misses a variable

```mermaid
flowchart TD
    A["G does not see variable"] --> B["Did P have key/value before spawning C?"]
    B --> C["Was var exported or set via $env: / set?"]
    C --> D["Did launcher P→C filter/override environment?"]
    D --> E["Did C receive value at startup?"]
    E --> F["Did C unset/change var before spawning G?"]
    F --> G["Did launcher C→G filter/override environment?"]
    G --> H["Is G reading right key, OS/case, right process?"]
    H --> I["Compare status/output and fix the exact edge"]
```

### 38.1. Repeatable investigation checklist

1. Read the actual **launcher invocation** rather than guessing from a terminal name.
2. Record demo/redacted environment keys at P before spawning C.
3. Distinguish shell-local variables from exported environment entries.
4. Record PIDs/time markers if permitted.
5. Observe C immediately upon startup.
6. Determine whether C modifies or unsets the key.
7. Observe C immediately before spawning G.
8. Determine whether G receives a custom environment from a wrapper.
9. Compare shell/OS/version and case sensitivity.
10. Check startup profiles and scheduler/container policies.
11. Capture stdout/stderr/exit codes rather than guessing from a single log line.
12. Reproduce in a sandbox and add a regression test.

### 38.2. Do not close an incident with “the variable was exported”

`export` in P enables many POSIX shells to pass a variable to children, but **does not force every downstream launcher/API to preserve that key**. When G misses a variable, pinpoint whether the drop occurred on the P→C or C→G edge.

## 39. Distinguishing inheritance from `.env` files and config managers

A `.env` file is **data on disk** in a tool-specific format; the OS itself does not automatically load that file for every process.

- `source .env` in a POSIX shell is **executing shell code**; only use with trusted files.
- A dotenv parser can read key/value pairs per its own rules.
- A process receives variables loaded by a launcher from a file; children inherit if the launcher passes them along.
- Editing `.env` after C has spawned does not automatically update C's environment.
- If an application reloads a file on every request, that is an **application data path**, not environment inheritance.

Never `source` an untrusted file just to “make sure the child sees the variable”; use a loader and validation matching the data format and permissions.

## 40. Common mistakes and safe verification

| Symptom | First hypothesis | Safe verification |
| --- | --- | --- |
| C misses key declared by P | P did not export or launcher filtered it. | `${VAR+x}` in P and C, inspect launcher. |
| G sees old P value instead of new C value | C modified a shell-local/different key or modified after spawn. | Print C's state right before G. |
| P still has P1 after C sets C2 | **Correct behavior**. | Compare `parent-before`/`parent-after`. |
| G misses C's shell-local variable | **Correct behavior** when unexported. | Export in a control lab. |
| G sees new CMD variable from C | `set` alters C's environment. | Compare with CMD table in section 14. |
| PowerShell child sees profile function, G misses it | Profile/runspace/module scope, not env. | `-NoProfile`, check `$PSVersionTable`. |
| CI step B misses step A's variable | Steps are not a parent–child chain. | Check runner outputs/environment file mechanism. |
| SSH remote misses local variable | SSH transport does not forward all env keys. | Check `SendEnv`/`AcceptEnv` policy. |
| `docker exec` shows different value than PID 1 | Exec is a new process, does not see runtime mutations by PID 1. | Observe the exact process and launcher. |
| CMD `call` yields confusing results | No new process created. | Use `cmd /D /C` and observe process boundary. |
| Empty treated like unset | Shell/API/version specific. | Test presence separately in target runtime. |
| Variable appears with different casing | Windows vs Unix key rules. | Use consistent uppercase names. |

## 41. Self-check questions before viewing answers

For a P→C→G chain, answer on your own:

1. If P exports `LAB_TRACE=P1`, what does C receive at startup?
2. If C changes it to C2 and exports, what does G receive?
3. If C runs `unset LAB_TRACE`, does P still keep P1?
4. If C creates `LAB_PRIVATE=x` without exporting, does G have the key?
5. If P changes to P3 **after C has spawned**, does C automatically see P3?
6. If P spawns C1, then changes to P2 and spawns C2, do both children match?
7. Is a CMD `call :label` a new process?
8. Does `setlocal` in CMD prevent a child from inheriting currently set variables?
9. Does `$script:Local` in PowerShell automatically appear as `$env:Local` in a child?
10. Under what rules does SSH forward the local environment to a remote host?
11. Can stdout be used for a child to suggest P update a variable?
12. When CI step A exports a variable, will step B always see it?

Compare against your lab output rather than memorizing slogans.

## 42. Answers and explanations for the quick quiz

| Question | Key point required |
| --- | --- |
| 1 | C receives P1 if the launcher passes P's environment as expected. |
| 2 | G receives C2 because G spawned after C mutated/exported it. |
| 3 | P still holds P1; C cannot directly write back into P's environment. |
| 4 | No; an unexported shell-local variable does not enter the env for G. |
| 5 | Not automatically; C already has its own snapshot. |
| 6 | Not necessarily; C1 gets P1, C2 gets P2 unless overridden. |
| 7 | No; it is a CMD subroutine inside the current process. |
| 8 | No; `setlocal` does not block inheritance into new processes while active. |
| 9 | No; a PowerShell scoped variable does not automatically become an OS env key. |
| 10 | Per SSH protocol/server/client config, not wholesale copying. |
| 11 | Yes; P reads stdout and explicitly assigns the variable after validation. |
| 12 | No; provider-specific persistence/outputs between steps are required. |

These answers assume scripts/launchers do not deliberately supply custom environments differing from P/C; section 29 covered that exception.

## 43. Practice exercises A–Z

### Exercise A — Draw the process tree

Draw a P→C→G diagram with three boxes. Write `LAB_TRACE` and `LAB_REMOVE` in each box before/after C mutates them. Mark the exact spawn moments.

### Exercise B — Predict POSIX output

Before running: predict all six `stage=` lines of `env-generations.sh`, omitting PIDs. After running, compare column by column.

### Exercise C — Unexported shell-local

Remove `export LAB_TRACE` in P. Why does `child-before` change? Restore it, then add `export LAB_PRIVATE` in C; how does G change?

### Exercise D — Two generations vs two children

P sequentially spawns C1 and C2 with values P1/P2. Why is this not the same P→C→G graph? Draw a diagram and explain.

### Exercise E — One-shot assignment

Try `LAB_TRACE=one-shot /bin/sh -c ...` inside a subshell that already exported `LAB_TRACE=outer`. What do child and parent print?

### Exercise F — Unset in child

Have C unset `LAB_REMOVE` and G read it. Why does P after C still have `parent-value`? What happens if P also unsets it before spawning C?

### Exercise G — Inheriting an empty variable

In a POSIX shell, create a present-empty key and check `${LAB_VALUE+x}` in P and child. Why can `${LAB_VALUE:-fallback}` mask the difference?

### Exercise H — CWD and script file

Invoke `sh ./env-generations.sh` from a different directory so the relative script path is wrong. Is that an environment-inheritance bug or a working-directory/relative-path error? Fix by resolving the script path.

### Exercise I — `printenv` only sees exported variables

In a POSIX shell, create unexported `LAB_LOCAL=x` and exported `LAB_EXPORTED=y`. Use `printf` in the parent and a child `sh -c` to compare.

### Exercise J — PIDs and Bash subshells

Measure PIDs in P, C, and G. Why can Bash `$$` mislead when code is inside `( ... )`? Distinguish `$$` and `$BASHPID` in Bash.

### Exercise K — Shell functions are not new processes

Define a function in your shell that modifies `LAB_TRACE` inside a **test subshell**. Compared with a child `sh -c` changing the variable, how does parent behavior differ?

### Exercise L — stdout is not reverse-propagating environment

Have the child print `C2` and P capture it via command substitution, then P explicitly assigns `LAB_TRACE=C2`. Distinguish the two steps: IPC and assignment.

### Exercise M — Child exit status

Have the grandchild return status 7 instead of 0 in a lab copy; observe how child and parent handle it. Why must you not use a `| cat` pipeline to confirm the original status?

### Exercise N — PowerShell `$env:` and `$script:`

In PowerShell 7+, set `$env:LAB_TRACE=P1` and `$script:ChildLocal=x`; spawn a child `pwsh`. What does the child see and why? Do not dot-source the lab file.

### Exercise O — PowerShell child mutating variable

Using the PowerShell lab, predict `parent-after` and `grandchild`. Why does `-NoProfile` not block `LAB_TRACE` inheritance?

### Exercise P — PowerShell executable path

Why does the lab use `Join-Path $PSHOME ...` instead of calling `pwsh` from `PATH` at each generation? What risks remain even with an absolute path?

### Exercise Q — PowerShell `ProcessStartInfo`

Design a child test with environment `LAB_TRACE=override` without changing P. What will G receive if C changes nothing, and what if C sets C2 before spawning?

### Exercise R — CMD `setlocal`

In Windows CMD, how does `setlocal` protect session P? Does it block the grandchild from seeing `LAB_CHILD_ONLY` set by C? Explain using the expected table.

### Exercise S — CMD `call` vs `cmd /C`

Replace the C spawn call with `call` in a copy. Why can the output mislead? How do you prove whether a new process was created?

### Exercise T — CMD delayed expansion

A variable contains `!` and a batch script enables delayed expansion. Why might printed results differ from the original data? When measuring inheritance, how do you ensure the parser does not alter the payload?

### Exercise U — Windows vs Linux key casing

On one OS, test keys `LAB_TRACE` and `lab_trace` with a launcher you control. Why can you not assume two distinct keys on Windows?

### Exercise V — SSH boundary

The local shell exports `LAB_TRACE=P1` and runs an SSH remote command. Why does the remote side not necessarily receive P1? List SSH environment configuration sources.

### Exercise W — CI steps

Step A exports `LAB_TRACE=P1`; step B uses a new shell process. Show when B does not see the variable and how official persistence mechanisms solve it.

### Exercise X — Container `docker exec`

A container app changes `LAB_TRACE` after startup; `docker exec sh` sees the old value. Why is this not necessarily an inheritance bug? From what context is the exec process created?

### Exercise Y — Secrets and child processes

A job has a deploy credential in its environment and runs an untrusted helper. Explain how a grandchild could read the credential. Design an environment allowlist and least-privilege account for the helper.

### Exercise Z — Capstone two-generation project

Design an automated test suite on **one** OS of your choice:

1. Specify P, C, G, and launcher paths.
2. P sets a nonempty key to P1 and a second key to be deleted.
3. C asserts it received P1 and the second key.
4. C changes P1→C2, deletes the second key, and adds a local-only key if supported by the shell.
5. G asserts it received C2 and the second key is absent.
6. P, after C exits, asserts it still has P1 and the second key.
7. Assert process boundaries or PIDs per OS appropriately.
8. Capture exit status before formatting stdout.
9. Do not print any secrets or environment dumps.
10. Create a negative case by removing export or overriding env at the launcher.
11. Add an empty vs unset test if the runtime supports it.
12. Test in a terminal, then compare against a profile-less CI/scheduler run.
13. Write a report distinguishing assumptions, observations, and causes.

**PASS criteria:** not merely “seeing a few lines of text,” but proving **two conditional inheritance edges**, **child mutations do not propagate back to the parent**, and **the role of exported environment vs shell/runspace-only variables**.

## 44. Practice report template

A concise report should contain:

| Field | Example information |
| --- | --- |
| OS, shell version | Linux + `/bin/sh` (verified implementation), or Windows + PowerShell 7. |
| Invocation | `sh ./env-generations.sh` / `pwsh -File ...` / CMD batch. |
| Process tree | P→C→G, with PIDs if the system allows observation. |
| State before spawn | P has TRACE=P1; REMOVE=parent-value. |
| Changes in C | TRACE=C2, REMOVE absent, local marker. |
| G observations | TRACE=C2, REMOVE absent, local marker per shell. |
| P after C exits | TRACE=P1, REMOVE=parent-value. |
| Exit status | 0 if all checks pass. |
| Evidence | Redacted output/demo markers and assertions. |
| Limitations | OS-specific semantics, startup/launcher/environment filtering. |

### 44.1. Separating observations from hypotheses

Write:

> “Grandchild printed `LAB_TRACE=C2`; because the child modified and exported the variable before spawning, the result is consistent with G receiving C's environment at creation time.”

Avoid writing:

> “Every process shares an environment and the grandchild sends changes back to the terminal.”

These two conclusions reflect different process models; only the first matches the lab evidence.

## 45. Self-assessment scale

| Criterion | Needs work | Proficient | Strong |
| --- | --- | --- | --- |
| Diagramming P→C→G | Confuses functions/subroutines with processes. | Distinguishes all three processes. | Explains snapshot semantics at each edge. |
| Exported variables | Cannot predict G. | Predicts P1→C2. | Identifies launcher override exceptions. |
| Unexported variables | Assumes all variables inherit. | Knows G does not receive them. | Compares POSIX, PowerShell, and CMD. |
| Mutations in C | Thinks P is mutated. | Proves P keeps P1. | Distinguishes stdout/IPC as explicit return path. |
| Test harness | Eyeballs output only. | Asserts stage/values and exit code. | Includes negative tests, avoids fixed PIDs and secret leaks. |
| Cross-platform | Applies Bash syntax across all OSes. | Chooses platform-appropriate lab. | Explains PowerShell/CMD differences. |
| Security | Uses real PATH/secrets. | Uses dummy markers and isolated processes. | Designs env allowlists for untrusted children. |

## 46. Lesson completion checklist

- [ ] Chose an interpreter/OS and verified its version.
- [ ] Saved scripts in a test directory you own.
- [ ] Used no real PATH or secret variables.
- [ ] Ran no untrusted scripts with elevated privileges.
- [ ] Diagrammed P→C→G accurately, without confusing it with two parallel children.
- [ ] P set value P1 and exported/placed it into the environment.
- [ ] C received P1 at startup.
- [ ] C changed it to C2 before spawning G.
- [ ] G received C2.
- [ ] C unset a key and G lacked that key.
- [ ] P after C still kept P1 and the key deleted in C.
- [ ] Tested shell-local/unexported variables where supported by the platform.
- [ ] Explained CMD `setlocal` and why `call` does not create a process.
- [ ] Distinguished PowerShell `$env:` from `$script:`/`$local:`.
- [ ] Checked exit status without letting pipelines mask errors.
- [ ] Used dummy data and did not dump the full environment.
- [ ] Recognized the effects of startup files, CI/SSH/container launchers.
- [ ] Wrote an observation report noting conclusion limits.

**Expected outcome:** learners no longer hold the misconception that export means “sharing variables across all processes”; can prove across two spawn edges that **a grandchild receives the environment supplied by the child at creation time**, while **the parent is not automatically modified by the child**; distinguish shell variables and exported environment in POSIX/Bash, `$env:` and runspace variables in PowerShell, and `set`/`setlocal`/`cmd /C` in CMD; know how to verify exit codes, use dummy data, handle exceptions caused by launchers, profiles, SSH, containers, and CI, and build reproducible tests without altering system configuration.