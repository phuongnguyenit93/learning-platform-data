# Diagnosing Unexported Variables or Out-of-Scope Modifications

You set `APP_MODE=testing`, run `echo "$APP_MODE"`, and see the right value, yet a child program reports missing configuration. You run `cd` inside a script, the script finishes, and the terminal is still in the old directory. You update `$env:PATH` in PowerShell, open another terminal window, and the new value is gone. A CI step sets a variable, yet the next step sees it as empty. These incidents are usually not caused by a typo in the command, but because **the variable was never placed into the environment of the process that needs it, or the modification occurred in the wrong scope**.

This lesson belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, and Bash–PowerShell differences for safe, testable automation. The direct topic is **"Diagnosing Unexported Variables or Out-of-Scope Modifications."** The lesson uses Bash/POSIX shells as a foundation, contrasts PowerShell and CMD, and extends to SSH, `sudo`, services, cron, containers, and CI.

> **Core idea:** Variables in the **current shell** are not necessarily in a **child process's environment**. Environment generally flows **from parent to child at process creation**, does not flow backward from child to parent, and does not auto-sync to other processes. "The variable is set" is meaningful only when you know **in which process, in which scope, whether it was exported, whether the child was already spawned, and who is reading it**.

## 1. Lesson Objectives

After completing this lesson, you can:

1. Distinguish shell variables, environment variables, function-local variables, and persistent user/machine-level variables.
2. Explain the roles of `export` in Bash, `$env:NAME` in PowerShell, and `set`/`setx` in CMD.
3. Identify errors where variables are not inherited, are overridden, are filtered, or change only inside a subshell.
4. Distinguish running a script in a new process from `source`/`.` to modify the current shell.
5. Verify a variable in the **exact consuming process** without printing an entire environment containing secrets.
6. Diagnose differences involving shell startup, PATH, working directory, quoting, pipelines, and command substitution.
7. Analyze boundaries introduced by `sudo`, SSH, cron, systemd, Task Scheduler, containers, and CI.
8. Write small, repeatable tests that do not alter machine-wide configuration.

Examples use non-secret test variables like `SCOPE_PROBE` or `APP_MODE`. Do not modify system PATH, user profiles, services, or user credentials just to practice the lesson.

## 2. Three-Layer Model: Shell -> Environment -> Child Process

```text
      Terminal A / Shell process (PID 101)
      +--------------------------------------+
      | shell variables                      |
      |   SCOPE_PROBE=hello  (unexported)    |
      | exported environment                 |
      |   PATH, HOME, LANG, ...              |
      +------------------+-------------------+
                         |
              fork+exec / spawn process
                         |
                         v
      +--------------------------------------+
      | Child process (PID 202)              |
      | receives environment entries         |
      | passed across by launcher            |
      | DOES NOT receive all shell variables |
      +------------------+-------------------+
                         |
                   child edits env
                         |
                         v
      +--------------------------------------+
      | Grandchild process (PID 303)         |
      | can inherit edited env from child    |
      +--------------------------------------+

      Shell process (PID 101) does not
      receive edits back from PID 202 / 303.
```

The diagram is a conceptual model: Unix typically uses process-creation mechanisms like `fork`/`execve`; Windows uses `CreateProcess` and separate environment blocks. A launcher can **construct a different environment** instead of passing every parent entry. The key rule is **one-way inheritance at process creation, not bidirectional sync**.

### 2.1. Shell Variables Are Internal Shell Data

```bash
# Run in a test Bash, non-sensitive variable:
SCOPE_PROBE='hello'
printf 'shell sees: %s\n' "$SCOPE_PROBE"
```

The shell knows the variable name and value. That **does not yet prove** any other process knows it.

### 2.2. `export` Marks a Variable for Child Environments

```bash
export SCOPE_PROBE
```

In Bash, `export` sets the export attribute on a shell variable. When Bash runs an external command, the corresponding entry is placed into the child process's environment per shell semantics.

### 2.3. A Child Cannot Modify Its Parent's Environment Normally

A script:

```bash
#!/usr/bin/env bash
SCOPE_PROBE='changed-in-child'
export SCOPE_PROBE
```

if run as a child program (`bash script.sh` or executing the script via shebang) cannot directly alter `SCOPE_PROBE` in the parent terminal. If you want to modify the current shell, execute **in the same shell** (e.g., `source`) or use a protocol for the parent to read and apply results safely.

### 2.4. Opening a New Terminal Does Not Create a Child of the Old Tab

A new terminal/tab may be spawned by the desktop app, terminal service, or another process launcher, not tab A's shell. Thus `export SCOPE_PROBE=hello` in tab A does not automatically appear in tab B.

## 3. Four States to Distinguish: Unset, Empty, Shell-Only, Exported

A variable can exist in different states:

| State | Readable by Current Shell? | Received by Normal Child Process? |
| --- | --- | --- |
| Absent (unset) | No, except fallback | No from this source |
| Present yet empty, unexported | Yes, value `""` | Usually no |
| Has value, unexported | Yes | Usually no |
| Has value and exported | Yes | Usually yes if launcher does not filter |
| Empty and exported | Yes, empty value | Has empty entry if launcher passes it |
| Set by child itself | Child has it | Parent does not get it |

### 3.1. Bash `-` and `+` in Parameter Expansion

```bash
unset SCOPE_PROBE
printf 'unset value: %s\n' "${SCOPE_PROBE-<unset>}"
printf 'unset presence: %s\n' "${SCOPE_PROBE+x}"

SCOPE_PROBE=''
printf 'empty value: %s\n' "${SCOPE_PROBE-<unset>}"
printf 'empty presence: %s\n' "${SCOPE_PROBE+x}"
```

Conceptual output:

```text
unset value: <unset>
unset presence:
empty value:
empty presence: x
```

`${NAME+x}` returns `x` if the variable is **set** (even empty), while `${NAME:-fallback}` uses the fallback when the variable is **unset or empty**. Do not substitute these two expressions interchangeably.

### 3.2. Checking Presence Is Not Checking Export

```bash
if [ "${SCOPE_PROBE+x}" = x ]; then
  printf 'set in this shell\n'
fi
```

This checks the **current shell's** variable. To know what a child receives, check inside an appropriate **child process**, such as `sh -c` with a sentinel as shown next.

### 3.3. Do Not Print the Whole Environment to Find One Name

`env` or `printenv` without arguments can print secrets, proxy credentials, tokens, and internal paths. For debugging, use a **non-sensitive dummy variable** and controlled checks.

## 4. Minimal Bash Test: Unexported vs Exported

Use a test Bash shell and modify only `SCOPE_PROBE`.

```bash
# Start from a clean state in a test shell:
unset SCOPE_PROBE

# Shell knows value yet not exported:
SCOPE_PROBE='shell-only'
printf 'parent: %s\n' "$SCOPE_PROBE"
sh -c 'printf "child: %s\n" "${SCOPE_PROBE-<unset>}"'

# Mark for export:
export SCOPE_PROBE
sh -c 'printf "child after export: %s\n" "${SCOPE_PROBE-<unset>}"'
```

Expected output on Bash + POSIX-compatible `sh`:

```text
parent: shell-only
child: <unset>
child after export: shell-only
```

**Explanation:** `sh -c` is a child program separate from the running Bash. It reads the environment passed into it. It cannot see a shell-only variable residing solely in the parent Bash's memory.

### 4.1. Checking with an External Command Instead of a Builtin

```bash
export SCOPE_PROBE='exported-test'
sh -c 'test "$SCOPE_PROBE" = exported-test'
printf 'child test exit=%s\n' "$?"
```

Bash `test` or `[` can be a shell builtin; what matters here is running the **`sh` child**, not `test` itself. Exit `0` shows the child received the expected test value.

### 4.2. A Variable Name Appearing Does Not Prove the App Uses It

A program may receive `SCOPE_PROBE` yet ignore it because it reads a config file, a CLI flag, a different variable name, or a wrapper overrides it. Diagnosis should conclude at the **consuming process's behavior**, not just "the child printed the right variable."

### 4.3. Case Where the Variable Was Already Exported Previously

If `SCOPE_PROBE` already had the export attribute earlier, reassigning:

```bash
SCOPE_PROBE='new-value'
```

does not necessarily clear the export attribute. That is why tests must `unset` a test name before verifying "unexported." Never run `unset PATH` or `unset HOME` in your working shell just to simulate.

## 5. Ways to Set/Export Variables in Bash

| Syntax | What Changes | Notes |
| --- | --- | --- |
| `NAME=value` | Current shell variable | Not guaranteed exported unless export attribute already set |
| `export NAME` | Sets export attribute | Exports current value if present |
| `export NAME=value` | Assigns and exports in current shell | Subsequent children typically inherit |
| `NAME=value command` | Environment for command invocation per shell rules | Not the same as permanent assignment in all contexts |
| `unset NAME` | Removes variable/attribute in current shell | Subsequent children do not receive from this source |
| `export -n NAME` | Clears export attribute in Bash | Shell variable value may remain |
| `readonly NAME` | Restricts reassignment/unset in shell | Does not create a security boundary for children |
| `declare -x NAME` | Bash-specific export declaration | Not POSIX sh syntax |

### 5.1. `export NAME=value` Is an Explicit Step

```bash
export APP_MODE='readonly'
```

Suitable when multiple child commands in the same shell need that variable. Yet broadly exporting everything can send secrets unintentionally to children that don't need them; for credentials, limit lifetime and recipients.

### 5.2. Assignment Immediately Before a Command

```bash
APP_MODE='dry-run' sh -c 'printf "%s\n" "$APP_MODE"'
```

The variable is supplied for **that command** per Bash/POSIX-like shell semantics. Do not mistakenly assume `APP_MODE='dry-run' sh -c ...` alters the parent shell or persists to the next command. For special builtins in POSIX shells, assignment rules differ; know the command kind.

### 5.3. Bash `export -n`: Value Remains, Yet Child Does Not Receive It

```bash
export SCOPE_PROBE='visible-to-child'
export -n SCOPE_PROBE
printf 'parent still: %s\n' "$SCOPE_PROBE"
sh -c 'printf "child now: %s\n" "${SCOPE_PROBE-<unset>}"'
```

This is a Bash capability; do not treat `export -n` as portable to every shell. In Bash, it removes the export attribute without necessarily deleting the variable's value.

### 5.4. A `readonly` Variable Still Is Not "System-Wide Shared"

`readonly NAME` in a shell prevents modification via corresponding shell mechanisms; it does not make `NAME` immutable across the entire OS. A child process has its own environment and can process or alter values per its own permissions/logic.

### 5.5. Using `env` for a Variable Scoped to One Subprocess

On systems with a compatible `env` utility:

```sh
env APP_MODE=readonly sh -c 'printf "%s\n" "$APP_MODE"'
```

`env` constructs the environment for the invoked program, yet option support, path lookup, and default variables depend on platform checks. `env APP_MODE=...` is not a way to modify already-running processes.

## 6. Why Prefix Assignment Differs from Long-Lived Export

A good diagnosis distinguishes **lifetime**:

```bash
unset SCOPE_PROBE

SCOPE_PROBE='only-for-this-command' sh -c 'printf "inside=%s\n" "$SCOPE_PROBE"'

printf 'after=%s\n' "${SCOPE_PROBE-<unset>}"
```

Typical output:

```text
inside=only-for-this-command
after=<unset>
```

This uses an external `sh` child. For Bash functions, special builtins, or other shells, assignment application and scoping can have exceptions. When writing portable scripts, do not extrapolate from one Bash test that all command kinds and all POSIX shells behave identically.

### 6.1. Lesson for Secrets and Config

