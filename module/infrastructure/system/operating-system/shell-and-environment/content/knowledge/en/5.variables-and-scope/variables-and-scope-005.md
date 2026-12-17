# Scope in Sessions, Functions, Scripts, and Child Shells

> **Chapter:** Variables and Scope  
> **Context:** When working with Bash or PowerShell, a variable may be visible in the open session yet vanish when invoking another program; a function may read a caller's variable yet should not accidentally overwrite it; and a script may alter the current shell's variables or change only its own state. Understanding **scope**, **lifetime**, and **environment inheritance** properly is the foundation for writing reliable scripts, controlling processes, and configuring environments.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **visibility scope**, **lifetime**, **mutability**, and **environment variable inheritance**.
2. Predict the effect of functions, directly executed scripts, sourced scripts, and child shells/processes in **Bash**.
3. Use `local`, `export`, `source`, subshells, and Bash command invocation syntax for their intended purposes.
4. Explain **Global**, **Script**, **Local**, and **Private** scopes in **PowerShell**; distinguish `$name`, `$script:name`, and `$env:NAME`.
5. Distinguish PowerShell's **call operator** `&` from **dot-sourcing** `.`, and understand why environment variables can change even when regular script variables do not leak out.
6. Write and test code snippets demonstrating scope without polluting your terminal state, and diagnose "variable exists here but disappears elsewhere" bugs.

### 1.1. Prerequisites

You should know how to open Bash/PowerShell, assign basic variables, read the current directory, and run a command. Examples use dummy variable names; no administrator privileges or secret values are required.

## 2. Scope is not synonymous with environment

Throughout this lesson, always ask four questions about a variable:

| Question | Meaning | Example |
|---|---|---|
| **Where is it visible?** | Scope: which code can read the variable name? | Can a function read a variable declared outside the function? |
| **Where can it be modified?** | Does an assignment create a new variable in the current scope or update an existing one? | Does modifying `$value` inside a function change the caller? |
| **How long does it last?** | Lifetime: does the variable survive after the function, script, or session ends? | Does the variable still exist after closing the terminal? |
| **Does it cross process boundaries?** | Environment: what values does a child program receive at launch? | Can `bash -c` or `pwsh -Command` read the variable? |

**Shell/script variables** are state managed by the shell language. **Environment variables** are name/value pairs that can be placed into a process's environment and passed to child processes when created. The two concepts are related, not identical.

~~~text
Terminal session
   |
   v
Running shell (process A)
   |  Shell variables / PowerShell scopes
   |  Process A's environment
   |
   +--> Function / script running in the same process
   |       May have its own scope, still same process
   |       How variables are read/modified depends on the language
   |
   +--> Child process B (new shell or external program)
           Receives initial environment from A (usually a copy)
           Has its own variables and CWD
           Changes in B do not propagate back to A automatically
~~~

**Key point:** Scope is a language and runtime rule; a **process boundary** is an operating system rule. A function introduces a new scope yet stays within the same process. Conversely, launching a child shell creates a new process, which can inherit the environment without inheriting every regular variable of the parent shell.

## 3. Timeline across sessions, functions, scripts, and processes

| Context | Regular variables | Environment | What happens on exit? |
|---|---|---|---|
| **Interactive Bash session** | Variables belong to the open shell; not in the environment by default. | Only names exported via `export` or already present in the environment. | Session variables are generally lost when the shell exits. |
| **Bash function** | Reads/modifies variables per Bash scope; `local` creates a call-local variable. | Can use/update the exported environment of the same shell. | `local` variables expire when the function returns. |
| **Bash script run via `bash file.sh`** | The shell running the script is a separate process. | Receives the environment passed from the caller. | Changes do not automatically return to the parent shell. |
| **`source`d Bash file** | Commands execute in the current shell and can modify current variables. | Can export or unset within that same shell. | Changes can persist after sourcing finishes. |
| **Bash subshell `(...)`** | Starts with parent shell state copied into the subshell context. | Has the environment as of creation time. | Modifications inside the subshell do not propagate back to the parent shell. |
| **PowerShell function/script** | Usually has a child scope; can read many parent-scope variables, while assignments usually create/update in current scope. | `$env:NAME` belongs to the running process's environment. | Child-scope regular variables vanish when the scope exits; environment changes can persist in the process. |
| **New PowerShell process** | Creates a separate session and scope. | Usually inherits a copy of the environment passed at creation. | Changes in the child process do not modify the parent. |

