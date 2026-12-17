# Session State: Variables, Options, Aliases, and Functions

## 1. What Does a Shell Session Store?

When you open a Bash or PowerShell session, you do not just have a place to type commands. The shell also remembers values, rules, and definitions created during your work. That collection is called **session state**. Session state explains why the same command line can behave differently across two terminal windows or after reopening the shell.

In the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, managing state is foundational to mastering the command-line environment: paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH` configuration. Understanding state properly helps you automate tasks in a reproducible, diagnosable, and verifiable way.

After this lesson, you will be able to:

- Identify **variables**, **environment variables**, **shell options**, **aliases**, and **functions** in a session.
- Create, inspect, modify, and remove state components in Bash or PowerShell.
- Distinguish values living in the current session, function/script scope, child processes, and new sessions.
- Predict which changes are inherited, which are temporary, and when startup configuration is needed to persist them.
- Inspect state before running scripts to avoid hidden dependencies on machine-local settings.

## 2. Main State Categories

| Category | What the Shell Remembers | Bash Example | PowerShell Example |
|---|---|---|---|
| **Variables** | Values used in expressions and commands | `project=demo`, `$project` | `$project = 'demo'` |
| **Environment variables** | Values attached to the process environment, typically passed to child processes | `export APP_MODE=dev` | `$env:APP_MODE = 'dev'` |
| **Options and settings** | Rules affecting how the shell parses/executes commands or handles errors | `set -o pipefail`, `shopt -s nullglob` | `Set-StrictMode`, `$ErrorActionPreference` |
| **Aliases** | Alternate names for a command or command name, per each shell's mechanism | `alias ll='ls -la'` | `Set-Alias -Name ll -Value Get-ChildItem` |
| **Functions** | Named blocks of commands that can take parameters and be called repeatedly | `greet() { ...; }` | `function Show-Greeting { ... }` |

Beyond the categories in the table, the shell also maintains the current working directory, command history, process/job information, and other state. Not all of this state shares the same **scope** or **storage mechanism**.

An easy-to-see example:

```bash
project='demo'             # shell variable
export APP_MODE='dev'      # environment variable
set -o pipefail            # Bash option
alias ll='ls -la'          # alias
greet() { printf 'Hello, %s\n' "$1"; } # function
```

These commands modify the running Bash session. They **do not automatically write to configuration files**, nor do they modify other terminal windows.

### Scope Diagram to Remember

```mermaid
flowchart TD
    P["Parent shell (current session state)"] -->|"launches"| C["Child process"]
    P -->|"opens new session"| N["New shell"]
    P -->|"calls function or sources commands"| S["Code executing in session"]
    C -->|"receives copy of exported environment"| E["Child environment variables"]
    N -->|"reads startup config depending on mode"| F["Initial state"]
    S -->|"depends on scope rules and operation type"| P
```

This diagram is a mental map: built-in commands, subshells, scripts, functions, and external programs each have their own rules. **Key point:** parent shell, child process, and newly opened session do not share a single state region.

## 3. Shell Variables: Naming Values in a Session

### 3.1. In Bash

```bash
project='lesson-07'
printf 'Project: %s\n' "$project"

count=3
printf 'Item count: %s\n' "$count"

declare -p project count   # inspect declaration and value
unset project              # remove variable
```

Do not put spaces around `=` in a Bash assignment: `project = demo` is interpreted as a command named `project` with arguments `=` and `demo`. Double quotes around `"$project"` prevent Bash from word-splitting or glob-expanding values containing spaces when passing them to commands.

Bash usually stores variables as strings, while also supporting attributes and types such as integers (`declare -i`), indexed arrays (`declare -a`), and associative arrays (`declare -A`). Those details are useful when scripting, but first distinguish a **variable name** from the **variable's value**.

```bash
workspace='My Projects'
printf '<%s>\n' "$workspace"  # one argument: <My Projects>
```

If a variable is undefined, `"$workspace"` (when `nounset` is off) normally expands to an empty string. When `set -u` is enabled, referencing an undefined variable normally triggers an error; therefore, scripts should check proactively or supply default values.

### 3.2. In PowerShell

```powershell
$project = 'lesson-07'
$count = 3
Write-Output "Project: $project; item count: $count"