There is no need to `export DB_PASSWORD` across an entire shell just so one command reads it, if the launcher/secret manager offers tighter scoping. Even so, variables passed through environment can still be read by the consuming process, its children, or logging systems per permissions; narrower scope does not by itself make environment secrets completely secure.

### 6.2. Quote to Prevent Turning Values into Multiple Arguments

```bash
APP_MODE='report mode'
export APP_MODE
sh -c 'printf "value=<%s>\n" "$APP_MODE"'
```

This preserves the space inside the value. Never concatenate untrusted values into `sh -c "$user_input"`: that is code-injection risk, **not** an export bug.

## 7. Running a Script as a Child Process vs `source`

This is one of the most common scope mistakes.

Suppose `demo.sh` contains:

```bash
#!/usr/bin/env bash
SCOPE_PROBE='from-script'
export SCOPE_PROBE
cd /tmp || exit 1
```

### 7.1. Running via `bash demo.sh`

```bash
# Example requires demo.sh to exist; test only in sandbox:
# bash ./demo.sh
# printf 'after=%s\n' "${SCOPE_PROBE-<unset>}"
# pwd
```

Bash spawns a new process to run the file. Changes to `SCOPE_PROBE` and `cwd` happen inside the script process and **do not modify the parent shell**. Even `export` inside the script only marks export for **children of the script** or subsequent commands within the script process.

### 7.2. Running via `source demo.sh` or `. demo.sh`

```bash
# Illustrative only: source affects the active shell!
# source ./demo.sh
# printf 'after=%s\n' "$SCOPE_PROBE"
# pwd
```

`source` (Bash) and `.` (POSIX-like shells) execute contents inside the **current shell environment** per shell rules. Therefore variables, `cwd`, shell options, functions, aliases, and traps can change directly in the calling session.

**Warning:** Never `source` an untrusted file or one with unknown side effects. It is **code execution**, not a safe `.env` data parser.

### 7.3. Running `./demo.sh` Also Usually Does Not Modify the Parent Shell

When kernel/shebang/permissions permit, running a script as an executable normally creates a child process. Running `./demo.sh` is not equivalent to `. ./demo.sh`, despite differing by only a dot and a space.

### 7.4. When Might `source` Be Appropriate?

Some workflows must alter the current shell, such as a virtual environment activation script or trusted shell integration. In those cases `source` is the right **scope**; still, review the script, understand which variables/paths/traps change, and know how to revert. If you only want to supply config to an app, use a file parser/arguments/launcher instead of sourcing.

### 7.5. `exit` in a Sourced Script Can Exit the Calling Shell

A file containing `exit 1` when run as a child process normally terminates the script process. When that file is sourced into an interactive shell, `exit` can close the **entire current shell**. Never test sourcing an unreviewed script directly in your working terminal.

## 8. Function Scope and `local` in Bash

Bash functions run in the current shell environment in many cases, yet `local`/`declare` and invocation patterns can limit where variables live.

### 8.1. Variables Inside a Function Without `local`

```bash
unset SCOPE_PROBE
change_global() {
  SCOPE_PROBE='from-function'
}
change_global
printf 'after=%s\n' "$SCOPE_PROBE"
```

In Bash, assigning inside a function without `local` can modify a visible outer-scope variable or create a global shell variable. This differs from a script executed in a **child process**.

### 8.2. Using `local` to Restrict Lifetime

```bash
unset SCOPE_PROBE
change_local() {
  local SCOPE_PROBE='inside-function'
  printf 'inside=%s\n' "$SCOPE_PROBE"
}
change_local
printf 'outside=%s\n' "${SCOPE_PROBE-<unset>}"
```

Expected output:

```text
inside=inside-function
outside=<unset>
```

`local` is not standard POSIX `sh` syntax, though many other shells have similar extensions. For cross-shell scripts, verify the target interpreter.

### 8.3. `local` and `export` Can Apply Together

```bash
inspect_local_export() {
  local SCOPE_PROBE='function-child'
  export SCOPE_PROBE
  sh -c 'printf "child=%s\n" "$SCOPE_PROBE"'
}
inspect_local_export
```

Children spawned **while the function runs** can receive the exported local variable. When the function returns, the local binding ends; do not treat it as permanently registered for the terminal.

### 8.4. Bash Dynamic Scoping Warrants Attention

Bash local variables use dynamic scoping across nested function calls. A child function can read/modify the caller's local binding if names collide and it does not declare its own `local`. This can cause a variable to "change in the wrong scope" unrelated to `export`.

```bash
outer() {
  local SCOPE_PROBE='outer'
  inner() { SCOPE_PROBE='inner-changed'; }
  inner
  printf 'outer now=%s\n' "$SCOPE_PROBE"
}
outer
```

Avoid generic colliding variable names in shell libraries; consider passing arguments, return values, or a namespacing convention.

### 8.5. `declare` Inside Functions Also Follows Bash Semantics

Bash `declare` called inside a function normally creates local variables unless appropriate options are used. If the author intended a global variable, this can be why the value "disappears" after the function finishes. `declare -g` is Bash-specific and requires checking side effects when used.

## 9. Subshells: Changes Are Confined to the Child Process/Environment

Bash/POSIX-like shells use parentheses to create a **subshell environment**:

```bash
SCOPE_PROBE='before'
(
  SCOPE_PROBE='inside-subshell'
  printf 'inside=%s\n' "$SCOPE_PROBE"
)
printf 'outside=%s\n' "$SCOPE_PROBE"
```

Output:

```text
inside=inside-subshell
outside=before
```

Although implementations may optimize away actual process creation in certain cases, the semantics that **shell mutations do not leak back to the enclosing shell** is what matters.

### 9.1. Curly Braces Are Not a Subshell by Default

```bash
SCOPE_PROBE='before'
{ SCOPE_PROBE='changed-in-current-shell'; }
printf '%s\n' "$SCOPE_PROBE"
```

`{ list; }` is a command group running in the **current shell environment** per shell grammar. Thus variables can change in the caller. Syntax requires proper spaces and separators; do not confuse it with expression braces from other languages.

### 9.2. CWD Has Similar Scoping

```sh
(
  cd /tmp || exit 1
  pwd
)
pwd
```

`cd` inside a subshell does not alter the parent shell's `cwd`. This is often used to keep the working directory stable when script logic needs to work temporarily in another folder.

### 9.3. Do Not Use `export` to "Push" Variables Back Up

```bash
unset SCOPE_PROBE
(
  export SCOPE_PROBE='child-value'
)
printf 'parent=%s\n' "${SCOPE_PROBE-<unset>}"
```

`export` only determines variables passed to children of the **subshell**, creating no channel to update the parent. If an app needs to return results, use stdout, files, IPC, or return status per designed contract.

## 10. Command Substitution `$(...)` Changes Scope

Command substitution normally runs commands inside a subshell environment and substitutes stdout output into the expression position.

```bash
SCOPE_PROBE='outer'
value="$(
  SCOPE_PROBE='inner'
  printf '%s' "$SCOPE_PROBE"
)"
printf 'result=%s\n' "$value"
printf 'parent=%s\n' "$SCOPE_PROBE"
```

Output:

```text
result=inner
parent=outer
```

### 10.1. stdout Can Carry Data to Parent, Not Variable State

`value=$(some-command)` puts **output text** into the caller's variable when the shell processes substitution, rather than syncing child variables. If multiple fields are needed, use an output format with clear framing/escaping instead of printing hard-to-parse lines.

### 10.2. Trailing Newlines Can Be Stripped

In POSIX-like command substitution, trailing newline characters in stdout are stripped per shell rules. Never use `$(...)` to carry binary data or text where trailing newlines are mandatory data.

### 10.3. NUL Bytes and Child Failures

Normal shell variables cannot store NUL bytes intact. Exit status inside substitution can be masked by surrounding commands/assignments depending on context. If a command can fail, decide where to capture status instead of only reading the output variable and assuming success.

### 10.4. `source` Inside `$(...)` Still Does Not Modify Parent

```bash
# Illustrative: even a sourced file runs inside the environment
# of the command substitution and does not pass shell changes back up.
# result=$(source ./trusted-settings.sh; printf '%s' "$SCOPE_PROBE")
```

Do not use "source inside substitution" as a way to update parent variables; it only extracts **stdout**, not state changes.

## 11. Pipelines and Subshells: Why Does `while read` Lose Variables?

A classic confusing example:

```bash
count=0
printf '%s\n' alpha beta gamma | while IFS= read -r line; do
  count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

In many Bash configurations, pipeline components run in subshells, so `count` in the `while` loop changes **only in the subshell**. The parent still prints `0`.

### 11.1. Do Not Conclude Every Shell Always Returns `0`

Bash has the `lastpipe` option under suitable conditions; some other shells run the last pipeline segment in the current shell. Thus this is an issue of **portability and shell settings**. Check the actual shell/version/options rather than relying on one example on someone else's machine.

### 11.2. Process Substitution in Bash

```bash
count=0
while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta gamma)
printf 'count=%s\n' "$count"
```

In Bash, process substitution `<(...)` provides an input source for the `while` loop, while the loop itself runs in the current shell under this syntax. Thus `count` is typically preserved. **`<(...)` is not POSIX sh syntax.**

### 11.3. Input Redirection from a File in POSIX sh

```sh
count=0
while IFS= read -r line; do
  count=$((count + 1))
done < ./input.txt
printf 'count=%s\n' "$count"
```

When the test file exists and has read permissions, the `while` loop avoids a pipeline for stdin and can keep variable updates in the enclosing shell. Do not create/overwrite real files just to test the example.

### 11.4. Exporting a Variable Inside a Pipeline Loop Does Not Change the Parent

`export COUNT` inside a child loop only marks export for child commands of that loop. It does not overcome the subshell boundary. To bring aggregates back to the parent, design stdout/temporary data or avoid subshells per target shell.

## 12. Arrays, Functions, and Aliases Cannot Be "Exported" Like Simple Strings

### 12.1. Bash Arrays Are Not POSIX Environment Variables

```bash
items=('alpha' 'beta')
printf '%s\n' "${items[@]}"
```

A Bash array does not pass intact through a POSIX `NAME=value` environment. Do not `export items` expecting a child `sh` to receive an equivalent Bash array; serialize using a contracted format or pass arguments.

### 12.2. Shell Functions Are Not Generic Executables

Bash has mechanisms to export functions in its own format, yet they are not portable to POSIX sh, PowerShell, or other applications. Exported shell functions also have a history of security risks when parsers/runtimes process untrusted environments. Never use exported functions across untrusted boundaries as an API mechanism.

### 12.3. Aliases Are Internal Shell Information

```bash
alias ll='ls -l'
```

Aliases are normally shell syntax expansion rather than process environment entries. A child `sh` does not automatically inherit the parent Bash's `ll` alias. Specify explicit executables/arguments instead of relying on interactive terminal aliases.

### 12.4. Bash Shell Options and Traps Are Not "Exported" Like Data

Options like `set -e`, `pipefail`, `shopt`, or `trap` belong to shell state, not merely an environment string every shell syncs automatically. Certain Bash variables like `SHELLOPTS` can affect child Bash per specific rules, yet are not a general mechanism to sync shell state and pose risks when received from untrusted sources.

## 13. `exec` and Process Replacement

In POSIX-like shells, `exec command` normally replaces the current shell process with `command` instead of spawning a child and waiting.

```sh
# Illustrative, DO NOT run in a terminal you want to keep:
# exec /usr/bin/printf '%s\n' 'replaced shell'
```

### 13.1. Why Does `exec` Not Help Update the Parent?

A process replaced by a new executable still receives environment passed per `exec` rules; the parent of that process does not get its environment updated in reverse. `exec` is not a variable-return channel.

### 13.2. `exec` Can Terminate Your Terminal/Session

If run directly in a login shell or terminal, the shell is replaced and may exit as soon as the command completes. Use only in scripts/entrypoints when you understand the lifecycle and have permission.

### 13.3. `exec` Is Useful for Container Entrypoints

A container wrapper can configure the environment and then `exec` the application so the main process receives signals and proper lifecycle handling, yet you must still control variable sources and file/code paths. Never use `exec` as a workaround for an export bug before determining scope.

## 14. PowerShell Has Two Separate Scope Systems to Keep Apart

In PowerShell, regular PowerShell variables (e.g., `$SCOPE_PROBE`) and **environment variables** (e.g., `$env:SCOPE_PROBE`) are not the same thing.

```powershell
$SCOPE_PROBE = 'PowerShell-variable'
$env:SCOPE_PROBE = 'process-environment'