These rules are the common defaults. Special syntax such as dot-sourcing, scope qualifiers, modules, runspaces, pipelines, subshells, or external command invocations changes the observation point; the following sections explain each case.

## 4. Bash: shell variables and environment variables

### 4.1. Assigning does not mean exporting

~~~bash
project_name='demo'
export APP_MODE='development'

printf 'project=%s\n' "$project_name"
printf 'mode=%s\n' "$APP_MODE"
~~~

Both variables are readable in the current Bash shell. However, `project_name` is only a shell variable (assuming it was not exported earlier); `APP_MODE` is marked to be passed into child process environments.

Observe by launching a child Bash:

~~~bash
project_name='demo'
export APP_MODE='development'

bash -c 'printf "child project=<%s> mode=<%s>\n" "$project_name" "$APP_MODE"'
~~~

In a clean environment for these two names, expected output:

~~~text
child project=<> mode=<development>
~~~

`bash -c` creates a child Bash. `project_name` is unexported so it does not cross the process boundary automatically; `APP_MODE` is passed because it was exported. In this example, single quotes wrapping the child command prevent the **parent shell** from expanding `$project_name` and `$APP_MODE` before calling.

### 4.2. Export, unset, and temporary assignment for one command

~~~bash
color='blue'
export color                # Mark existing variable as exported.
unset color                 # Remove variable/attribute associated with that name in current shell.

APP_MODE=test bash -c 'printf "mode=%s\n" "$APP_MODE"'
~~~

On the last line, `APP_MODE=test` is placed before **a single command**, so that value is passed into the invoked command's environment. Temporary per-command assignment is not a way to update persistent machine configuration.

These statements have different meanings:

~~~bash
NAME=value            # Create/update shell variable NAME.
export NAME=value     # Assign and mark for export.
unset NAME            # Delete variable NAME in the running shell.
~~~

There is no `$` on the **left-hand side** of a normal Bash assignment. Do not put spaces around `=`. When reading the variable back, use `"$NAME"` to preserve spaces and avoid unintended globbing.

### 4.3. Environment flows downward, never syncs backward automatically

~~~bash
export LESSON_STATE='parent'
bash -c 'LESSON_STATE="child"; printf "in child: %s\n" "$LESSON_STATE"'
printf 'in parent: %s\n' "$LESSON_STATE"
~~~

Output:

~~~text
in child: child
in parent: parent
~~~

A child process's environment is usually created from the parent's environment **at launch time**. The child can modify its own copy, but it does not modify the parent's environment. Nor can a parent process, by default, update the environment of an **already-running** child process by changing a variable later.

> Exporting a variable only controls whether its value is passed to child processes. It is not a two-way shared-state mechanism, does not create a config file, and does not guarantee the variable will appear in a new terminal opened later.

## 5. Bash: scope inside functions

### 5.1. Functions can modify outer variables

~~~bash
status='before'

change_status() {
    status='after'
}

change_status
printf 'status=%s\n' "$status"
~~~

Output:

~~~text
status=after
~~~

Bash does not automatically create separate copies of **every** variable upon entering a function. If an assignment targets an existing variable not shadowed by `local`, the function can change the value visible to the caller. That is why Bash functions should avoid mutating shared state unintentionally.

### 5.2. Using `local` to keep variables inside a function call

~~~bash
status='before'

inspect_status() {
    local status='inside'
    printf 'function: %s\n' "$status"
}

inspect_status
printf 'caller: %s\n' "$status"
~~~

Output:

~~~text
function: inside
caller: before
~~~

`local` is a **Bash builtin** that can be used inside a function to create a variable local to that call. Do not use `local` as a regular assignment statement at top level. When the function finishes, the previously shadowed value becomes accessible again.

A useful pattern when handling paths:

~~~bash
read_workspace() {
    local workspace=$1
    local input_file

    input_file="$workspace/config/app.yml"
    printf 'Will read: %s\n' "$input_file"
}
~~~

Here `workspace` and `input_file` stay inside the function, reducing the risk of altering variables used elsewhere in the script. When passing arguments containing spaces, the caller should quote them: `read_workspace "./my project"`.