Get-Variable -Name project, count
Remove-Variable -Name project
```

PowerShell variables can hold numbers, strings, objects, arrays, and many other .NET types. Most cmdlets receive objects directly; PowerShell does not apply Bash-style word splitting to a variable's value when passing it to a cmdlet.

You can inspect state without altering it:

```powershell
Get-Variable -Name ErrorActionPreference
Get-Variable -Name PSVersionTable
```

Note: `$PSVersionTable` is a system variable holding version information; do not use it to store personal data.

## 4. Shell Variables and Environment Variables Are Not the Same

### 4.1. Bash: `export` Determines What Gets Passed On

```bash
local_note='shell only'
export APP_MODE='development'

bash -c 'printf "APP_MODE=%s; local_note=%s\n" "$APP_MODE" "${local_note-<missing>}"'
```

In this example, the child Bash receives `APP_MODE` through the environment passed by the parent shell to the new process; `local_note` is not marked `export` and is therefore not passed that way. The name `local_note` here is just an ordinary variable; it is **not** the `local` declaration keyword.

In Bash, two operations are common:

```bash
export APP_MODE='development'    # assign and export variable to child environment
export APP_MODE                  # mark an existing variable for export
unset APP_MODE                   # remove variable in the current session
```

A way to pass a value for a single program invocation only:

```bash
APP_MODE=test bash -c 'printf "Mode: %s\n" "$APP_MODE"'
```

The temporary value here is attached to the environment of this `bash` invocation; there is no need to alter `APP_MODE` persistently in the parent shell. **Distinguish** a program receiving an environment value from being able to mutate the parent shell's environment back: a child process cannot do that via ordinary variable assignment.

### 4.2. PowerShell: `$name` vs. `$env:NAME`

```powershell
$localNote = 'PowerShell variable'
$env:APP_MODE = 'development'

Get-Item Env:APP_MODE
Write-Output $env:APP_MODE
```

`$localNote` is a variable in PowerShell's variable scope; `$env:APP_MODE` is an environment variable of the **PowerShell process**. Programs launched from this session normally inherit a copy of appropriate environment variables.

To remove an environment variable in the current process:

```powershell
Remove-Item Env:APP_MODE
```

Modifying `$env:...` changes only the current process environment and processes launched afterward that inherit it. It does not automatically write a persistent environment variable to user or OS configuration. On the other hand, **environment variables exist at the process level**, so calling a PowerShell script block in a child scope can still change `$env:...` for the same process, even though local PowerShell variables do not leak out.

### 4.3. `PATH` Is Also Environment State

`PATH` is a prominent example of an environment variable affecting how the shell locates external programs:

```bash
printf '%s\n' "$PATH"
command -v git
```

```powershell
$env:Path -split [IO.Path]::PathSeparator
Get-Command git -All
```

When modifying `PATH` in a session, subsequent lookups may resolve to a different executable. Adding directories to `PATH` should use verified paths and the OS-appropriate path separator. Avoid overwriting all of `PATH` when you only mean to add one entry.

## 5. Shell Options and Behavior-Affecting Settings

### 5.1. Bash: `set`, `shopt`, and Current State

Bash has two common setting commands:

| Group | Inspect | Enable | Disable | Behavior Example |
|---|---|---|---|---|
| `set -o` options | `set -o` | `set -o pipefail` | `set +o pipefail` | How pipeline exit status is determined |
| `shopt` options | `shopt` | `shopt -s nullglob` | `shopt -u nullglob` | How unmatched file globs expand |

Test options in a **subshell** to avoid altering the parent session:

```bash
(
  set -o pipefail
  shopt -s nullglob
  printf 'Enabled pipefail and nullglob in subshell\n'
)
```

`pipefail` makes the pipeline status reflect a failing command per Bash rules, rather than taking only the last command's status by default. `nullglob` makes a glob pattern matching no files expand to nothing instead of remaining as a literal pattern string.

Other options to recognize:

- `set -u` (`nounset`): warns/errors when expanding many cases of undefined variables.
- `set -x` (`xtrace`): prints command traces after certain expansions; useful for debugging, yet **can expose sensitive values** in logs.
- `set -e` (`errexit`): has exception rules depending on `if`, `while`, `&&`, `||`, and pipeline contexts; do not treat it as a complete error-handling mechanism.
- `set -o noclobber`: prevents many `>` redirections from accidentally overwriting an existing file; does not replace safe file-writing practices.

Shell options can change script outcomes without appearing explicitly on the executed command line. Therefore, important scripts should explicitly set the options they rely on and proactively check critical command statuses.

### 5.2. PowerShell: Options and Preference Variables

PowerShell does not share Bash's `set -o` mechanism. Behavioral settings come from mode commands or *preference variables*:

```powershell
Get-Variable ErrorActionPreference
Get-Variable DebugPreference