Write-Output "PowerShell variable: $SCOPE_PROBE"
Write-Output "Environment: $env:SCOPE_PROBE"
```

A native executable launched from PowerShell normally inherits the **process environment**, not automatically receiving the PowerShell variable `$SCOPE_PROBE`.

### 14.1. Scope and Lifetime Table

| Syntax/Source | Primary Scope | Do Native Child Processes Auto-Receive It? |
| --- | --- | --- |
| `$value` | Current PowerShell scope | No, not as an env entry |
| `$local:value` | Local scope in PowerShell | No |
| `$script:value` | Script scope per PowerShell rules | No |
| `$global:value` | Global scope in session/runspace | No |
| `$env:VALUE` | PowerShell process environment | Usually yes if launcher inherits |
| `[Environment]::SetEnvironmentVariable(...,'Process')` | Process environment | Usually yes for children |
| `[Environment]::SetEnvironmentVariable(...,'User')` on Windows | Stored user value per OS mechanism | Does not auto-modify current process |
| `[Environment]::SetEnvironmentVariable(...,'Machine')` on Windows | Machine-level value, requires appropriate privilege | Does not update all running processes |

### 14.2. Why Doesn't `$SCOPE_PROBE = ...` Change `$env:SCOPE_PROBE`?

`$SCOPE_PROBE` belongs to the PowerShell variable namespace. Meanwhile `$env:SCOPE_PROBE` accesses the Environment provider holding entries the process can pass to children. They are **two distinct stores** despite sharing a display name.

### 14.3. Inspecting Both Without Printing Secrets

```powershell
$SCOPE_PROBE = 'ps-value'
$env:SCOPE_PROBE = 'env-value'