### 5.3. Bash uses dynamic scoping for `local`

A `local` variable in a calling function can be seen by a function called from it, unless shadowed by a new local declaration:

~~~bash
show_theme() {
    printf 'theme=%s\n' "$theme"
}

outer() {
    local theme='dark'
    show_theme
}

theme='light'
outer
printf 'after=%s\n' "$theme"
~~~

Output:

~~~text
theme=dark
after=light
~~~

This differs from the naive explanation that "a local variable is visible only inside the exact function body." Bash resolves variables along the active function call chain. This mechanism can be useful in certain scripts, yet it can make a function depend on variables secretly provided by its caller. For testability, **prefer explicit parameter passing** when designing reusable functions.

### 5.4. Conditionals and loops do not create separate scopes

~~~bash
answer='initial'
if true; then
    answer='from if'
fi

for item in one two; do
    last_item=$item
done

printf '%s / %s\n' "$answer" "$last_item"
~~~

Typical output:

~~~text
from if / two
~~~

`if`, `for`, and braces `{ ...; }` **do not automatically create an independent variable scope** in Bash. Scope boundaries must be evaluated based on functions, `local`, subshells, or specific command execution rules.

## 6. Bash: executed scripts vs. sourced scripts

Suppose `set-values.sh` contains:

~~~bash
# set-values.sh
lesson_value='from-file'
export LESSON_ENV='from-file'
~~~

And the interactive Bash shell currently has:

~~~bash
lesson_value='caller'
export LESSON_ENV='caller'
~~~

### 6.1. Running a script in a child Bash

~~~bash
bash ./set-values.sh
printf 'value=%s, env=%s\n' "$lesson_value" "$LESSON_ENV"
~~~

Output in the **parent shell** remains:

~~~text
value=caller, env=caller
~~~

`bash ./set-values.sh` spawns another Bash process. Variables inside the script modify the child shell; even if the script exports a variable, that update does not automatically return to the parent.

Running the file directly via `./set-values.sh` also typically creates a separate process if the script has a valid shebang and execute permissions on a suitable system. The filename does not determine scope; **how it is invoked** determines where the code runs.

### 6.2. Sourcing a file in the open shell

~~~bash
. ./set-values.sh
# Equivalent Bash syntax: source ./set-values.sh
printf 'value=%s, env=%s\n' "$lesson_value" "$LESSON_ENV"
~~~

Output:

~~~text
value=from-file, env=from-file
~~~

`.` or `source` is a Bash builtin that runs file contents **in the current shell**. Changes such as variable assignments, exports, functions, aliases, or `cd` can persist after the file finishes. Therefore, only source files with a trusted origin and clear purpose.

| How a file is run in Bash | Where it executes | Can it modify parent shell variables? |
|---|---|---|
| `bash ./file.sh` | New Bash process. | No, via normal variable assignment. |
| `./file.sh` | Script execution process, per interpreter/shebang and permissions. | No, via normal variable assignment. |
| `. ./file.sh` | Current shell. | Yes. |
| `source ./file.sh` | Current shell. | Yes. |
| `( . ./file.sh )` | Subshell. | Does not affect parent shell variables. |

## 7. Bash: subshells, command substitution, and pipelines

### 7.1. Parentheses create a subshell

~~~bash
mode='parent'

(
    mode='subshell'
    printf 'inside=%s\n' "$mode"
)

printf 'outside=%s\n' "$mode"
~~~

Output:

~~~text
inside=subshell
outside=parent
~~~

A `( ... )` group executes in a subshell environment. It sees an appropriate initial snapshot of state from the parent, but changes inside do not persist upon returning to the parent. Do not confuse this with `{ ...; }`: brace grouping in Bash normally runs in the **current shell**.

### 7.2. Command substitution also creates a boundary

~~~bash
count='outer'

result=$(
    count='inner'
    printf '%s' "$count"
)

printf 'result=%s; count=%s\n' "$result" "$count"
~~~

Output:

~~~text
result=inner; count=outer
~~~

`$(...)` captures **stdout** of the inner command into the outer assignment's value. The inner assignment `count='inner'` does not write back to the parent scope. When using command substitution in real scripts, remember how Bash handles trailing newlines in output and quoting where the result is used.

### 7.3. Pipelines can create unexpected subshells