& {
    Set-StrictMode -Version Latest
    $ErrorActionPreference = 'Stop'
    Write-Output 'Settings active within this block scope'
}
```

`Set-StrictMode` makes PowerShell stricter about certain variable/property accesses or syntax patterns. `$ErrorActionPreference` controls the default response to **non-terminating errors** in many cmdlets: `'Stop'` typically turns those errors into terminating errors catchable with `try/catch`. They do not convert every non-zero exit code of native programs into exceptions in all PowerShell versions.

`& { ... }` invokes a script block in a **child scope**: changes to local PowerShell variables or scoped settings like those above usually apply only within that scope. However, operations on shared resources, files, processes, mutable objects, or `$env:...` can still leave effects after the scope ends.

Controlled error-handling example:

```powershell
try {
    Get-Item -LiteralPath './nonexistent-file-007.txt' -ErrorAction Stop
}
catch {
    Write-Output "Could not read file: $($_.Exception.Message)"
}
```

This is an intentional error for learning purposes. You do not need to change `$ErrorActionPreference` for the entire session just to test one command: many cmdlets support `-ErrorAction` per call.

## 6. Aliases: Shortcuts Remembered by the Shell

### 6.1. Bash: Aliases Are Substitutions During Command Parsing

```bash
alias ll='ls -la'
alias ll
type -a ll
unalias ll
```

In an interactive Bash session, `ll` is replaced by `ls -la` according to alias expansion rules. Aliases are mainly suited for manual typing. Keep three limits in mind:

1. An alias is **not a function**: it has no named parameters or independent control structures.
2. Bash normally **does not expand aliases in non-interactive shells**, unless `expand_aliases` is enabled; moreover, expansion occurs when commands are **read/parsed**, so an alias defined in the same block already being parsed may not take effect as expected.
3. An alias is shell state; it does not automatically become an executable callable by external programs, nor does it persist into a new shell.

Alias definitions typically go in an appropriate interactive startup file; when writing scripts, prefer functions or direct program calls.

### 6.2. PowerShell: Aliases Map Command Names

```powershell
Set-Alias -Name ll007 -Value Get-ChildItem
Get-Alias -Name ll007
Get-Command ll007
ll007
Remove-Item Alias:ll007
```

A PowerShell alias maps one name to another command name, not an arbitrary command string with parameters like a Bash alias. Therefore, do not use `Set-Alias` to hardcode multiple parameters or pipelines; write a function when you need that behavior.

PowerShell has built-in aliases such as `dir` or `ls` pointing to cmdlets in some environments. Command names can be shadowed by aliases or functions; use `Get-Command <name> -All` to see how PowerShell resolves a name.

## 7. Functions: Named Commands with Parameters and Scope

### 7.1. Bash Functions

```bash
greet() {
  local person="${1:-friend}"
  printf 'Hello, %s!\n' "$person"
}

greet 'Minh'
greet
type -a greet
unset -f greet
```

In Bash, `$1` is the function's first positional parameter; `${1:-friend}` defaults to `friend` when the first parameter is missing or empty. `local` creates a variable scoped locally to the function (and functions called inside it can see it via Bash's dynamic scoping). Omitting `local` can cause assignments to unintentionally modify the calling shell's variables.

Bash functions run inside the current shell environment in the normal case; therefore they can modify session variables, working directory, and options:

```bash
project='outer'
change_project() {
  project='inner'
}
change_project
printf '%s\n' "$project"  # inner
unset -f change_project
unset project
```

In contexts using a subshell or pipeline, a function may execute in a different execution environment so its changes do not return to the parent shell. Bash supports `export -f` in some cases to pass function definitions to a **child Bash**; this is a Bash-specific mechanism, not a general environment feature callable like a function by every program.

### 7.2. PowerShell Functions

```powershell
function Show-Greeting {
    param([string]$Name = 'friend')
    "Hello, $Name!"
}