Write-Output ('normal variable present: ' + [bool](Get-Variable -Name SCOPE_PROBE -ErrorAction SilentlyContinue))
Write-Output ('environment entry present: ' + (Test-Path Env:SCOPE_PROBE))
```

Two existence checks do not tell you which value wins in an application. For variables that may contain secrets, never call `Get-Variable` and print the whole object/value to logs.

### 14.4. Child Processes Do Not See Regular Global PowerShell Variables

`$global:SCOPE_PROBE = 'x'` makes PowerShell scopes in the same session see the variable via scope resolution, yet a native process or a new PowerShell process does not automatically receive it as an environment entry. Adding the `global:` prefix does not replace `$env:`.

## 15. PowerShell `local`, `script`, `global`, and Function Scope

In PowerShell, variable scoping generally follows name lookup from the current scope to parent scopes. Functions create their own scope when called normally.

### 15.1. Function Assigning a Variable Without Prefix

```powershell
$SCOPE_PROBE = 'outer'
function Test-LocalAssignment {
    $SCOPE_PROBE = 'inside-function'
    Write-Output "inside=$SCOPE_PROBE"
}
Test-LocalAssignment
Write-Output "outside=$SCOPE_PROBE"
```

Conceptual output:

```text
inside=inside-function
outside=outer
```

An assignment inside a function normally creates/updates a binding in **function scope** unless another target modifier is used, without modifying the caller's binding under the misconception "functions share one shell."

### 15.2. Deliberately Modifying `$script:` or `$global:`

```powershell
$script:SCOPE_PROBE = 'script-owned'
function Set-ScriptProbe {
    $script:SCOPE_PROBE = 'changed-in-script-scope'
}
Set-ScriptProbe
Write-Output $script:SCOPE_PROBE
```

`$script:` applies within script/module contexts; `$global:` is the session/runspace global scope. Do not use them to "fix everywhere" when a value should be returned via output/return value: mutating global state makes code hard to test and risks collisions across libraries.

### 15.3. Function Output Is Not Caller Mutation

PowerShell functions can emit objects to the pipeline for the caller to capture:

```powershell
function Get-Mode {
    'readonly'
}
$APP_MODE = Get-Mode
```

This is **explicit data return**. For sharing a result, it is generally far easier to maintain than a function silently mutating a `global:` variable unknown to the caller.

### 15.4. Dot-Sourcing in PowerShell

```powershell
# Illustrative only with a trusted script:
# . ./trusted-config.ps1
```

A dot + space **dot-sources** the script into the active scope, allowing variables/functions to persist after the script finishes. Conversely:

```powershell
# Calling a script like a command:
# & ./trusted-config.ps1
```

`&` is the call operator; the script runs under PowerShell invocation/scoping rules, meaning the script's local variables do not update the caller. **Dot-sourcing executes code**, and does not turn a config file into safe data.

### 15.5. `$private:` Is Not an Environment Variable

PowerShell has the `private:` scope modifier restricting visibility across child scopes per PowerShell semantics. It creates no OS/process-boundary protection and does not alter process permissions. Never use `private:` as a substitute for secret management.

## 16. PowerShell `$env:` and Child Inheritance

### 16.1. Setting in the Current PowerShell Process

```powershell
$env:SCOPE_PROBE = 'child-visible'
Write-Output $env:SCOPE_PROBE
```

A new child process created by PowerShell typically inherits that variable unless the launcher constructs its own environment.

### 16.2. Test with a PowerShell 7 Child When `pwsh` Exists

```powershell
# Test only if pwsh is installed and path verified:
$env:SCOPE_PROBE = 'from-parent-ps'
& pwsh -NoProfile -Command 'Write-Output $env:SCOPE_PROBE'
```

Expected output is `from-parent-ps`. This example requires the `pwsh` executable on PATH; Windows PowerShell 5.1 normally has `powershell.exe`, not `pwsh` by default.

### 16.3. Child Editing `$env:` Does Not Modify Parent

```powershell
$env:SCOPE_PROBE = 'parent-value'
& pwsh -NoProfile -Command '$env:SCOPE_PROBE = "child-value"; Write-Output $env:SCOPE_PROBE'
Write-Output "parent=$env:SCOPE_PROBE"
```

Conceptual output:

```text
child-value
parent=parent-value
```

The child is a separate process. When the child exits, the parent PowerShell's environment retains its own value.

### 16.4. Deleting Environment Variables Depends on Version

Assigning `$env:NAME = $null` or an empty string has important differences across PowerShell versions, notably PowerShell 7.5 vs older releases. Do not rely on one "assign empty to unset" idiom across every version. On appropriate PowerShell/.NET, you can use `[Environment]::SetEnvironmentVariable('SCOPE_PROBE', $null, 'Process')` to remove a process entry per API semantics and verify via `Test-Path Env:SCOPE_PROBE`.

### 16.5. `Start-Job` and Runspaces Differ from the Current Session

PowerShell background jobs can run in separate processes/runspaces; PowerShell variables may not be present automatically like in the caller, while environment inheritance depends on how the job is created. `Start-ThreadJob` or `ForEach-Object -Parallel` have different semantics from process jobs and vary across versions. To pass inputs, use `-ArgumentList`, `$using:` in supported contexts, or explicit process environments, then measure inside the actual job.

## 17. `Process`, `User`, and `Machine` Environments on Windows

Windows stores environment values at process/user/machine levels, yet **a process environment is a snapshot created at process startup**, not an auto-refreshing live view.

### 17.1. Setting a Variable in Process

```powershell
[Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'session-only', 'Process')
[Environment]::GetEnvironmentVariable('SCOPE_PROBE', 'Process')
```

This modifies the **current process**. New children can inherit that entry, yet already-running desktop apps and services do not auto-update.

### 17.2. User/Machine Settings Are Persistent Changes, Not Global Broadcasts

On Windows, the API supports:

```powershell
# Illustrative persistent API, DO NOT run just to practice:
# [Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'user-setting', 'User')
# [Environment]::SetEnvironmentVariable('SCOPE_PROBE', 'machine-setting', 'Machine')
```

`User`/`Machine` persist environment settings via the OS mechanism (typically Registry on Windows), requiring appropriate permissions. They do not alter the environment block of currently running processes; a new process spawned by a **launcher still holding an old environment** may also inherit the old snapshot.

### 17.3. A New Terminal May Not Read the Registry Directly

A newly opened terminal may inherit the environment of Windows Explorer or a running terminal host process. Environment-change notifications and launcher/app behavior govern when new values take effect. Never promise "editing User PATH makes every new tab see it immediately" without measuring where the launcher gets its environment.

### 17.4. Prefer Testing Process-Scoped Variables

Modifying User/Machine PATH can affect many applications and require restarts. To test export issues, set `SCOPE_PROBE` only in your test PowerShell process; if permanent settings must change for an app, follow separate administrative procedures.

## 18. PowerShell Profiles Do Not Automatically Apply to Every Process

`$PROFILE` points to profile script paths matching host/current-user/all-users per PowerShell rules. Profiles can set aliases/functions, `$env:PATH`, or modules in sessions where profiles load.

### 18.1. Profile Running in Terminal Does Not Mean CI/Service Reads It

`powershell.exe -NoProfile` or `pwsh -NoProfile` intentionally skips normal profile loading. CI runners may also run `-NonInteractive` or a different host. Placing job configuration solely inside a personal profile creates hard-to-reproduce failures.

### 18.2. Profiles Between Windows PowerShell and PowerShell 7 Can Differ

The two editions have different paths/module ecosystems/encodings and runtime semantics. A script tested in Windows Terminal PowerShell 7 does not prove Task Scheduler running `powershell.exe` will have the same `$env:PATH` and modules.

### 18.3. Do Not Dot-Source Untrusted Profiles to Fix Errors

Profile scripts have permission to run code in your session. If a file comes from an unreviewed source, diagnostics must verify code provenance/permissions before loading, rather than testing under admin privileges.

## 19. `Start-Process`, Terminal Apps, and Inherited Environments

A PowerShell script launching a child via `& executable`, `Start-Process`, .NET `ProcessStartInfo`, or scheduler APIs can create **different environments** depending on version and flags.

### 19.1. Do Not Assume `-Environment` Exists in Every PowerShell

Newer PowerShell versions support configuring `Start-Process` environments via dedicated options; Windows PowerShell 5.1 lacks the same parameter set. When writing cross-version scripts, check `Get-Command Start-Process -Syntax` and target runtime docs rather than copying 7.x options to 5.1.

### 19.2. `UseNewEnvironment` Is Not a Universal "Copy Latest Environment"

On Windows, some process-launch modes construct an environment from machine defaults rather than the current process's environment. That can drop User variables or path changes set in the caller. Identify the exact API/flags when diagnosing missing variables in children.

### 19.3. Remote Process Environments Do Not Auto-Change After Launch

When PowerShell starts a remote process (WinRM/SSH/service control), the final environment is dictated by the remote launcher and security settings; it is not a wholesale copy of the local PowerShell's environment block.

### 19.4. Log Environment in the Actual Child When Investigating

If an app fails, run an appropriately authorized diagnostic command inside **the exact action/runspace/worker**, instead of printing `$env:SCOPE_PROBE` in an interactive tab. To protect secrets, use sentinels or presence-only checks.

## 20. CMD `set` Is the Environment of the Current CMD Process

In Windows CMD, `set` views/sets the environment of the `cmd.exe` process.

```bat
@echo off
set "SCOPE_PROBE=cmd-session"
echo %SCOPE_PROBE%
```

This is illustrative batch code. Typed in an interactive CMD window, the variable affects that CMD process and subsequently spawned child processes. It does not alter another PowerShell tab or machine-wide settings.

### 20.1. Why Write `set "NAME=value"`?

This quoting avoids accidentally including trailing spaces after the value when writing in batch files. The quotes wrap the `NAME=value` pair per CMD `set` syntax; it is not POSIX shell quoting.

### 20.2. `set` Is Not POSIX `set`

POSIX shell `set` manages positional parameters/shell options and can print variables, whereas CMD `set` mainly manipulates the environment. Sharing a name does not mean sharing semantics. Never copy `set VAR=value` from CMD to Bash.

### 20.3. Child `cmd /C` Receives a Snapshot and Exits

```bat
@echo off
set "SCOPE_PROBE=parent-cmd"
cmd.exe /D /C "set SCOPE_PROBE=child-cmd"
echo %SCOPE_PROBE%
```

`/D` disables CMD AutoRun commands for the child per Windows CMD behavior; `/C` runs the command and exits. The parent CMD still holds `SCOPE_PROBE=parent-cmd`, receiving no edits back from the child process.

### 20.4. Batch Scripts in the Same CMD Can Modify Caller Variables

When running a batch file via standard CMD mechanisms, the script may execute inside the current `cmd.exe`/batch call chain and affect its environment unless bounded by `SETLOCAL`. This differs from typical Unix executable scripts. In batch-to-batch control flow, `CALL` is needed to return to the parent batch after a child batch per CMD rules.

### 20.5. Do Not Confuse `set` with Updating Windows User PATH

CMD `set "PATH=..."` modifies the current CMD environment. It does not write User/Machine registry PATH and does not update running services. Altering PATH in the current process can shadow executables; use `SCOPE_PROBE` to practice instead of editing real PATH.

## 21. CMD `SETLOCAL` and `ENDLOCAL` Limit Batch Scope

In batch files, `SETLOCAL` begins a local environment scope for subsequent edits; `ENDLOCAL` ends that scope per CMD semantics.

```bat
@echo off
set "SCOPE_PROBE=outer"
setlocal
set "SCOPE_PROBE=inner"
echo inside=%SCOPE_PROBE%
endlocal
echo outside=%SCOPE_PROBE%
```

Typical output:

```text
inside=inner
outside=outer
```

### 21.1. `SETLOCAL` Keeps Batch Files from "Polluting" the Caller Environment

A setup script can temporarily adjust PATH/variables to run commands and restore them when the scope ends. However, children spawned **inside** `SETLOCAL` still inherit the active scope's environment.

### 21.2. `SETLOCAL` Does Not Create a Security Sandbox

The batch still holds the account's filesystem/network privileges; `SETLOCAL` only scopes environment changes and certain CMD settings. Do not treat it as a barrier preventing untrusted code from reading secrets or invoking executables.

### 21.3. Batch File Exit Can Implicitly Close Local Scopes

CMD normally cleans up open `SETLOCAL` scopes when a batch file terminates. Still, avoid relying on obscure quirks to pass variables back to callers. Use a clean interface and test in the batch context.

### 21.4. Passing Values Across `ENDLOCAL` Requires Understanding Expansion Timing

Patterns like `endlocal & set "VAR=..."` rely on CMD percent expansion happening before the command group executes. This trick breaks easily if values contain `%`, `!`, `&`, or special characters. For critical automation, prefer output files/protocols or script structures with explicit scopes/arguments, never interpolating untrusted data into CMD command strings.

## 22. CMD `%VAR%` and Delayed Expansion: Variable Not Lost, Just Read at the Wrong Time

A very common bug: updating a variable inside a parenthesized block and then reading `%VAR%`, yet seeing the old value.

### 22.1. Example Without Delayed Expansion

```bat
@echo off
set "SCOPE_PROBE=before"
(
    set "SCOPE_PROBE=after"
    echo inside block=%SCOPE_PROBE%
)
echo after block=%SCOPE_PROBE%
```

In CMD batch, `%SCOPE_PROBE%` inside a block can be expanded when the **entire block is parsed**, before `set ...=after` executes. Thus `inside block` may print `before` even though the value changed.

### 22.2. Using Delayed Expansion Deliberately

```bat
@echo off
setlocal EnableDelayedExpansion
set "SCOPE_PROBE=before"
(
    set "SCOPE_PROBE=after"
    echo inside block=!SCOPE_PROBE!
)
endlocal
```

`!SCOPE_PROBE!` is expanded at execution time per delayed expansion semantics. Be cautious: `!` inside **real data** can be altered/stripped if handled improperly when delayed expansion is enabled.

### 22.3. Distinguishing Expansion Bugs from Export Bugs

CMD `set` already modified the environment in the same process. If `echo %VAR%` prints the old value inside a block, that is usually **CMD parser variable-expansion timing**, not an unexported variable.

### 22.4. `%ERRORLEVEL%` Suffers the Same Pitfall

When reading exit status inside grouped blocks, `%ERRORLEVEL%` can expand early. CMD also provides `if errorlevel N` with threshold-comparison semantics different from `if "%ERRORLEVEL%"=="N"`; review the flow's contract and handle failures per exact batch rules.

## 23. `setx` Differs from `set` and Does Not Modify the Running CMD

`setx` is a Windows command to persist environment settings at user/machine scope in supported cases. It is **not the same** as `set` for the current CMD process.

### 23.1. Do Not Use `setx` to Test a Temporary Variable

```bat
rem Illustrative only to recognize, DO NOT run on an active machine:
rem setx SCOPE_PROBE permanent-value
```

`setx` can affect subsequently spawned processes, while the current process will not see the change. It does not solve an already-running script needing a variable **immediately**.

### 23.2. Specifically Avoid Arbitrary `setx PATH ...`

Manipulating persistent PATH can break user/machine lookups, alter binary precedence, or introduce untrusted directories into the search path. Different versions/platforms may also impose value limits/truncation. When editing PATH, follow managed procedures and inspect existing data rather than running an automated CMD one-liner to "fix missing export."

### 23.3. New Processes Can Still Inherit Old Environments

An application launcher or Windows service running before `setx` wrote the registry can continue spawning children with the old environment block. Therefore "saved in User variables" does not equal "current job received it."

### 23.4. Re-Read Inside the Target Process

If a user setting was changed intentionally, verify inside a **new process created by the mechanism production uses**: Task Scheduler service, IDE, terminal host, Explorer-launched app, etc. Do not take output from another CMD tab as absolute proof.

## 24. Quick Comparison Across Bash, PowerShell, and CMD

| Goal | Bash/POSIX-like | PowerShell | CMD |
| --- | --- | --- | --- |
| Interpreter-local variable | `NAME=value` | `$name = 'value'` | Environment via `set` |
| Variable for children | `export NAME=value` | `$env:NAME = 'value'` | `set "NAME=value"` |
| Single external command only | `NAME=value command` | Build child env / save and restore per version | `cmd /C "set ... & command"` with verified quoting |
| Read value | `"$NAME"` | `$env:NAME` or `$name` by scope | `%NAME%` |
| Check unset | `${NAME+x}` | `Test-Path Env:NAME` for env | `if defined NAME ...` |
| Source/same scope | `. script.sh`; Bash `source` | `. script.ps1` | Batch invocation/`CALL` and `SETLOCAL` rules |
| Subprocess scope | `( ... )`, `bash script.sh` | `pwsh -Command ...`, `Start-Process` | `cmd /C ...` |
| Function-local scope | Bash `local` | PowerShell local function scope | `SETLOCAL` in batch |
| Persistent User setting | Usually via login/OS config, no single universal command | Windows `SetEnvironmentVariable(...,'User')` | `setx` when permitted |
| Common pitfalls | Subshells, pipelines, export | `$name` vs `$env:name`, script/global scope | Percent expansion before execution |

### 24.1. There Is No Cross-OS Universal `export` Command

`export NAME=value` is POSIX-like shell syntax, not PowerShell/CMD. `setx` is not the Windows version of `export`: one saves persistent settings, while the other marks a variable for child environments in a shell.

### 24.2. Right Fixes Must Target the Consuming Process

Reading variable names with `printenv` in local Bash, `$env:NAME` in a PowerShell tab, or `set` in CMD does not prove an application launched by cron, a service, or CI received the right value. Always measure **at the real process boundary**.

### 24.3. Identify the Shell Before Copying Examples

PowerShell invoking `sh` in WSL/Git Bash, CMD invoking `powershell.exe`, and Bash invoking `pwsh` are **process transitions**, each having environment inheritance/argv/encoding and permission effects. Do not translate syntax merely by swapping `$` for `%`.

## 25. SSH: Local Export Does Not Mean Remote Received the Variable

A variable may be exported in a local terminal, yet `ssh user@host command` usually runs the command in a **remote session whose environment is constructed by sshd/server**.

### 25.1. Three Places Easily Misunderstood

```text
Local Bash
   |
   +-- SCOPE_PROBE=hello (shell-only)
   |
   +-- export SCOPE_PROBE
          |
          v
SSH client process
   |
   +-- SendEnv/SetEnv requested forwarding?
          |
          v
SSH server (AcceptEnv policy)
   |
   +-- Is the name permitted?
          |
          v
Remote shell / command
   |
   +-- Did profile/PAM/wrapper override?
          |
          v
Remote application
```

These are **multiple control gates**, not a single `export` that does everything.

### 25.2. OpenSSH `SendEnv` and `AcceptEnv`

In OpenSSH, client `SendEnv` selects variable names from the local environment to propose sending, and `SetEnv` proposes explicit name/value pairs; server `AcceptEnv` selects names permitted per policy. Never open `AcceptEnv *` on production just to fix one test variable.

### 25.3. Assigning Variables Inside a Remote Command Is a Different Mechanism

```sh
# Illustrative only, run only if you have an authorized host:
# ssh reporter@trusted-host 'SCOPE_PROBE=readonly sh -c '"'"'printf "%s\n" "$SCOPE_PROBE"'"'"''
```

The nested quotes show data is processed multiple times by local and remote parsers. In the remote POSIX shell, `SCOPE_PROBE=readonly` before `sh` **sets the command's environment on the remote host**, not an SSH env-forwarding request. With local or remote PowerShell/CMD, syntax differs.

### 25.4. Checking Without Printing the Whole Remote Environment

```bash
# Local Bash + remote POSIX shell sample, authorized hosts only:
# ssh -T reporter@trusted-host \
#   'printf "remote=%s\n" "${SCOPE_PROBE-<unset>}"'
```

If output is `<unset>`, that alone does not tell whether the variable was dropped at client `SendEnv`, server `AcceptEnv`, shell startup, or a wrapper. Verify **each hop**.

### 25.5. `TERM` Is a Special Case

OpenSSH typically handles `TERM` specially when allocating a pseudo-terminal, unlike arbitrary environment requests. Seeing `TERM` present does not imply `SCOPE_PROBE` will be forwarded or the server accepts all variables.

### 25.6. Do Not Use SSH Env Forwarding as a Default Secret Channel

SSH encrypts the transport, yet command lines, configs, logs, and process environments can expose data at endpoints. Forward only permitted names; use managed credential delivery for tokens/passwords.

## 26. `sudo` and `su`: Variables Can Be Filtered at the Privilege Boundary

A command runs fine in normal user Bash yet lacks variables after `sudo`:

```text
User shell (exported SCOPE_PROBE)
    |
    v