~~~bash
value='start'
printf '%s\n' changed | while IFS= read -r item; do
    value=$item
done

printf '%s\n' "$value"
~~~

In standard Bash configurations, a `while` loop sitting inside a pipeline element typically runs in a subshell, so the value outside the loop stays `start`. However, Bash has the `lastpipe` option and job-control conditions that can allow the **last element** to run in the current shell. Thus the result depends on configuration.

If the goal is to update a variable in the current shell, use **input redirection** or **process substitution** where supported:

~~~bash
value='start'

while IFS= read -r item; do
    value=$item
done < <(printf '%s\n' changed)

printf '%s\n' "$value"
~~~

Bash typically outputs `changed` because the `while` loop body is not a pipeline segment. `<(...)` is Bash process substitution syntax with environment limitations; it is not PowerShell syntax.

## 8. PowerShell: scopes of regular variables

PowerShell has an explicit scope system with lookup rules walking from the current scope up to parent scopes. Common scopes:

| PowerShell scope | Meaning | Example syntax |
|---|---|---|
| **Global** | Top-level scope of the current PowerShell session. | `$global:lessonValue` |
| **Script** | Scope of the current script; meaningful when code runs in a `.ps1` file. | `$script:lessonValue` |
| **Local** | Current scope, such as a function's scope. | `$local:lessonValue` |
| **Private** | Variable marked so child scopes cannot access it via normal lookup. | `$private:lessonValue` |

An unqualified variable such as `$lessonValue` is resolved by PowerShell according to scope rules. When **reading**, a command can obtain a value from a parent scope. When **assigning**, a command in a child scope normally creates or updates the name in the **current scope**; being able to read a parent variable does not mean an unqualified assignment modifies the parent variable.

### 8.1. Function reads parent variable yet assigns in child scope

~~~powershell
$lessonValue = 'outer'

function Test-LocalScope {
    Write-Output "before=$lessonValue"
    $lessonValue = 'inner'
    Write-Output "inside=$lessonValue"
}

Test-LocalScope
Write-Output "after=$lessonValue"
~~~

Output:

~~~text
before=outer
inside=inner
after=outer
~~~

Upon entering the function, PowerShell creates a child scope. The first read finds `$lessonValue` in the parent scope. The assignment creates/updates the name in the function's scope, so the outer value remains intact after the function returns.

### 8.2. Specifying scope to modify a variable intentionally

Inside a `.ps1` script, you can use `$script:...` so functions in the same script access shared state:

~~~powershell
# Example inside the same .ps1 file
$script:attempts = 0

function Register-Attempt {
    $script:attempts += 1
}

Register-Attempt
Register-Attempt
Write-Output "attempts=$script:attempts"
~~~

Output is `attempts=2`. If run at an interactive prompt, the script scope may correspond to the session's global scope; inside modules or `.ps1` files, scopes behave according to their context. Interpret qualifiers within the **execution context**, not merely from the variable name.

`$global:...` lets you affect the session's global scope, but should be restricted because it creates hard-to-test dependencies or affects other commands. For reusable functions, prefer input parameters and return values.

### 8.3. Private is not a secret vault

~~~powershell
function Test-Private {
    $private:internalNote = 'demo'
    Write-Output $internalNote
}

Test-Private
~~~

`$private:...` restricts lookup from child scopes per PowerShell semantics; it **does not** encrypt or protect the value from the running process or anyone controlling the session. Do not rely on Private, local scope, or environment variables to store passwords long-term.

### 8.4. Inspecting variables by scope

~~~powershell
Get-Variable -Name lessonValue -ErrorAction SilentlyContinue
Get-Variable -Scope Local -ErrorAction SilentlyContinue |
    Select-Object -First 5 -Property Name, Value
~~~

`Get-Variable` is for PowerShell variables; environment variables are accessed via the `Env:` provider / `$env:...` syntax. They are not the same variable table.

## 9. PowerShell: scripts, call operator, and dot-sourcing

Suppose `set-values.ps1` contains:

~~~powershell
# set-values.ps1
$lessonValue = 'from-script'
~~~

In the current PowerShell session:

~~~powershell
$lessonValue = 'caller'

& './set-values.ps1'
Write-Output "after call: $lessonValue"

. './set-values.ps1'
Write-Output "after dot-source: $lessonValue"
~~~

Expected output:

~~~text
after call: caller
after dot-source: from-script
~~~

- `&` is the **call operator**. For scripts, PowerShell executes in a child scope by default; normal script variable assignments do not write back to the caller scope.
- `.` is the **dot-sourcing operator**. It executes the script contents in the current scope so created or modified variables/functions can persist in the caller.
- The space after the dot in `. './set-values.ps1'` is required to distinguish dot-sourcing from a path literal.

Do not equate executing a `.ps1` file with `&` to launching **a new PowerShell process**. When called with `&` from the same session, the script typically runs in the **same PowerShell process**, differing only in regular variable scope.

### 9.1. Scripts and functions: input parameters instead of global variables

~~~powershell
function Get-DisplayName {
    param([string]$UserName)

    $result = "User: $UserName"
    return $result
}

$label = Get-DisplayName -UserName 'Lan Nguyen'
Write-Output $label
~~~

`$result` belongs to the function scope and is returned as **output**. The caller does not need to read `$result` externally. This gives functions a clear data contract with fewer hidden state dependencies.

In Bash, the analogous idea is accepting positional parameters and writing data to stdout:

~~~bash
display_name() {
    local user_name=$1
    printf 'User: %s\n' "$user_name"
}

label=$(display_name 'Lan Nguyen')
printf '%s\n' "$label"
~~~

Note: Bash stdout is a text stream, whereas PowerShell passes **objects** through the pipeline; output and error handling should follow each shell's ecosystem.

## 10. PowerShell: regular scope differs from `$env:`

This is a difference that easily trips up people used to Bash:

~~~powershell
$lessonValue = 'parent'
$env:LESSON_MODE = 'parent-env'

& {
    $lessonValue = 'inside-block'
    $env:LESSON_MODE = 'inside-block-env'
    Write-Output "inside var=$lessonValue; env=$env:LESSON_MODE"
}

Write-Output "outside var=$lessonValue; env=$env:LESSON_MODE"
~~~

Typical output within one PowerShell session:

~~~text
inside var=inside-block; env=inside-block-env
outside var=parent; env=inside-block-env
~~~

**Explanation:** the call operator on a script block in this example runs in a child scope, so assigning `$lessonValue` does not overwrite the parent value. However, `$env:LESSON_MODE` is a **process-level** environment variable; both scopes share the same process, so updating the environment takes effect for subsequent commands in that process.

The same principle applies when a `.ps1` file runs in a child scope of the **same** PowerShell process: an assignment to `$env:LESSON_MODE` can still be visible to the caller after the script ends. Do not infer its behavior from the scope of `$lessonValue`.

### 10.1. Spawning a new PowerShell process is different

If you launch `pwsh -NoProfile -Command ...` (PowerShell 7+) or `powershell.exe -NoProfile -Command ...` (Windows PowerShell where available), that is a **new process**.

~~~powershell
# Illustrative example; pick a PowerShell executable actually present on the machine.
$env:LESSON_MODE = 'parent'
pwsh -NoProfile -Command '$env:LESSON_MODE = "child"; Write-Output "child=$env:LESSON_MODE"'
Write-Output "parent=$env:LESSON_MODE"
~~~

Output when `pwsh` is present:

~~~text
child=child
parent=parent
~~~

The child process starts with the environment passed from the parent, yet the child's changes do not write back to the parent. On Windows PowerShell 5.1 without `pwsh`, substitute the appropriate executable name rather than pasting the command on a machine lacking it.

### 10.2. Other scopes and environments

PowerShell also has module scopes, runspaces, remote sessions, and jobs. You cannot assume a regular variable in session A is automatically visible in a job or session B. Data needed by a separate task must use an explicit mechanism: parameters, initial environment, files, pipelines, communication channels, or appropriate serialization.

## 11. Comparison table of Bash and PowerShell behavior