Show-Greeting -Name 'Minh'
Show-Greeting
Get-Command Show-Greeting
Remove-Item Function:Show-Greeting
```

PowerShell supports named parameters, data types, pipelines, and PowerShell command error handling. Functions receive a local scope when invoked normally; assigning a variable of the same name inside a function normally creates/updates a local-scope variable unless another scope is specified.

```powershell
$project = 'outer'
function Change-Project {
    $project = 'inner'
    Write-Output "Inside function: $project"
}
Change-Project
Write-Output "Outside function: $project" # outer
Remove-Item Function:Change-Project
Remove-Variable project
```

Do not assume every change inside a function is isolated: a function can still modify `$global:...`, `$env:...`, files, or shared objects. **Scope governs variable name resolution, not full isolation of all side effects.**

## 8. State Lifecycle: Session, Scope, Process, and Script

### 8.1. Bash: Direct Execution, Subshell, and Source

| Execution Method | Example | Typical Impact |
|---|---|---|
| Command directly in current shell | `project=demo` | Variable remains in current session afterward. |
| Normal function | `my_function` | Can modify parent shell variables; `local` restricts variable scope. |
| Subshell | `( project=demo )` | Shell variable changes exist only inside the subshell environment. |
| Script run by child Bash | `bash ./script.sh` | Non-exported parent variables are not passed to script; changes in script do not return to parent. |
| Sourcing a script into current shell | `source ./settings.sh` or `. ./settings.sh` | Assignments, function definitions, aliases, and options can directly affect the active session. |
| External program | `python3 app.py` | Typically receives the environment passed to the process; cannot mutate parent shell variables via normal assignment. |

Test a subshell with a self-contained snippet:

```bash
state='outside'
(
  state='inside'
  set -o noclobber
  printf 'Inside subshell: %s\n' "$state"
)
printf 'Outside subshell: %s\n' "$state"  # outside
unset state
```

Parentheses `(...)` create a subshell environment. With pipelines, stages can also run in subshells; Bash has exceptions depending on mode and options such as `lastpipe`. Therefore, do not rely on incrementing a variable inside a `while` loop reading from a pipeline and expect it to persist in the parent shell.

**Note on `source`:** the script runs inside your active session, including `cd`, `PATH` edits, aliases, or options. Only source files you have read and trust. If you only need to run a program, invoking it as its own process makes side effects easier to control.

### 8.2. PowerShell: Scopes and Process Environment

PowerShell commonly has `Global`, `Script`, and `Local` scopes; a child scope can read variables from a parent scope, while variable assignments typically target the current scope. Scopes can be named explicitly:

```powershell
$scriptValue = 'outer'
& {
    $scriptValue = 'inner'
    Write-Output "In child scope: $scriptValue"
}
Write-Output "Outside child scope: $scriptValue" # outer
Remove-Variable scriptValue
```

Two ways to invoke a script block differ:

```powershell
& { $lessonValue = 'child scope only' }
$lessonValue  # typically unset in parent scope