sudo / su policy
    |
    +-- env_reset / env_keep / secure_path / PAM...
    |
    v
Target account process
```

### 26.1. `sudo` Does Not Preserve the Whole Environment by Default

Sudoers policies commonly enable `env_reset` or enforce `secure_path`. Even if a variable is exported in the user shell, `sudo command` may not pass it to the target process.

### 26.2. `sudo -E` Is Not a Universal Fix

`-E` requests preserving the environment when policy allows. For variables like `PATH`, `PYTHONPATH`, `LD_*`, or startup hooks, keeping the entire environment across privilege elevation can let runtimes load untrusted code. Never use `sudo -E` to bypass policy; configure needed variables via approved mechanisms.

### 26.3. Diagnose Identity First, Environment Second

A test involving `sudo` requires granted permissions and must not demand interaction if the real job is non-interactive. Avoid full `sudo env` because it can expose secrets; compare **identity/selected sentinels** inside an authorized target command.

### 26.4. `su -` and `su` Can Create Different Environments

Login mode, target account, PAM, and implementation affect `HOME`/PATH/profiles. Never infer identical behavior across all systems solely from the `-` flag. Measure the exact account and mode the application uses.

## 27. Cron and Schedulers: Later Processes Do Not Receive Terminal Exports

A cron daemon or scheduler service typically exists **independently of user terminals**. When scheduled time arrives, it spawns processes with environments built from scheduler configuration.

### 27.1. Why Does `export` in a Terminal Not Change a Cron Job?

```text
Terminal A (export APP_MODE=report) -- X --> Running cron daemon
                                              |
                                              v
                                        Cron job process
```

Cron is not a child spawned from Terminal A after `export`. For a job to have `APP_MODE`, configure the environment at the **job launcher**, a trusted wrapper script, or the application's config source.

### 27.2. Crontab Environment Assignments Are Not a Bash Profile

Some cron implementations allow declaring variables on separate lines:

```cron
# Illustrative, do not edit real crontabs:
APP_MODE=readonly
# 0 2 * * * /opt/app/bin/report.sh
```

Cron's parsing/expansion differs from Bash: do not assume `PATH=$HOME/bin:$PATH` expands with shell semantics. Keep paths explicit and check the running cron implementation.

### 27.3. `SHELL` in Crontab and Script Shebang

Cron may use `/bin/sh` to parse the command field while the script has a different shebang. If the command field says `sh /opt/app/run.sh`, it may bypass a Bash shebang. This can masquerade as a variable/scope error because `export`/arrays/`local` syntax is processed by a different shell.

### 27.4. Cron Has Its Own `HOME`, PATH, and `cwd`

A script using `./config`, `python`, or `$HOME/.config` may look in different locations than an interactive terminal. Do not compare only one variable: measure **identity, PATH, `cwd`, and interpreter** inside the job when those affect output.

### 27.5. Output and Exit Codes Can Also "Disappear"

A cron job may succeed or fail while stdout/stderr go to mail/logs or get redirected. Never take "saw no echo" as proof a variable was unexported. Inspect scheduler logs, exit status, and output postconditions per granted permissions.

## 28. `systemd`: Environment Belongs to the Service Unit and Manager

A Linux `systemd` service typically receives an environment constructed by `systemd` from unit/manager settings and supported sources, **not automatically inheriting variables from the shell invoking `systemctl`**.

### 28.1. Service Control Commands Do Not Pass Environment to the App by Default

```sh
# Illustrative example only, do not run real restarts/starts:
# APP_MODE=readonly systemctl start report.service
```

`APP_MODE` in this example is passed only to the **local `systemctl` process** per POSIX assignment semantics. There is no promise the service receives `APP_MODE`.

### 28.2. Units Can Define Environment Explicitly

```ini
# Study config example; do not edit production units:
[Service]
Type=oneshot
User=appworker
WorkingDirectory=/opt/example
Environment="APP_MODE=readonly"
ExecStart=/opt/example/bin/report
```

The service app receives variables per unit/manager and systemd rules, subject to sandboxing and identity policies. `Environment=` is no guarantee every executable exists.

### 28.3. `EnvironmentFile` Is Not `source`

systemd's `EnvironmentFile=` reads a file format parsed by systemd, **not running a shell script** like `source`. A value with `$HOME` may not expand per Bash rules; never copy a `.bashrc` and guess the application will see it like a terminal.

### 28.4. Updating Config Does Not Automatically Update a Running Service

An already-running process holds its own environment snapshot. After changing a unit/config, follow proper lifecycle/reload/restart procedures, which can disrupt production. This lesson does not ask you to perform that operation, only to distinguish intended config from existing processes.

### 28.5. User Manager Differs from System Manager

systemd user services run via a user manager with its own environment and lifetime; changing PATH in a later-opened terminal does not guarantee the running user manager updated. Never use `echo "$PATH"` in a terminal as proof for a user service.

### 28.6. Observing When Authorized

Commands like `systemctl show` or `systemctl cat` can help inspect unit properties/definitions, yet they do not necessarily reflect **all final app variables** after wrappers/startup. Avoid pasting secret values from unit configs into tickets.

## 29. Containers: Host Export Differs from Container Environment

A container process gets its environment from the image, runtime, Compose/Kubernetes config, and entrypoint. The host shell's environment does not automatically enter every container.

### 29.1. `docker run -e` Is a Launcher-Specific Option

```sh
# Syntax illustration, do not launch real containers:
# docker run --rm -e APP_MODE=readonly trusted-image:version ...
```

This is a **container configuration mechanism at process creation**, distinct from host shell `export`. In real deployments, pin images, verify permissions, network/filesystem, and keep secrets out of command lines/logs.

### 29.2. Host Setting `APP_MODE` Does Not Guarantee Container Has It

```sh
APP_MODE=readonly
# docker run trusted-image:version ...
```

If the runtime is not told to pass the variable and the image does not set it, the application container may lack `APP_MODE`. Docker Compose has **interpolation from project environment/.env** and **container environment** as two separate layers; never assume `.env` is pushed wholesale into containers.

### 29.3. `docker exec` Opens a New Process with Its Own Environment

A process spawned by `docker exec` receives an environment per container config and explicit exec options, rather than being a child of the **host terminal** in a normal local process tree. Inspecting variables via `docker exec` must not be used to assume all already-running processes inside the container share the same environment (entrypoints may have modified variables).

### 29.4. Kubernetes `env`/ConfigMap/Secret Have Their Own Lifecycle

Container environments can be supplied via pod specs/configs/resources. Updating config sources does not automatically update running processes; rollout/restart policies, mounted files, and runtime semantics all apply. Secrets placed in environment variables remain readable by processes/logs per permissions.

### 29.5. Use the Application's Own Context

If an init container, entrypoint script, or service wrapper modifies `PATH`, measuring in a shell opened later via `docker exec` may not match the application. Observe selected variables inside safely designed app diagnostics.

## 30. CI/CD: A Variable Set in One Step Does Not Automatically Reach Another Step

Many CI systems spawn a separate process/shell for each step, job, or container. A variable exported in one step may live only for **that step's process and its children**.

### 30.1. Two Shell Steps Do Not Share Runtime Memory

```text
Job orchestration
    |
    +--- Step 1 shell: export APP_MODE=readonly
    |           |
    |           +-- child of step 1 can receive
    |
    +--- Step 2 shell: APP_MODE may be absent
                (a different process/shell)
```

This is why `echo "$APP_MODE"` in Step 1 has a value while Step 2 sees it empty.

### 30.2. Each CI Platform Has an Official Variable-Passing Mechanism

Some CI systems support job-level environments, step outputs, context variables, dotenv artifacts, or special files to pass values between steps. For instance, **GitHub Actions** provides writing to `GITHUB_ENV` so variables appear in subsequent steps within the job per runner policy; the new value does not automatically exist in the current step just from writing to that file.

**Never apply one platform's syntax to another** and never use variable-passing files to bypass permission boundaries between untrusted PRs and deploy jobs.

### 30.3. Subshells Inside the Same Step Can Still Drop Results

Even when CI runs a single script, `command | while read` in Bash can set variables in a subshell; this scope bug differs from **step isolation**. Pinpoint which layer spawns a new process before editing pipeline YAML.

### 30.4. Secrets and Environment Leaks

If CI provides a deploy token at job scope, every child process in that scope may receive the token per policy. Never expose tokens across the whole pipeline just to fix an `APP_MODE` bug; prefer minimal scope and managed secret outputs/permissions.

### 30.5. Separate Jobs Do Not Share Environments Automatically

Two jobs can run on two different machines/containers. To share valid results, use job outputs/artifacts or an access-controlled backing store, rather than expecting `export` in Job A to affect Job B.

## 31. IDEs, Notebooks, and Integrated Terminals: Wrong Parent Process

IDEs and notebook servers are usually long-running processes. If an IDE was opened **before** User PATH changed, integrated terminals or plugin jobs launched by the IDE can inherit the old environment snapshot.

### 31.1. New Shell Tabs Can Still Come from an Old Terminal Host

A long-running terminal emulator may spawn child shells using the host process's environment instead of re-reading all User settings each time. Closing/opening a tab is not necessarily restarting the terminal app.

### 31.2. Notebook Kernels Are Separate Processes

Modifying `os.environ` inside a Python notebook kernel does not update the Jupyter server's environment or external terminals. Conversely, changing variables in a notebook cell can affect new subprocesses of **that kernel**. When the kernel restarts, process-only changes are normally lost.

### 31.3. IDE Run Configurations Can Override

An IDE can set environment from launch configurations, project settings, dotenv plugins, or debuggers. Investigate effective variables inside the **debuggee process**, not just the integrated terminal.

### 31.4. Avoid Editing Global PATH to Fix One Run Configuration

If only one project needs a specific Python/Node version, select the interpreter/environment in the run config or appropriate toolchain manager. Broadly editing Machine PATH can cause other applications to select different binaries, introducing new bugs.

## 32. Safety When Diagnosing Environments

Environments can hold access tokens, credentials, proxy passwords, internal endpoints, key-file paths, or runtime startup switches. Accurate diagnostics do not mean **printing everything**.

### 32.1. Do Not Default to `env`/`printenv`/`set` Without Arguments

```sh
# Anti-pattern in CI/production:
# env
# printenv
# set
```

On POSIX-like systems, these commands print many variables; Bash `set` can also print unexported shell variables. PowerShell `Get-ChildItem Env:` or CMD `set` without arguments can likewise leak sensitive values.

### 32.2. Check Only Non-Secret Sentinels

```bash
# In test Bash:
SCOPE_PROBE='scope-check-42'
export SCOPE_PROBE
sh -c 'if [ "$SCOPE_PROBE" = scope-check-42 ]; then printf "MATCH\n"; else printf "MISMATCH\n"; fi'
```

`MATCH` shows the **child `sh`** received the exact test variable at that moment. It does not prove another script run via systemd/SSH receives the same value.

### 32.3. Separate Presence Checks from Value Checks

For variables that may be secrets, check **whether they exist** first; view values only when authorized inside restricted environments. Never log naive hashes of tokens as "anonymization": if a token lies in a guessable space, hashes still carry risk; output only minimal evidence per policy.

### 32.4. `/proc/PID/environ` and Process Inspection Tools Can Be Sensitive

On Linux, a process's environment can be viewed via APIs/pseudo-files like `/proc/<pid>/environ` if permissions allow. On Windows, debug/process-inspection tools can also display environments. Never capture or upload raw dumps because they may hold credentials. Read access also depends on users, namespaces, ptrace policies, and security controls.

### 32.5. Do Not Escalate Privileges Just to Read an Environment

If a diagnostic gets `Permission denied`, that is not a cue to run the whole tool as root/Administrator. Ask the job owner for redacted selected-variable diagnostics, controlled investigation channels, or appropriate app-level diagnostics.

### 32.6. Never Use `eval` to Read Dynamic Variable Names

`eval`, `sh -c "$INPUT"`, or `Invoke-Expression` turn data into code and can cause code injection. To access environments by dynamic names, use the runtime's dictionary/provider API with an allowlist and validation, never shell string concatenation.

### 32.7. Do Not Treat `set -x` as a Harmless Debug Mode

Bash tracing can print expanded arguments, including secret variables; PowerShell verbose/transcripts and CMD echo can also leak data. When tracing is needed, use credential-free fixtures, limit retention, and protect logs.

## 33. Eight-Step Diagnostic Workflow

When an application reports a missing variable, do not edit `.bashrc`, User PATH, or `sshd_config` right away. Answer these questions in order.

### Step 1 — Which Process Actually Lacks the Variable?

Record application name, OS, shell/launcher, user/token, runtime, and launch mode: interactive terminal, script, function, cron, systemd, Task Scheduler, CI, SSH, or container.

**Good evidence:** "PID of Python worker launched from unit X as user `appworker`" instead of "my Bash sees the variable."

### Step 2 — Where Is the Value Sourced?

Is the variable set by command line, shell script, profile, CI setting, Windows User/Machine settings, Docker environment, or app config? There can be **multiple competing sources**; identify the owner and precedence order.

### Step 3 — Does the Current Shell Have the Variable Name?

In Bash with a test variable:

```bash
if [ "${SCOPE_PROBE+x}" = x ]; then
  printf 'SCOPE_PROBE set in this shell\n'