| Scenario | Bash | PowerShell |
|---|---|---|
| Assign variable in session | `x=one`. | `$x = 'one'`. |
| Pass value to child program | `export X=one`. | `$env:X = 'one'`. |
| Read environment variable | `"$X"` once placed into environment. | `$env:X` (distinct from `$X`). |
| Function reads parent variable only | Visible per Bash name resolution; `local` has dynamic scoping. | Usually searches from current scope up to parent scopes. |
| Function assigns an existing outer variable name | Can modify outer variable unless declared `local`. | Usually assigns in function scope, without modifying parent variable. |
| Keep variable inside function only | `local x=one`. | Assigning `$x = 'one'` defaults to function scope; `$local:x` also exists. |
| Script run in a new process | `bash file.sh`. | `pwsh -File file.ps1` or corresponding executable. |
| Script in same process with separate scope | Not directly analogous to regular Bash script execution; functions are a useful comparison. | `& './file.ps1'`. |
| Load file into current scope | `source file.sh` or `. file.sh`. | `. './file.ps1'`. |
| Subshell/variable-isolating group | `( commands )`. | Child scope of function/script block; **does not** isolate `$env:` within the same process. |
| Child modifies parent variable | Not automatically. | No if it is a **different process**; child scopes in the same process can still affect `$env:`. |
| Persistence after closing terminal | Session changes are not persisted automatically. | Process environment changes are not persisted automatically. |

## 12. Bash hands-on lab: predict scopes yourself

**Preparation:** use Bash, choose a writable working directory that does not already have a folder named `scope-lab`. The entire lab runs inside an outer subshell so it will not alter variables or the CWD of your open terminal; the exercise creates one directory and one illustrative script file. If any step fails, check your location before continuing.

~~~bash
(
    mkdir -- scope-lab || exit 1
    cd -- scope-lab || exit 1

    lesson_value='parent'
    export LESSON_ENV='parent-env'

    show_local() {
        local lesson_value='function-local'
        printf 'function=%s\n' "$lesson_value"
    }

    show_local
    printf 'after function=%s\n' "$lesson_value"

    (
        lesson_value='in-subshell'
        LESSON_ENV='subshell-env'
        printf 'subshell value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
    )
    printf 'after subshell value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"

    cat > './helper.sh' <<'SH'
lesson_value='from-script'
export LESSON_ENV='script-env'
printf 'helper value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
SH

    bash ./helper.sh
    printf 'after bash value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"

    . ./helper.sh
    printf 'after source value=%s env=%s\n' "$lesson_value" "$LESSON_ENV"
)
~~~

**Expected answer:**

~~~text
function=function-local
after function=parent
subshell value=in-subshell env=subshell-env
after subshell value=parent env=parent-env
helper value=from-script env=script-env
after bash value=parent env=parent-env
helper value=from-script env=script-env
after source value=from-script env=script-env
~~~

Explanation: `local` keeps the variable inside the function from overwriting the outer variable; the subshell modifies its own copy; `bash ./helper.sh` creates a separate process; `. ./helper.sh` runs in the lab's current shell. The outermost subshell protects your interactive shell from lab changes.

### 12.1. Extension check: is the environment actually passed?

Run in a new Bash instance or subshell:

~~~bash
(
    lesson_private='only-here'
    export LESSON_PUBLIC='visible-to-child'
    bash -c 'printf "private=<%s> public=<%s>\n" "$lesson_private" "$LESSON_PUBLIC"'
)
~~~

Expected output:

~~~text
private=<> public=<visible-to-child>
~~~

Explain in your own words why the child shell knows `LESSON_PUBLIC` yet does not automatically know `lesson_private`.

## 13. PowerShell hands-on lab: regular variables and environment

**Preparation:** open PowerShell in a directory where you have permission to create files and no `scope-lab` folder exists yet. Run this lab independently of the Bash lab. `.ps1` scripts require an environment whose current execution policy permits running scripts; if the environment is restricted, read the code and predict the output without altering the policy unnecessarily. The outer `& { ... }` creates a test scope so lab regular variables do not modify the caller.