. { $lessonValue = 'in current scope' }
$lessonValue  # in current scope
Remove-Variable lessonValue
```

`&` is the call operator running in a child scope; `.` (dot followed by space) executes the script block in the current scope, called *dot sourcing*. When running `.ps1` files, `& ./script.ps1` or calling the script path normally creates a script scope; `. ./script.ps1` brings definitions and variable assignments into the caller's current scope. Do not dot-source scripts with unknown contents.

Scopes manage **PowerShell variables/aliases/functions**, whereas `$env:` is the environment of the entire process. The practice below illustrates the difference and restores the environment variable afterward:

```powershell
$previousEnv = $env:LP_LESSON_SESSION_007
try {
    $state = 'outside'
    & {
        $state = 'inside'
        $env:LP_LESSON_SESSION_007 = 'changed-in-child-scope'
    }
    Write-Output "PowerShell variable: $state"          # outside
    Write-Output "Environment variable: $env:LP_LESSON_SESSION_007"
}
finally {
    if ($null -eq $previousEnv) {
        Remove-Item Env:LP_LESSON_SESSION_007 -ErrorAction SilentlyContinue
    } else {
        $env:LP_LESSON_SESSION_007 = $previousEnv
    }
    Remove-Variable state, previousEnv -ErrorAction SilentlyContinue
}
```

This demonstrates that **a child scope can still modify the shared environment of the PowerShell process**; that is an important difference from a Bash subshell environment created by `(...)`.

## 9. Why Do New Terminals Usually Not Keep Changes?

State created with `project=demo`, `alias ll=...`, or `function ...` normally lives inside the current shell session. When the shell process exits, those in-memory definitions disappear. A new session gets its initial state from the OS, inherited environment variables, and whichever startup config files the shell actually reads.

| Component | Bash | PowerShell |
|---|---|---|
| Common config files | `~/.bashrc` for interactive non-login Bash; login profile files like `~/.bash_profile` depending on mode | Profile files identified via `$PROFILE`, per user/host |
| Reload config in session | `source ~/.bashrc` (if the file exists and is appropriate) | `. $PROFILE` (if profile exists and contents are verified) |
| Skip profiles when testing | `bash --noprofile --norc` to bypass many Bash startup mechanisms | `pwsh -NoProfile` or `powershell -NoProfile` |
| Default scope of an assignment | Current shell session, except subshell environments | Current PowerShell scope |

How a shell starts also depends on **login/non-login**, **interactive/non-interactive**, distribution, and how the terminal/IDE launches the shell. Do not assume a specific config file is always loaded in every session.

You can inspect the PowerShell profile path without editing files:

```powershell
$PROFILE
Test-Path -LiteralPath $PROFILE
```

In Bash, `printf '%s\n' "$-"` displays shell option flags; if the string contains `i`, the shell is interactive. Check `shopt -q login_shell` if you need to know whether Bash is a login shell.

**Persistence is a separate decision:** if you want aliases/functions available every time a new session opens, save them to the right startup config file after verifying which file the shell reads. For application environment variables, choose a configuration mechanism appropriate to the OS and required scope; editing a variable in one session does not automatically update persistent configuration.

## 10. Command Name Precedence: Aliases and Functions Can Shadow External Commands

A session can define an alias or function with the same name as an existing command. This changes **which command actually runs**, even when `PATH` does not change.

In Bash:

```bash
type -a echo
type -a ls
command -v ls
```

`type -a` lists all name resolutions Bash recognizes: aliases, functions, built-ins, and executable paths. `command` can bypass function lookup when invoking a command name; `builtin` requests a built-in if available. Keep in mind that aliases can still expand during parsing before `command` runs.

In PowerShell:

```powershell
Get-Command ls -All
Get-Command Get-ChildItem -All
Get-Alias | Select-Object -First 5 Name, Definition
```

PowerShell's command resolution order normally prioritizes **alias → function → cmdlet → external program**. `Get-Command -All` helps detect shadowed names. Use full cmdlet names or executable paths when explicit behavior is needed in scripts.

## 11. Verifiable and Reversible Practice

### Practice A: Bash State

Open an interactive Bash session. Run inside a subshell so changes do not remain in your main session:

```bash
(
  lesson_var='temporary'
  export LP_SHELL_LESSON_MODE='practice'
  set -o pipefail
  shopt -s nullglob

  lesson_func() {
    local who="${1:-learner}"
    printf 'Hello %s; mode: %s\n' "$who" "$LP_SHELL_LESSON_MODE"
  }

  lesson_func 'Lan'
  declare -p lesson_var
  type -a lesson_func
  printf 'pipefail: '
  set -o | grep '^pipefail'
)