else
  printf 'SCOPE_PROBE unset in this shell\n'
fi
```

This checks shell presence, not export status.

### Step 4 — Does a Normal Child Receive It?

If that exact Bash shell is the parent used to launch children:

```bash
sh -c 'if [ "${SCOPE_PROBE+x}" = x ]; then printf "child: set\n"; else printf "child: unset\n"; fi'
```

If the parent has it yet the child does not, check `export`, `export -n`, assignment scope, or whether the launcher filtered the environment. Test with a **child of the same kind as the real app** when permitted.

### Step 5 — Was the Variable Modified in Another Scope?

Use the process diagram:

```text
Caller shell
  |
  +-- function local?             -> lifetime inside function
  +-- source script?              -> alters current shell
  +-- bash script.sh?             -> child process
  +-- ( commands )?               -> subshell
  +-- $( commands )?              -> substitution subshell
  +-- producer | while read ...?  -> pipeline scope
  +-- pwsh -Command ...?          -> new PowerShell process
  +-- cmd /C ...?                 -> new CMD process
```

If the value appears only inside one branch, it is very likely the **right scope checked in the wrong place**.

### Step 6 — Did a Launcher/Policy Create a Fresh Environment?

Check SSH `SendEnv`/`AcceptEnv`, `sudo` env filtering, cron settings, systemd units, Windows Task Scheduler actions, container env, and CI job/step scoping. Do not change server policies before having evidence the variable name is blocked.

### Step 7 — Is There a Parser Error or Variable-Evaluation Timing Issue?

- Bash: single quotes preserve `$VAR` for a later shell; double quotes expand early in the current shell.
- CMD: `%VAR%` inside blocks can expand before `set`; `!VAR!` follows delayed expansion rules.
- PowerShell: `$var` is not `$env:var`; `$script:`/`$global:` are not OS environment.
- Remote commands: local and remote shells can both parse one string.
- Config files: `KEY=value` is not interpreted identically by `source` and YAML/INI parsers.

### Step 8 — Re-Verify Inside the Real Application Process

After adjusting the right config source, verify the application **receives the right value**, runs the right executable, opens the right file/path, produces valid output, and returns the expected status. Checking `echo` in another terminal alone is insufficient.

## 34. Symptom -> Cause -> Safe Check Matrix

| Symptom | Possible Cause | Preferred Check |
| --- | --- | --- |
| Bash `echo "$X"` has value, `sh -c` lacks it | Not exported | Child sentinel/presence check |
| After `export -n X`, child loses variable | Export attribute removed | Compare shell vs child |
| `VAR=x command` works, next command lacks `VAR` | Per-command assignment | Measure immediately after command |
| `bash script.sh` sets X, caller unchanged | Script is a child process | Contrast `source` vs execute conceptually |
| `source` changes terminal `cwd` | Contents ran in current shell | Review script before sourcing |
| Function edits `$local:`, caller unchanged | PowerShell function scope | Return value or explicit scope |
| Bash function uses `local`, outside unset | Local binding ended | Measure inside/after function |
| `( VAR=x )`, outside unchanged | Subshell | Contrast `(...)` vs `{ ...; }` |
| `VAR=$(cmd)` has output, inner var not kept | Command substitution | Separate stdout vs state |
| `cmd | while read` count stays 0 | Pipeline subshell | Input redirection/process substitution |
| Alias exists in terminal, script misses it | Aliases are not exported | Check command resolution |
| PowerShell `$X` exists, native child misses it | Not using `$env:X` | Test env provider |
| `$global:X` exists, `pwsh` child misses it | Global scope is session-only | Child process sentinel |
| PowerShell profile sets var, task misses it | `-NoProfile`/different host | Inspect task process |
| CMD `set`, new tab misses it | Process-only | Inspect launcher/tab process |
| CMD inside `(...)` prints old value | Percent expansion timing | Delayed expansion with test data |
| After `SETLOCAL`, variable vanishes | Local scope ended | Check before/after `ENDLOCAL` |
| `setx` ran, current CMD unchanged | Persistent store vs process block | Test in appropriate new process |
| New terminal has old User PATH | Launcher still holds old snapshot | Inspect parent process |
| Cron misses var exported in terminal | Daemon is not terminal's child | Job-level config |
| systemd app misses `APP_MODE=x systemctl ...` | Unit/manager env differs from shell | Inspect effective unit/app |
| SSH remote lacks local variable | Client didn't `SendEnv`/server no `AcceptEnv` | Inspect both policies |
| `sudo` command lacks variable | `env_reset`/`secure_path` | Check target account/policy |
| Container lacks host variable | Runtime didn't inject it | Inspect container environment |
| CI step 2 lacks step 1 variable | Process isolation | Use platform job outputs/env facility |
| IDE run lacks new PATH | Old IDE/terminal host | Inspect process launch/config |
| Child sees variable yet app "ignores" it | Wrong name/case/config precedence | App-level diagnostic |
| Linux has `APP_MODE`, Windows misses `app_mode` as expected | Case/platform semantics | Verify OS/runtime case sensitivity |
| Variable exists yet is empty | Empty differs from unset | Controlled presence + length check |
| App reports "command not found" despite config | PATH/interpreter/working dir | `command -v` in corresponding process |

### 34.1. One Change, One Measurement

After identifying the cause, modify **only one evidence-backed layer** (export in caller, function scope, task action config, etc.) and re-measure in the real process. Changing global PATH, PowerShell profile, systemd unit, and CI YAML simultaneously makes it impossible to tell which fixed the root cause.

### 34.2. If You Lack Permission to Observe Target, Do Not Guess

Ask the administrator/owner for redacted selected-variable diagnostics, unit settings, or an authorized test job. Never escalate privileges just to view another process's environment/credentials.

## 35. Diagnostic Cases with Facts and Conclusions

### 35.1. Case 1 — Bash Variable Has Value, Yet Python Process Does Not See It

**Observation:**

```bash
SCOPE_PROBE='report'
printf 'shell=%s\n' "$SCOPE_PROBE"
python3 -c 'import os; print(os.getenv("SCOPE_PROBE"))'
```

In a fresh Bash shell where the test name wasn't exported, Python may print `None` even though the shell prints `report`.

**Hypothesis:** `SCOPE_PROBE` is not exported. **Test:** rerun in a sandbox shell with `export SCOPE_PROBE` and the same Python interpreter. **Conclusion:** If the child then sees `report`, the bug is inheritance; no need to edit the Python app or `.bashrc`.

### 35.2. Case 2 — Setup Script Was Executed Instead of Sourced

**Observation:**

```bash
# trusted-setup.sh contains:
# export SCOPE_PROBE='setup-value'

# Caller:
# bash trusted-setup.sh
# printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

The value does not appear in the caller.

**Hypothesis:** Setup ran in a child process. **Test:** review file contents; if designed to mutate the current shell and trusted, source it in a **sandbox** or switch to output/launcher config. **Conclusion:** `export` in a child does not push state back to the parent.

### 35.3. Case 3 — Counter Changes Inside Pipeline, Reverts to Old Number

**Observation:** Bash script uses `printf ... | while read ...`, increments `count` in the loop, and after the loop prints `count=0`.

**Hypothesis:** Loop ran in a subshell due to the pipeline. **Test:** replace with `while ...; done < file`, or Bash process substitution if appropriate, and check `count`. **Conclusion:** Not an `export` bug; data changed in the wrong scope.

### 35.4. Case 4 — PowerShell Function Sets Variable, Outer Script Unchanged

**Observation:**

```powershell
$Mode = 'outer'
function Set-Mode { $Mode = 'inner' }
Set-Mode
Write-Output $Mode
```

Caller still sees `outer`.

**Hypothesis:** Assignment happened in function scope. **Test:** have the function return the value and the caller assign it, or use `$script:Mode` deliberately if it is script-owned state. **Conclusion:** Unrelated to `$env:Mode` for native children.

### 35.5. Case 5 — CMD Assigns Inside Block, Yet `echo` Prints Old Value

**Observation:**

```bat
@echo off
set "SCOPE_PROBE=old"
(
    set "SCOPE_PROBE=new"
    echo %SCOPE_PROBE%
)
```

Output may be `old`.

**Hypothesis:** `%...%` expanded at block parse time. **Test:** batch sandbox with `SETLOCAL EnableDelayedExpansion` and `!SCOPE_PROBE!`, using data without `!`. **Conclusion:** The variable changed, yet the **read** occurred at the wrong time.

### 35.6. Case 6 — Windows User PATH Updated, Yet Task Scheduler Misses It

**Observation:** User edits Windows environment settings, newly opened PowerShell has the right PATH; scheduled task still reports executable not found.

**Hypothesis:** Task Scheduler action/service account/launcher uses a different environment; Start-in differs; task may run a different PowerShell edition. **Test:** inspect executable action, account, `cwd`, and PATH in an **authorized test task**. **Conclusion:** Persistent User settings do not auto-update all running processes or other accounts.

### 35.7. Case 7 — Variable Exists in SSH Shell, Missing in `systemd` App

**Observation:** `ssh host 'printenv APP_MODE'` shows a value, yet `report.service` reports missing.

**Hypothesis:** systemd manager builds the environment from the unit; controlling the service from an SSH shell does not forward `APP_MODE` into the service. **Test:** inspect unit/`EnvironmentFile` and application diagnostics. **Conclusion:** Fix the **service's** config source per permissions, rather than opening `AcceptEnv *`.

### 35.8. Case 8 — CI Job Step 1 Has Variable, Step 2 Lacks It

**Observation:** Step 1 runs `export SCOPE_PROBE=ok`; Step 2 reads an empty variable.

**Hypothesis:** The two steps use different shells/processes. **Test:** use the CI platform's environment/job-output mechanism with a sentinel variable. **Conclusion:** Proper `export` in Step 1 does not create persistent/shared job state.

### 35.9. Case 9 — Export Is Right, Yet App Reads Different Name