~~~powershell
& {
$previous = Get-Location
$hadEnvironmentValue = Test-Path -LiteralPath 'Env:LESSON_ENV'
$oldEnvironmentValue = $env:LESSON_ENV

try {
    New-Item -ItemType Directory -Path './scope-lab' -ErrorAction Stop | Out-Null
    Set-Location -LiteralPath './scope-lab' -ErrorAction Stop

    $lessonValue = 'parent'
    $env:LESSON_ENV = 'parent-env'

    function Test-FunctionScope {
        $lessonValue = 'function-local'
        Write-Output "function=$lessonValue"
    }

    Test-FunctionScope
    Write-Output "after function=$lessonValue"

    & {
        $lessonValue = 'script-block-local'
        $env:LESSON_ENV = 'block-env'
        Write-Output "block value=$lessonValue env=$env:LESSON_ENV"
    }
    Write-Output "after block value=$lessonValue env=$env:LESSON_ENV"

    $scriptBody = @'
$lessonValue = 'from-script'
$env:LESSON_ENV = 'script-env'
Write-Output "helper value=$lessonValue env=$env:LESSON_ENV"
'@
    Set-Content -LiteralPath './helper.ps1' -Value $scriptBody

    & './helper.ps1'
    Write-Output "after call value=$lessonValue env=$env:LESSON_ENV"

    . './helper.ps1'
    Write-Output "after dot-source value=$lessonValue env=$env:LESSON_ENV"
}
finally {
    Set-Location -LiteralPath $previous.Path
    if ($hadEnvironmentValue) {
        $env:LESSON_ENV = $oldEnvironmentValue
    }
    else {
        Remove-Item -LiteralPath 'Env:LESSON_ENV' -ErrorAction SilentlyContinue
    }
    Remove-Item Function:Test-FunctionScope -ErrorAction SilentlyContinue
}
}
~~~

**Expected answer when run in one PowerShell session where script execution is permitted:**

~~~text
function=function-local
after function=parent
block value=script-block-local env=block-env
after block value=parent env=block-env
helper value=from-script env=script-env
after call value=parent env=script-env
helper value=from-script env=script-env
after dot-source value=from-script env=script-env
~~~

**Reading the results across boundaries:**

- Functions and script blocks invoked via `&` have child scopes; assigning `$lessonValue` does not overwrite the outer value.
- Assigning `$env:LESSON_ENV` in the script block and `.ps1` file modifies the environment of the **same process**, so it remains visible when control returns to the caller.
- `& './helper.ps1'` runs the script in a child scope; `. './helper.ps1'` runs in the current scope and can therefore modify `$lessonValue`.
- The `finally` block restores the CWD and initial environment value, and removes the lab function; the outer `& { ... }` scope protects the caller's regular variables. The sample file remains in the lab folder for inspection; if no longer needed, verify its name and path before cleaning up.

**Lab limitation:** dot-sourcing in the experiment modifies `$lessonValue` of the **lab scope**, illustrating the effect without changing that name in the caller scope. The process environment is still shared while the lab runs and is restored in `finally`. If you need complete isolation from process-wide changes or want to run untrusted code, use **a separate PowerShell process** and only run code you have reviewed.

## 14. Common mistakes when designing or debugging

### 14.1. "I already assigned the variable, yet `bash -c` doesn't see it"

Check whether the variable was exported. `name=value` in Bash creates only a shell variable; `export name` or `export name=value` marks it for child command environments. Also check quoting so the variable expands in the child shell rather than the parent shell.

### 14.2. "A Bash function modifies the caller's data"

Check if the function forgot to declare `local` for temporary variables. Avoid generic names like `result`, `status`, or `path` at global scope if functions are reused in many places. For shared variables, clearly define ownership and mutation contracts.

### 14.3. "A PowerShell function assigns a variable, yet the caller still sees the old value"

Under normal scoping rules, assigning `$value` inside a function modifies the function's local variable. If you actually want to share a result, **return a value** or use a result object. Use `$script:...` or `$global:...` only when it is an intentional design choice.

### 14.4. "Running a config file has no effect"

In Bash, `bash config.sh` runs in a different process; to modify the current session, use `source config.sh`. In PowerShell, `& './config.ps1'` uses a child scope for regular variables; to let the file update the caller's scope, use `. './config.ps1'`. Only load trusted files because the code can alter many aspects of session state.

### 14.5. "A PowerShell script called with `&` still changed an environment variable"

This can happen because `& './script.ps1'` creates a **child scope within the same process**. `$env:NAME` belongs to the process environment and is not isolated by a child scope. If you need environment isolation as well, launch another PowerShell process or save/restore values around the code block.

### 14.6. "Passing variables to background tasks or CI behaves differently from the terminal"

New processes, jobs, containers, CI runners, or remote sessions can have separately configured environments. Variables set in your personal terminal do not automatically appear in every other environment. Define inputs explicitly via parameters, runner-supplied environment variables, config files, or an appropriate secret manager.