printf 'After subshell: <%s>\n' "${lesson_var-<gone>}"
```

**Expected observation:** inside the subshell, the variable, function, and options are all recognized. Back in the parent shell, `lesson_var` has no new value; modifications made only in the subshell do not alter the parent shell's state.

### Practice B: PowerShell State

```powershell
& {
    $lessonVar = 'temporary'
    Set-Alias -Name ll007 -Value Get-ChildItem

    function Show-Lesson {
        param([string]$Name)
        "Hello $Name"
    }

    Show-Lesson -Name 'Lan'
    Get-Alias -Name ll007
    Get-Command Show-Lesson
    Get-Variable lessonVar
}

Get-Command Show-Lesson -ErrorAction SilentlyContinue
Get-Alias -Name ll007 -ErrorAction SilentlyContinue
```

**Expected observation:** inside `& { ... }`, the alias, function, and variable all exist; outside the block, definitions created solely in the child scope are no longer available. No files or PowerShell profiles need to be modified.

### Practice C: Troubleshooting State-Dependent Failures

Suppose a script works on machine A but machine B reports "command not found" or "The term ... is not recognized". Check in order:

1. Does the invoked name resolve to an alias, function, cmdlet, builtin, or external program?
2. Is the current shell Bash or PowerShell; do versions and startup modes match?
3. Do the relevant variables exist, live in the right scope, and get exported/passed to child processes when needed?
4. Do options controlling globs, errors, or pipelines differ between the two sessions?
5. Does the script depend on aliases/functions from a user's personal profile file?

Only once you know which piece of state differs do you have a solid basis to edit the script or configuration.

## 12. Common Mistakes and How to Avoid Them

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| Variable prints correctly in current shell but is empty in child program | Bash missing `export`; or PowerShell only created `$name`, not `$env:NAME` | Check `export -p` or `Env:`; pass values via parameters when appropriate |
| Variable modified inside a Bash pipeline loop is unchanged outside | Loop runs in a subshell due to the pipeline | Check execution context; consider input redirection or structures not depending on cross-subshell mutation |
| Alias works manually, fails in Bash script | Non-interactive Bash normally disables alias expansion; aliases expand at parse time | Use functions or full commands in scripts |
| PowerShell function sets a variable, yet outside the function the old value remains | Function has a local scope | Return results from the function and assign at the call site; use explicit scopes only when needed |
| `$env:...` changes inside `& { }` persist afterward | Environment variables belong to the process, not only PowerShell scope | Save old value and restore it after testing |
| Opening a new terminal loses aliases or functions | Definitions lived only in the old session | Save in the appropriate profile if needed long-term |
| Script only works on the author's machine | Relies on undeclared variables, options, aliases, or shell version | Validate input conditions and set state explicitly in the script |
| `PATH` points to an unintended executable | Directory order or name shadowed by alias/function | Bash: `type -a`; PowerShell: `Get-Command -All` |

When automating, avoid printing secrets into logs, avoid `set -x` around secret handling, and do not put tokens into profiles just for typing convenience. Tested commands and scripts should initialize the state they need, pass inputs transparently, and return verifiable exit codes.

## 13. Self-Assessment Questions

1. Bash has `token='abc'`, yet `bash -c 'echo "$token"'` does not see the value. Why? What are two suitable ways to pass the value?
2. Does `export` make a Bash variable persist after closing and reopening the terminal?
3. How does a Bash alias differ from a function when parameters and conditional logic are needed?
4. When enabling `set -o pipefail` inside `(...)`, does that option persist in the parent shell?
5. How do `$mode` and `$env:MODE` differ in PowerShell?
6. After running `& { $value = 'new' }`, why might `$value` in the parent scope remain unchanged while `$env:MODE` modified inside the block still takes effect?
7. When a script behaves differently across two machines, why inspect aliases, functions, and options before changing business logic?

**Suggested answers:** (1) The Bash variable was not exported; you can `export` when genuinely needed or pass via argument; (2) no; (3) an alias is a name/syntax substitution, whereas a function has structure and parameters; (4) no; (5) PowerShell variable vs. process environment; (6) PowerShell scope differs from the shared process environment; (7) because session state can alter arguments, command resolution, or error handling.

A shell session is a **stateful execution environment**. Variables hold data, options control behavior, aliases change how commands are invoked, and functions encapsulate operations. Once you understand the scope of each state category and the differences between Bash and PowerShell, you can write consistent scripts, limit side effects, and verify results across different sessions.