**Observation:** Child reads `SCOPE_PROBE` successfully, yet the app uses `SCOPE_MODE` per documentation.

**Hypothesis:** Wrong variable name, not wrong inheritance. **Test:** verify the app's schema/config precedence; log a boolean "effective mode recognized" when safe. **Conclusion:** Do not edit global profiles to fix a config-key typo.

### 35.10. Case 10 — Security Incident: Debugging Env Leaks Token

**Observation:** Investigator runs `env` to find `APP_MODE` and pastes full output into a ticket.

**Issue:** Logs can contain credentials. **Handling:** Restrict view permissions and execute incident response/credential rotation if exposure is possible. **Prevention:** Use non-secret names/sentinels or presence checks; never dump the whole environment.

### 35.11. Case 11 — PID and Lifecycle Make Info Stale

**Observation:** Someone reads process A's environment, restarts the service, and assumes newly started process B has the same value.

**Hypothesis:** Process B was launched fresh with a new environment. **Test:** measure under the corresponding PID/start time, rather than reusing diagnostics from an exited process. **Conclusion:** Environment is tied to **each process's lifecycle**, not permanently bound to a service name.

### 35.12. Case 12 — Variable Exists Yet Value Is Empty

**Observation:** `printenv SCOPE_PROBE` prints a blank line, and the program uses an unintended fallback.

**Hypothesis:** Variable is set to empty string, not unset; the app distinguishes the two states. **Test:** check presence and length with an authorized sentinel/diagnostic. **Conclusion:** "Variable printed no text" is not enough to conclude unexported.

## 36. Practice Exercises with Answers

**Scope:** Exercises mainly require predicting and explaining. Code snippets use non-secret test variables in a sandbox shell/terminal. Do not change machine-wide PATH, run `setx`, edit `sudoers`/`sshd_config`, or restart production services.

### Exercise A — Assigning a Variable in Bash

```bash
unset SCOPE_PROBE
SCOPE_PROBE='hello'
printf '%s\n' "$SCOPE_PROBE"
```

**Answer:** Shell prints `hello`. Does not prove an external child receives the variable because it is unexported.

### Exercise B — Child Does Not See Variable

```bash
unset SCOPE_PROBE
SCOPE_PROBE='x'
sh -c 'printf "%s\n" "${SCOPE_PROBE-<unset>}"'
```

**Answer:** Child usually prints `<unset>` because the variable exists only in the Bash shell without export.

### Exercise C — Exporting Before Spawning Child

```bash
unset SCOPE_PROBE
export SCOPE_PROBE='x'
sh -c 'printf "%s\n" "$SCOPE_PROBE"'
```

**Answer:** Child prints `x` if the launcher does not filter the variable.

### Exercise D — Unset vs Empty

```bash
unset SCOPE_PROBE
printf '<%s>\n' "${SCOPE_PROBE+x}"
SCOPE_PROBE=''
printf '<%s>\n' "${SCOPE_PROBE+x}"
```

**Answer:** First line `<>`, second line `<x>`; presence expansion distinguishes unset from set-empty.

### Exercise E — `export -n`

```bash
export SCOPE_PROBE='x'
export -n SCOPE_PROBE
printf '%s\n' "$SCOPE_PROBE"
sh -c 'printf "%s\n" "${SCOPE_PROBE-<unset>}"'
```

**Answer:** Parent Bash still sees `x`, child usually prints `<unset>`; `export -n` removes the export attribute.

### Exercise F — Assignment for an External Command