### 14.7. "Local/private variables mean it's safe to store passwords"

No. Scope and lifetime only control name access inside a program; they do not protect secrets from logs, process inspection, crash dumps, or system access permissions. Avoid printing the full environment or logging sensitive values. Use secret management appropriate for your deployment environment.

### 14.8. "Changing an environment variable in the terminal changes PATH permanently"

In Bash, `export PATH=...` changes PATH for that shell and eligible child processes. In PowerShell, `$env:PATH = ...` changes the environment of the PowerShell process. These operations **do not automatically persist across all terminals or the system**. For long-term configuration, consider startup/profile files, shells, the OS, and permissions, and never prepend untrusted directories to PATH.

## 15. Scope checklist before writing scripts

| When you need… | Testable design approach |
|---|---|
| Temporary variables in a Bash function | Use `local`, choose clear names, and pass parameters. |
| Result from a Bash function | Print data to stdout if appropriate, or return status via exit code; avoid mutating hidden globals. |
| Result from a PowerShell function | Return an object/value via output; accept inputs via parameters. |
| Shared state among functions in the same PowerShell script | Use `$script:...` intentionally and document where it changes. |
| Configuration supplied to a child process | Bash: `export`; PowerShell: `$env:...` or process arguments. |
| Running a script without affecting caller variables | Bash: run in a separate process; PowerShell: mind the boundary between child scope and environment. |
| Loading configuration into the current session | Bash: `source`; PowerShell: dot-sourcing, from trusted files only. |
| Complete isolation of environment changes | Use a separate process and explicit input-passing mechanisms. |
| Running a script across multiple environments | Declare required parameters, check presence of env/commands/PATH, and handle missing config clearly. |
| Automation error control | Check status/exceptions where they occur; do not use a global scope variable as the sole error channel. |

### 15.1. Self-check questions

1. In Bash, how do `x=1` and `export x=1` differ when calling `bash -c`?
2. Why does a Bash function modify a global variable if `local` is not declared?
3. Can a Bash `local` variable be read by a nested function in the call chain?
4. What is the output of `x=outer; ( x=inner ); printf '%s\n' "$x"` in Bash?
5. Why do assignments inside `$(...)` usually not change variables in the parent shell?
6. When can a Bash `while` loop in a pipeline cause variable changes inside it not to persist in the caller?
7. How do `bash setup.sh` and `source setup.sh` differ?
8. In PowerShell, a function can read a parent-scope variable; when assigning an unqualified name, which scope does it normally modify?
9. What problem does `$script:count` solve inside a PowerShell script file?
10. Does PowerShell `& './setup.ps1'` always spawn a new process?
11. Why can `$env:MODE` remain changed after a PowerShell script runs via `&`?
12. If a child process changes `$env:MODE`, does the parent process automatically receive that change?
13. To let a function share results with its caller without modifying globals, what do you prefer in each shell?
14. Why can't local/private scope replace secret management?

### 15.2. Short answers

1. `export` places the variable into the environment passed to child processes; plain assignment does not.
2. Because a Bash function can by default reference and assign variables visible in outer scopes.
3. Yes, Bash uses dynamic scoping for `local` along the active call chain.
4. `outer`; changes inside a subshell do not propagate back to the parent shell.
5. Command substitution normally runs in a subshell environment, returning stdout rather than returning variable assignments.
6. Many Bash configurations run pipeline components in subshells; exceptions exist such as `lastpipe`.
7. Running in a separate process versus executing within the current shell.
8. Normally the running function's own scope.
9. Sharing/updating script-scoped state among related functions.
10. No; scripts called with `&` usually run in a child scope of the same PowerShell process.
11. Because `$env:` modifies the process environment shared by both scopes.
12. Not automatically; child and parent process environments do not sync backward.
13. Bash: parameters + stdout/exit status; PowerShell: parameters + output objects/values.
14. Because scope does not encrypt, securely hide, or manage the lifecycle of secrets in the system.

**Success criteria:** predict and explain changes before/after functions, directly executed scripts, source/dot-source, and child processes; distinguish regular variables from the environment; run the labs on sample data; and identify which variables belong to the caller, a child scope, or a child process. Once you master these boundaries, you can move on to PATH, profiles, automated scripts, jobs, and processes without confusion over missing variables, overwritten values, or uninherited configuration.