```bash
unset SCOPE_PROBE
SCOPE_PROBE=one sh -c 'printf "%s\n" "$SCOPE_PROBE"'
printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

**Answer:** Child prints `one`; parent prints `<unset>`, per external command assignment rules.

### Exercise G — Running a Setup Script in a Child

A script has `export SCOPE_PROBE=report`. Caller runs `bash script.sh` and still lacks the variable.

**Answer:** The script ran in a child process; `export` does not return state upward. To alter the current shell, a reviewed script can be sourced, or use an explicit data protocol.

### Exercise H — Source a File from the Internet?

**Answer:** Never source untrusted files; it executes code in the current shell.

### Exercise I — `./script.sh` Differs from `. ./script.sh`?

**Answer:** Executing a script usually spawns a separate process; the dot command runs in the current shell per shell semantics.

### Exercise J — Bash Function Without `local`

```bash
unset SCOPE_PROBE
set_probe() { SCOPE_PROBE='function-value'; }
set_probe
printf '%s\n' "$SCOPE_PROBE"
```

**Answer:** Bash usually prints `function-value`; a function does not become a child process merely by being called.

### Exercise K — Bash Function with `local`

```bash
unset SCOPE_PROBE
set_probe() { local SCOPE_PROBE='local-value'; }
set_probe
printf '%s\n' "${SCOPE_PROBE-<unset>}"
```

**Answer:** Prints `<unset>`; the local binding ends when the function returns.

### Exercise L — Exporting a Local Variable Inside a Function

**Answer:** Children spawned **while the function is running** can receive the exported local variable, yet the variable does not remain in the caller by default after the function returns.

### Exercise M — Subshell in Bash

```bash
SCOPE_PROBE='outside'
( SCOPE_PROBE='inside'; printf '%s\n' "$SCOPE_PROBE" )
printf '%s\n' "$SCOPE_PROBE"
```

**Answer:** Prints `inside` then `outside`; subshells do not update the parent.

### Exercise N — Grouping with Curly Braces

```bash
SCOPE_PROBE='outside'
{ SCOPE_PROBE='inside'; }
printf '%s\n' "$SCOPE_PROBE"
```

**Answer:** Prints `inside`; brace groups execute in the current shell.

### Exercise O — Command Substitution

```bash
SCOPE_PROBE=outer
result=$(SCOPE_PROBE=inner; printf '%s' "$SCOPE_PROBE")
printf '%s / %s\n' "$result" "$SCOPE_PROBE"
```

**Answer:** `inner / outer`; stdout is received by the caller, while variable state inside substitution does not return.

### Exercise P — Trailing Newlines in Substitution

**Answer:** POSIX-like command substitution strips trailing newlines; do not use it to preserve every byte of output.

### Exercise Q — Counting in a Pipeline

```bash
n=0
printf '%s\n' a b | while read -r line; do n=$((n + 1)); done
printf '%s\n' "$n"
```

**Answer:** In standard Bash where the loop runs in a subshell, the caller may print `0`; do not assert that across all shells/`lastpipe` settings.

### Exercise R — Counting with File Redirection

```bash
n=0
while read -r line; do n=$((n + 1)); done < ./input.txt
```

**Answer:** If the file exists/is readable, the loop normally runs in the enclosing shell; `n` is retained. Still handle a last line lacking a newline if data requires it.

### Exercise S — Exporting a Bash Array to POSIX `sh`

**Answer:** A POSIX `sh` child does not automatically receive Bash array structures; pass arguments or serialize with an explicit format.

### Exercise T — Are Aliases Exported?

**Answer:** Not by default. Aliases belong to shell parsing state, not generic environment entries for children.

### Exercise U — PowerShell `$var` and `$env:var`

```powershell
$SCOPE_PROBE = 'regular'
$env:SCOPE_PROBE = 'environment'
Write-Output "$SCOPE_PROBE / $env:SCOPE_PROBE"
```

**Answer:** Prints `regular / environment`; these are two separate namespaces.

### Exercise V — Does PowerShell `$global:` Modify Native Child Environment?

**Answer:** No. `$global:SCOPE_PROBE` is a PowerShell scope variable and does not automatically create an environment entry; native children need `$env:SCOPE_PROBE` or explicit launcher env.

### Exercise W — PowerShell Function Assigns Variable, Caller Unchanged

**Answer:** Functions have their own scope; return the value for the caller to assign, or use `$script:`/`$global:` deliberately when shared state is required by design.

### Exercise X — PowerShell Dot-Source Differs from Call Operator

**Answer:** `. ./script.ps1` dot-sources in the caller's scope, whereas `& ./script.ps1` invokes as a script command per invocation rules. Dot-source only reviewed scripts.

### Exercise Y — PowerShell `$env:NAME` and New Processes

**Answer:** New children normally inherit the environment unless the launcher filters; tabs/processes that are not children of that session do not auto-sync.

### Exercise Z — Does `SetEnvironmentVariable(..., 'User')` Modify the Current Process?

**Answer:** No. On Windows, User settings are persisted via OS mechanisms; new processes may still inherit old values from an unrefreshed launcher.

### Exercise AA — Does Windows PowerShell 5.1 Include `pwsh` by Default?

**Answer:** No. `powershell.exe` differs from `pwsh.exe`; use `pwsh` only when installed and path/version are verified.

### Exercise AB — Does `Start-Process -Environment` Exist in Every PowerShell?

**Answer:** No. Parameters vary by version; check help and use compatible APIs.

### Exercise AC — CMD `set` and `setx`

**Answer:** `set` edits the current CMD environment; `setx` persists settings to supported scopes yet does not modify the current process.

### Exercise AD — Does Child `cmd /C` Modify Caller Environment?

**Answer:** No. The child has its own environment and does not send state edits back to the parent CMD.

### Exercise AE — CMD `SETLOCAL`

**Answer:** Bounds environment modifications inside a batch scope; `ENDLOCAL` restores prior bindings per CMD rules. Not a security sandbox.

### Exercise AF — CMD Printing Old Value Inside a Block

```bat
set "SCOPE_PROBE=a"
(
  set "SCOPE_PROBE=b"
  echo %SCOPE_PROBE%
)
```

**Answer:** `%SCOPE_PROBE%` can expand early when the block is parsed. Use delayed expansion `!SCOPE_PROBE!` when accounting for risks of `!` in data.

### Exercise AG — Is Local Export Enough for SSH Remote?

**Answer:** No. The OpenSSH client must request env forwarding and the server must allow the name per `AcceptEnv`; remote startup can also override it.

### Exercise AH — Is `sudo -E` Safe by Default to Keep Variables?

**Answer:** No. It can carry untrusted PATH/loader/import paths across a privilege boundary; follow `sudo` policy and pass only needed variables.

### Exercise AI — Does `export` in a Terminal Fix a Cron Job?

**Answer:** No; the cron daemon normally launches jobs from its own environment. Variables must be configured at the job launcher.

### Exercise AJ — Does `APP_MODE=x systemctl start app.service` Pass `APP_MODE` into the Service?

**Answer:** Do not assume so. The temporary variable primarily applies to the `systemctl` process; the service gets its environment from its manager/unit/config.

### Exercise AK — Do Containers Auto-Inherit Host Variables?

**Answer:** No. Container runtime, image, and entrypoint decide environment; injection options like `docker run -e` are separate mechanisms.

### Exercise AL — CI Step 1 Exports, Step 2 Sees Unset?

**Answer:** Two steps are usually different shells/processes. Use job-level environments or outputs/step-env mechanisms supported by the CI platform.

### Exercise AM — Is `env` Dump Always a Safe Way to Debug Variables?

**Answer:** Not in jobs with secrets. Use presence/sentinel checks and authorized investigation channels.

### Exercise AN — Child Receives Variable, Yet App Still Reports Missing

**Answer:** The app may read a different name, config precedence may override, a wrapper may filter, value may be empty/invalid, or the measured process is not the real app. Verify at the consumer alongside business output.

## 37. Self-Check Questions

1. **Are shell variables and environment variables completely identical?** No; a shell can hold unexported variables.
2. **Does `export` make a variable appear in other terminals?** Not automatically.
3. **Does `export` update already-running processes?** Not via normal inheritance.
4. **When does environment passing mainly happen?** When a new process is created and the launcher supplies the environment.
5. **Can a child directly edit its parent's environment using `export`?** No.
6. **How does an unset variable differ from an empty set variable?** One has no entry/binding, while the other exists with an empty value.
7. **What does Bash `${NAME+x}` check?** Whether the variable is set.
8. **When does `${NAME:-fallback}` use the fallback?** When the variable is unset or empty.
9. **Does `echo "$NAME"` in the shell prove a child receives the variable?** No.
10. **Where should export be verified?** Inside a child process of the same launcher kind, using a non-secret sentinel.
11. **What does Bash `export -n NAME` do?** Clears the export attribute without necessarily deleting the value.
12. **Does `NAME=value external-command` always modify the parent shell?** No.
13. **How does `source script.sh` differ from `bash script.sh`?** `source` runs in the current shell; `bash script.sh` normally runs in a child process.
14. **Is `./script.sh` synonymous with `. ./script.sh`?** No.
15. **Is `source` safe for untrusted files?** No, it executes code.
16. **Does a Bash function create a child process just by being called?** Not by default.
17. **What does `local` in a Bash function do?** Creates a local binding scoped to the function's lifetime.
18. **Is `local` standard POSIX `sh`?** No.
19. **Which children can receive an exported local variable inside a function?** Children spawned while that binding/export is active.
20. **Does Bash have dynamic scoping for function locals?** Yes, per Bash semantics.
21. **What does `( ... )` do in a shell?** Creates a subshell environment.
22. **How does `{ ...; }` differ from `( ... )`?** Brace groups normally run in the current shell.
23. **Does `$(...)` return shell variable state?** No, primarily stdout text.
24. **Does command substitution preserve all trailing newlines?** No.
25. **Why can `while read` in a pipeline lose variables?** The loop can run in a subshell.
26. **Should you claim pipeline loops always run in subshells in every shell?** No.
27. **Is Bash process substitution `<(...)` part of POSIX `sh`?** No.
28. **Does a Bash array automatically become an environment entry for POSIX `sh`?** No.
29. **Are aliases exported like regular environment variables?** No.
30. **Does `exec command` update the parent's environment?** No.
31. **Is `$var` in PowerShell the same as `$env:var`?** No.
32. **Does `$global:var` create an environment entry for native children?** No.
33. **Can PowerShell functions create a new scope by default?** Yes.
34. **What is `$script:var` used for?** Referencing bindings in script scope per PowerShell rules.
35. **Does PowerShell dot-sourcing run a script in the caller's scope?** Yes.
36. **Is `& ./script.ps1` the same as dot-sourcing?** No.
37. **Does a child `pwsh` modifying `$env:var` affect the parent `pwsh`?** Not automatically.
38. **Do PowerShell `Start-Job` and `Start-ThreadJob` have identical semantics?** Not necessarily.
39. **Do Windows User/Machine settings update all running processes?** No.
40. **Does `$env:PATH` in a PowerShell tab modify Machine PATH?** No.
41. **Does PowerShell `-NoProfile` load normal profile scripts?** No.
42. **Do Windows PowerShell 5.1 and PowerShell 7 always share the same parameters?** No.
43. **What scope does CMD `set` apply to?** Current CMD process environment.
44. **Does CMD `setx` modify the current CMD environment immediately?** No.
45. **What are `SETLOCAL` and `ENDLOCAL` in CMD used for?** Bounding/restoring batch environment scope.
46. **Why does `%VAR%` inside a CMD block print the old value?** Percent expansion can occur when the block is parsed.
47. **What risk does `!VAR!` carry?** Data containing `!` can be altered in delayed expansion mode.
48. **Is local export sufficient for SSH remote?** No; client/server env forwarding policies also apply.
49. **Can `sudo` filter the environment?** Yes, per `sudoers`/policy.
50. **Does cron automatically inherit exports from a terminal?** Do not assume so.
51. **Does `systemctl start` pass all of the caller's environment into the service?** Not by default.
52. **Do containers automatically receive all host variables?** No.
53. **Are CI steps always one continuous shell?** No, depends on platform.
54. **Why avoid printing full `env` when debugging?** Can leak tokens/credentials/internal configurations.
55. **When can you say a scope bug is truly fixed?** When the variable is right in the consuming process and the app meets postconditions, not just echoed in a terminal.

## 38. Checklist for Diagnosing Unexported Variables or Out-of-Scope Modifications

### 38.1. Identifying the Exact Process and Data Source

- [ ] Do I know which exact process/application reports the missing variable?
- [ ] Have I identified the actual OS, shell, interpreter, and launcher?
- [ ] Do I know whether the job runs interactive, non-interactive, login, or as a service?
- [ ] Have I identified the target process's identity/UID/Windows token?
- [ ] Have I identified the parent process that actually spawned the child?
- [ ] Do I know whether the variable is set in shell, config, CI, container, or service manager?
- [ ] Have I documented whether the required variable is a string, enum, path, credential, or flag?
- [ ] Have I verified the exact variable spelling/case per OS/runtime?
- [ ] Have I checked whether the same variable name is set in multiple sources?
- [ ] Do I know whether the process started **before or after** the value changed?
- [ ] Have I checked `cwd`/HOME/PATH when they affect how the app reads configs?
- [ ] Did I avoid using a developer's terminal as sole evidence for services/CI?

### 38.2. Bash/POSIX Shells: State and Export

- [ ] Have I distinguished unset from a variable set to an empty string?
- [ ] Have I used `${NAME+x}` to check shell presence when appropriate?
- [ ] Have I verified the variable has the export attribute if needed by children?
- [ ] Have I tested using a real child process with a non-secret sentinel?
- [ ] Have I avoided printing full `env`/`set` to logs?
- [ ] Have I checked whether the value was altered by another assignment before launching the child?
- [ ] Have I checked whether `NAME=value command` applied only to one command?
- [ ] Have I checked whether `export -n` or `unset` cleared/altered the state?
- [ ] Do I understand `readonly` variables are not machine-wide immutable environments?
- [ ] Have I distinguished shell builtins, external commands, and special builtins when needed?
- [ ] Have I identified whether the script interpreter is `sh`, Bash, or another shell?
- [ ] Did I avoid Bash-specific `local`/arrays/process substitution under POSIX `sh`?

### 38.3. Functions, Scripts, Subshells, and Pipelines

- [ ] Have I distinguished executing `bash script.sh` from `source script.sh`?
- [ ] Did I avoid sourcing unreviewed files just to change scope?
- [ ] Have I checked whether functions declare `local` or `declare`?
- [ ] Do I understand local binding lifetime and Bash dynamic scoping?
- [ ] Have I checked whether code sits inside a `( ... )` subshell?
- [ ] Have I distinguished `{ ...; }` command groups from subshells?
- [ ] Have I checked whether command substitution `$(...)` returns only stdout?
- [ ] Have I checked trailing newlines/serialization when using substitution?
- [ ] Have I checked whether `producer | while read ...` runs its loop in a subshell?
- [ ] Did I avoid blindly applying Bash pipeline scope conclusions to every shell/version?
- [ ] Have I used input redirection/process substitution appropriately when needing to keep variables?
- [ ] Have I distinguished shell aliases/functions/arrays from environment entries?
- [ ] Did I avoid using `export` in a child expecting to modify the parent shell?
- [ ] Have I captured separate exit status when a child can fail?

### 38.4. PowerShell and Windows

- [ ] Have I distinguished `$var` from `$env:var`?
- [ ] Have I checked PowerShell's `$local:`, `$script:`, `$global:`?
- [ ] Have I distinguished dot-sourcing from calling a script with `&`?
- [ ] Do I know child `pwsh`/`powershell.exe` is a different process?
- [ ] Have I checked PowerShell edition/version and command availability?
- [ ] Have I checked whether `-NoProfile` prevented profiles from loading?
- [ ] Do I know User/Machine environment settings differ from process environment?
- [ ] Have I checked whether the terminal/IDE launcher holds an old environment?
- [ ] Have I distinguished `Start-Process` and native invocation when needed?
- [ ] Did I avoid using `Start-Process -Environment` on unsupported PowerShell versions?
- [ ] Have I distinguished CMD `set` from `setx`?
- [ ] Have I checked `SETLOCAL`/`ENDLOCAL` in batch files?
- [ ] Have I checked whether `%VAR%` expands before execution inside parenthesized blocks?
- [ ] Did I use delayed expansion only when understanding the `!` data risk?
- [ ] Have I verified child `cmd /C` does not auto-send edits back to caller?
- [ ] Did I avoid modifying Windows Machine PATH just to debug a test variable?

### 38.5. Environments from Launchers, Services, Network

- [ ] If SSH, checked client `SendEnv`/`SetEnv` and server `AcceptEnv`?
- [ ] Do I know env forwarding differs from setting variables directly in the remote command?
- [ ] Did I avoid opening `AcceptEnv *` just to fix one variable name?
- [ ] If `sudo`, checked `env_reset`/`env_keep`/`secure_path` and target permissions?
- [ ] Did I avoid carelessly using `sudo -E` to bypass environment limits?
- [ ] If cron, set variables in the exact job/launcher rather than just the terminal?
- [ ] Checked cron `SHELL`, interpreter shebang, HOME, PATH, and `cwd`?
- [ ] If systemd, checked `Environment=`/`EnvironmentFile=`/manager settings?
- [ ] Verified the service process does not auto-inherit env from `systemctl` caller?
- [ ] Did I avoid restarting/reloading production services just to test a variable?
- [ ] If Docker/Compose, distinguished host interpolation from container env?
- [ ] If Kubernetes, understood env lifecycle and rollout policies?
- [ ] If CI, distinguished step scope, job scope, and cross-job outputs?
- [ ] Separated untrusted PR code from environments holding deploy secrets?
- [ ] If IDE/Jupyter, identified the actual kernel/debuggee/terminal process?
- [ ] Measured inside the **application process**, not just a shell on the same host?

### 38.6. Security, Verification, and Completion

- [ ] Are test/sentinel variables completely non-sensitive?
- [ ] Avoided printing tokens, passwords, full environments, or process dumps publicly?
- [ ] Avoided `eval`/`Invoke-Expression` with names/values from untrusted input?
- [ ] Distinguished presence, export, inheritance, and consumer validation?
- [ ] Known that environment entries can come from multiple sources per precedence?
- [ ] Fixed the right config-owning location, not multiple layers simultaneously?
- [ ] Verified status and stderr when a child lacks the variable?
- [ ] Checked for empty, invalid, or mis-encoded values?
- [ ] Verified the right executable/module/version in the app process if relevant?
- [ ] Added corresponding tests for Windows PowerShell 5.1/PowerShell 7 if needed?
- [ ] Tested a fresh process after changing process-level settings?
- [ ] Checked persistent settings take effect via the exact launcher?
- [ ] Verified business outcomes, not just `echo` of a variable?
- [ ] Documented the root cause: export, scope, timing, or launcher policy?
- [ ] Have a rollback plan if the variable affects PATH/production configuration?
- [ ] Avoided altering system privileges out of scope just to diagnose?

**Remember:** Do not ask simply "is the variable set?"—ask **"where was the variable set, was it exported, which child was spawned afterward, which process modified it, and did the final application actually use it?"** In Bash, shell-only variables differ from exported ones; `source` differs from execute; `local`, subshells, pipelines, and `$(...)` have their own scopes. In PowerShell, `$var` differs from `$env:var`, and User/Machine settings do not sync with every process. In CMD, `set` differs from `setx`, `SETLOCAL` bounds scope, and `%VAR%` can expand too early. SSH, `sudo`, cron, systemd, containers, and CI add further **environment boundaries**. Reliable diagnostics start with a non-secret sentinel, measure the right process, and conclude by verifying **value, exit code, and business postconditions**—never with an `echo` in another terminal.
