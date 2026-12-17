# Local Variables and Read-Only Variables

When writing a long script, placing variables like `result`, `path`, or `status` in an overly broad scope makes it easy for one function to accidentally overwrite another function's data. Conversely, certain values such as a protocol version, validated parameters, or a configuration directory name should remain immutable during execution. **Local variables** limit where a variable name has meaning; **read-only variables** prevent accidental reassignments.

In the **Variables and Scope** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains how to manage both properties in **Bash** and **PowerShell**, how they interact with functions, scripts, subshells, and process environments, and how they apply in real-world automation scenarios. The focus is on writing readable scripts that are safe to maintain and produce consistent results across interactive terminals and CI/CD.

## 1. Two different questions: where does a variable live, and can it be reassigned?

A variable has at least two distinct characteristics:

1. **Scope:** which blocks of code can reference this variable name, and for what duration does the variable exist?
2. **Mutability:** once the variable is declared, is changing the value bound to that variable name allowed?

These two properties are **independent**. A variable can be local and mutable, local and read-only, or broad-scoped and read-only.

| Concept | Question to answer | Bash example | PowerShell example |
| --- | --- | --- | --- |
| Regular variable | Can it be reassigned? | `count=1` then `count=2` | `$count = 1` then `$count = 2` |
| Local variable | Who sees the variable in the current scope? | `local count=1` in a function | `$local:count = 1` in a function |
| Read-only variable | Can the variable name be reassigned? | `readonly LIMIT=10` | `New-Variable -Option ReadOnly` |
| Local and read-only | Restrict scope **and** reassignment | `local -r limit=10` | `New-Variable -Scope Local -Option ReadOnly` |
| Environment variable | Is the value passed into child process environments? | `export APP_MODE=prod` | `$env:APP_MODE = 'prod'` |

**Note:** "read-only" here is a **shell variable management rule**, not a file-locking mechanism or an absolute security boundary. A child process, another program, or a user with appropriate permissions can still create a new value in their own context.

## 2. Why use local variables inside functions?

Consider a Bash example without scope restriction:

```bash
status='pending'

prepare_job() {
  status='ready'
  printf 'Inside function: %s\n' "$status"
}

prepare_job
printf 'Outside function: %s\n' "$status"
```

The `status` variable is assigned at the current shell scope. The `prepare_job` function modifies **the same variable**, so the outer result becomes `ready`. This might be intended in rare cases, yet it easily causes bugs when a library or utility function happens to choose the same variable name as the calling script.

Version using a local variable:

```bash
status='pending'

prepare_job() {
  local status='ready'
  printf 'Inside function: %s\n' "$status"
}

prepare_job
printf 'Outside function: %s\n' "$status"
```

Expected output:

```text
Inside function: ready
Outside function: pending
```

Here, `local status=...` creates a variable that exists only during the function's execution (and nested function calls under Bash's dynamic scoping model). This variable **shadows** the `status` variable in the outer scope. When the function returns, the outer variable retains its `pending` value.

**Practical rule:** Variables used for temporary calculations inside a function should be local. Intentional modifications to external state should be expressed clearly via return values, standard output, files, or a variable with an explicit usage contract.

## 3. Bash: `local` and local variable lifetime

In Bash, `local` is a builtin meant for **functions**. Basic pattern:

```bash
calculate_total() {
  local price=120
  local quantity=3
  local total=$((price * quantity))

  printf '%s\n' "$total"
}

calculate_total
```

The variables `price`, `quantity`, and `total` are scoped to the lifetime of `calculate_total`. Their values remain mutable unless marked read-only.

### 3.1. Do not use `local` arbitrarily at script level

The following is **invalid** when executed at the top level of Bash:

```bash
# Do not run this at the top level of a script:
# local project='demo'
```

Bash typically reports an error like `local: can only be used in a function` if `local` is called outside a function. If you need a script-level variable, declare it as a normal variable and design boundaries against other code using script invocation, functions, subshells, or config files.

A valid example:

```bash
#!/usr/bin/env bash

project='demo'

run_task() {
  local task_id='build'
  printf 'Project=%s; task=%s\n' "$project" "$task_id"
}

run_task
```

`project` belongs to the script's shell scope, while `task_id` is local to `run_task`. **Bash does not have a script-level `local` keyword analogous to PowerShell's `script:` scope modifier.**

### 3.2. Local variables can be reassigned

`local` by itself **does not make a variable read-only**:

```bash
increment() {
  local count=0
  count=$((count + 1))
  count=$((count + 1))
  printf 'count=%s\n' "$count"
}

increment
```

The output is `count=2`. If you want a variable not to change after declaration, add `readonly` or `-r` as shown in the next section.

### 3.3. Separate declaration from command substitution to avoid masking exit codes

In Bash, combining `local` and command substitution in the same statement can let **`local`'s exit code** mask a failure status from the inner command.

Misleading pattern:

```bash
get_value() {
  # Avoid this when you need to check the actual exit code of the child command:
  # local result=$(some_command)

  local result
  if result=$(some_command); then
    printf 'Result: %s\n' "$result"
  else
    printf 'ERROR: some_command failed\n' >&2
    return 1
  fi
}
```

`some_command` is an illustrative name and must be replaced with an actual program. **Declaring first and assigning afterward** lets `if` evaluate the command execution status directly, which is very useful in error-checking scripts and CI.

## 4. Bash uses dynamic scope for `local`

This is an important detail when reading Bash code. A `local` variable is not only reachable by statements written inside the declaring function itself: **a function called from that function can also see the caller's local variable** unless a closer definition with the same name exists.

Example:

```bash
inspect_state() {
  printf 'In inspect_state: %s\n' "$current_state"
}

process_job() {
  local current_state='running'
  inspect_state
}

process_job
```

`inspect_state` can reference `current_state` because it is called while `process_job`'s local scope is active.

Diagram:

```text
Bash global scope
        |
        v
process_job()
  local current_state='running'
        |
        v
  inspect_state()
    reads current_state
        |
        v
  'running'
```

This is called **dynamic scoping** in Bash. It differs from *lexical scope* in many programming languages, where the location of a function's **definition** determines which variables it can see.

### 4.1. Be careful when a child function modifies the caller's variable

```bash
change_state() {
  current_state='updated'
}

process_job() {
  local current_state='initial'
  change_state
  printf '%s\n' "$current_state"
}

process_job
```

The output can be `updated` because `change_state` assigns to the nearest active local variable from the caller. To avoid hidden coupling:

- Declare `local` inside each function that needs temporary variables.
- Pass data via **function parameters** whenever possible.
- If you want to return a result, print to stdout for the caller to capture or use a clearly designed data-passing mechanism.
- Do not rely on silently mutating a caller's local variable as an API between functions.

**Remember:** In Bash, local scope applies to **a function and its nested calls at runtime**, not strictly to the lines written inside a single function body.

## 5. Bash: `readonly` protects a variable name from reassignment

`readonly` is a builtin that marks a variable **read-only** in the current shell. Example:

```bash
readonly APP_VERSION='1.0.0'
printf '%s\n' "$APP_VERSION"
```

Once marked, subsequent **reassignments** or `unset` on that variable are rejected by Bash. To observe the error without affecting your main shell session, use a child Bash process:

```bash
bash -c 'readonly APP_VERSION=1.0.0; APP_VERSION=2.0.0'
printf 'Child exit code: %s\n' "$?"
```

The child Bash typically reports a read-only variable error and returns a non-zero exit code. Because `APP_VERSION` lives inside the child Bash process, the example avoids leaving a hard-to-remove read-only variable in your current session.

**Practical warning:** If you set `readonly` directly in an interactive shell, you will not be able to `unset` or reassign that variable in that session. When experimenting, prefer running inside a subshell or a child Bash process.

### 5.1. Bash syntaxes

```bash
# Mark readonly at shell/script level
readonly MAX_RETRIES=3

# Bash also supports declare -r
declare -r BUILD_TARGET='release'
```

Both `readonly` and `declare -r` set the read-only attribute. **`declare` is a Bash extension**, whereas `readonly` is in the POSIX shell standard. When portability to an unspecified `/bin/sh` is required, avoid relying on Bash-specific extensions.

You can view current read-only variables in a Bash session with:

```bash
readonly -p
```

Or inspect a variable's attributes with the Bash builtin:

```bash
declare -p APP_VERSION
```

The output of `declare -p` depends on whether the variable actually exists in the session running the command; for read-only variables, you will see the `-r` attribute flag. This is a read-only inspection operation and does not alter the variable.

## 6. Combining `local` and `readonly` in Bash functions

Both properties can be combined using `local -r`:

```bash
show_build_metadata() {
  local -r app_name='shell-demo'
  local -r build_mode='release'
  printf 'app=%s; mode=%s\n' "$app_name" "$build_mode"
}

show_build_metadata
```

`app_name` and `build_mode` are **locally scoped** and **read-only** within the function call. This suits values determined once that should not be reassigned in the remainder of the function.

An example accepting parameters:

```bash
report_file() {
  if (( $# != 1 )); then
    printf 'Usage: report_file <path>\n' >&2
    return 2
  fi

  local -r file_path=$1

  if [[ ! -f $file_path ]]; then
    printf 'ERROR: file missing: %s\n' "$file_path" >&2
    return 3
  fi

  printf 'File: %s\n' "$file_path"
}

report_file './example.txt'
```

The value of `file_path` comes from the argument. Use quotes `"$file_path"` when passing it as a program argument so paths with spaces are not split into multiple arguments. Inside Bash's `[[ ... ]]` syntax, variable expansion has special rules, making this a Bash example rather than universal `sh` syntax.

### 6.1. When can `local -r` get in the way?

Read-only variables fit values that **genuinely never need to change**. If a function updates a counter, loop state, or multi-step accumulator, plain `local` is the more sensible choice:

```bash
count_items() {
  local count=0

  for item in "$@"; do
    count=$((count + 1))
  done

  printf '%s\n' "$count"
}

count_items a b c
```

A balanced rule: use `local` by default for temporary variables in functions; add `-r` for values designed to be **assigned exactly once**.

## 7. `export` and environment variables are separate from local scope

In Bash, **shell variables** and **environment variables exported to child processes** are related but not identical.

```bash
local_only='A'
export inherited='B'

bash -c 'printf "local_only=%s; inherited=%s\n" "$local_only" "$inherited"'
```

In the child Bash, `inherited` has value `B` because it was `export`ed, while `local_only` is typically empty/unset because it is an unexported shell variable. The name `local_only` here merely illustrates **non-exported** status, not a variable declared with the `local` builtin.

You can combine `local` and `export` inside a function:

```bash
run_worker() {
  local -x WORK_MODE='safe'
  bash -c 'printf "child mode=%s\n" "$WORK_MODE"'
}

run_worker
```

`local -x` declares a function-local variable **and** exports its value to child process environments created while the variable is in effect.

A read-only variable can also be exported:

```bash
(
  export APP_CHANNEL='stable'
  readonly APP_CHANNEL
  bash -c 'printf "channel=%s\n" "$APP_CHANNEL"'
)
```

The child Bash receives the **value** in its environment, yet it **does not inherit the read-only attribute** of the parent Bash variable solely through the process environment mechanism. The read-only attribute is not a cross-process security constraint.

| Attribute | Question | Example |
| --- | --- | --- |
| `local` | What scope does the variable have in Bash? | `local job_id=42` |
| `readonly` or `-r` | Is reassignment disallowed in this shell? | `readonly job_id=42` |
| `export` or `-x` | Does the value enter child process environments? | `export JOB_ID=42` |

**Do not conflate** these three concepts when diagnosing environment variables, PATH, or scripts running in CI.

## 8. Subshells, child processes, source, and scope

How a script is invoked affects scope and shared data.

In Bash:

```bash
answer='original'

(
  answer='changed in subshell'
  printf 'Inside: %s\n' "$answer"
)

printf 'Outside: %s\n' "$answer"
```

Expected output:

```text
Inside: changed in subshell
Outside: original
```

Parentheses create a **subshell** (an isolated execution environment); modifying variables there does not change the parent shell's variables. Shell variables can appear in a subshell because the shell state is duplicated, yet **that does not automatically turn every variable into an exported environment variable for another executable**.

Comparing script invocation methods:

| Invocation | Execution model | Effect on calling shell's variables |
| --- | --- | --- |
| `bash ./task.sh` | New Bash runs the file | Changes inside the script do not directly modify parent shell variables |
| `./task.sh` | Runs the file as a program if it has an appropriate shebang/permissions | Usually a separate process; does not modify parent shell variables |
| `source ./task.sh` | Reads the file's commands in the current Bash shell | Assignments in the file can modify the calling shell's variables |
| `. ./task.sh` | Same as `source` in Bash/POSIX | Can modify the calling shell's variables |
| `( ... )` | Subshell | Changes generally do not propagate back to the parent shell |

Configuration scripts run with `source` can intentionally set variables in the current shell. However, **sourcing an untrusted file means executing its code in your shell session**; never use it merely as a config data parser.

## 9. PowerShell: `local:`, `script:`, and `global:`

PowerShell has a different scope system from Bash. Basic scopes:

- **Local:** the current scope, e.g., inside a function invocation.
- **Script:** the scope of the running script; can be referenced by multiple functions in the same script via `$script:name`.
- **Global:** the scope of the current PowerShell session; avoid writing to it unless genuinely required.
- **Private:** a mechanism restricting variable visibility from child scopes, used when hiding data is needed; should not be treated as a security measure.

Example:

```powershell
$script:JobName = 'nightly-build'

function Show-Job {
    $local:Message = 'Starting'
    Write-Output "$Message : $script:JobName"
}

Show-Job
```

Inside the function, `$local:Message` belongs to the function call's scope; `$script:JobName` accesses the script-scoped variable. For snippets run directly at the prompt, what counts as `script` scope may differ from a normally invoked `.ps1` file. Place this example in a script file when practicing `script:` scope properly.

### 9.1. Variables in PowerShell functions

```powershell
$Stage = 'outside'

function Invoke-Stage {
    $Stage = 'inside'
    Write-Output "In function: $Stage"
}

Invoke-Stage
Write-Output "After function: $Stage"
```

When the function executes in a regular child scope, `$Stage = 'inside'` creates/updates the variable in function scope; the outer `$Stage` retains `outside`.

**Difference from Bash:** PowerShell's scope model uses session/script/function scopes and explicit scope modifiers. Do not assume nested function calls behave like Bash `local`'s **dynamic scoping**.

### 9.2. Reading from outer scopes and writing intentionally

A PowerShell function can normally **read** variables present in a parent scope if no variable of the same name exists in the current scope. To **explicitly write** to a script variable, use the modifier:

```powershell
$script:TaskCount = 0

function Add-Task {
    $script:TaskCount = $script:TaskCount + 1
}

Add-Task
Write-Output "Total: $script:TaskCount"
```

This intentional script-state update differs from writing an unqualified `$TaskCount = ...`, which normally creates a variable in function scope. In larger scripts, prefer passing parameters and returning results, using `$script:` only for genuinely necessary shared state.

## 10. PowerShell: `ReadOnly` and `Constant` are not the same

PowerShell provides **variable options** via `New-Variable` and `Set-Variable`. Two key options:

- **ReadOnly:** the variable cannot be changed or deleted by normal operations, though in suitable contexts `-Force` can overwrite or delete it.
- **Constant:** the variable cannot be changed or deleted after creation, even with `-Force`, within that session/scope.

A **standalone** example run in a fresh PowerShell session or inside a test function:

```powershell
New-Variable -Name DemoRegion -Value 'east' -Option ReadOnly -Scope Local

Get-Variable -Name DemoRegion |
    Select-Object Name, Value, Options
```

`Options` typically shows `ReadOnly`. An assignment like `$DemoRegion = 'west'` will be rejected by PowerShell within the protected scope.

To demonstrate intentional modification **with ReadOnly**, run in a test PowerShell session:

```powershell
New-Variable -Name DemoMode -Value 'test' -Option ReadOnly -Scope Local

# Force is designed to override ReadOnly status where permitted
Set-Variable -Name DemoMode -Value 'release' -Force

Get-Variable -Name DemoMode |
    Select-Object Name, Value, Options
```

**Note:** this example illustrates the behavior of `ReadOnly` rather than recommending frequent use of `-Force`. If a variable legitimately needs to change during business logic, a regular variable is the clearer choice.

With `Constant`:

```powershell
New-Variable -Name DemoProtocol -Value 'v1' -Option Constant -Scope Local

Get-Variable -Name DemoProtocol |
    Select-Object Name, Value, Options

# Do not test modifying/deleting a constant variable in an important session:
# Set-Variable -Name DemoProtocol -Value 'v2' -Force
```

Modifying or deleting a `Constant` variable is rejected, even with `-Force`. The safest way to experiment with constant variable names is to **open a new PowerShell process** or place the declaration inside a disposable function scope.

### 10.1. Comparison between Bash and PowerShell

| Goal | Bash | PowerShell |
| --- | --- | --- |
| Local variable in a function | `local value=1` | `$local:value = 1` or `New-Variable -Scope Local` |
| Lock variable against normal reassignment | `readonly VALUE=1` or `declare -r` | `New-Variable -Option ReadOnly` |
| Local and read-only | `local -r value=1` | `New-Variable -Scope Local -Option ReadOnly` |
| Constant option stricter than ReadOnly | No direct `Constant` equivalent in standard Bash | `New-Variable -Option Constant` |
| Override ReadOnly with a force flag? | No equivalent `-Force` to reassign a readonly variable in the same shell | Has `Set-Variable ... -Force` where permitted |
| Inspect attributes | `declare -p value`, `readonly -p` | `Get-Variable value \| Select-Object Name,Value,Options` |
| Pass value to child process | `export VALUE=1` | `$env:VALUE = '1'` |

**Do not confuse:** PowerShell's `ReadOnly` is **not identical** to Bash's `readonly` regarding force-override capability. Both serve to protect author intent; the concrete mechanisms differ.

## 11. Regular PowerShell variables vs. environment variables

PowerShell distinguishes **PowerShell variables** from **environment variables**.

```powershell
$TaskName = 'build'
$env:TASK_NAME = 'build'

Write-Output $TaskName
Write-Output $env:TASK_NAME
```

`$TaskName` is a regular PowerShell variable. `$env:TASK_NAME` is an entry in the process's **Environment provider**; child programs can inherit that value under process creation rules. These two names represent **two separate mechanisms**.

Marking a regular PowerShell variable `ReadOnly` **does not** set a system-wide read-only environment variable:

```powershell
New-Variable -Name DemoApi -Value 'v1' -Option ReadOnly -Scope Local
$env:DEMO_API = 'v1'
```

The `ReadOnly` option applies to `DemoApi` in the PowerShell variable table; it does not lock `DEMO_API` in the process environment. Numbers and letters in the examples are illustrative values only.

Bash works similarly: `local` defines shell scope, `readonly` locks reassignment in the shell, and `export` determines whether a value enters child process environments. In automation, clearly separate **variables for internal script logic** from **configuration sent to child processes**.

## 12. PowerShell script execution and dot-sourcing effects on scope

There are two commonly mentioned ways to run a PowerShell file:

```powershell
# Call script normally (in its own script scope)
& .\task.ps1

# Dot-source: execute contents in the current calling scope
. .\task.ps1
```

The first command runs the script in its own scope (in the appropriate context); variables created by the script generally do not remain in the caller's scope after completion. The second command **dot-sources** the file, so assignments and function definitions inside the file can appear in the caller's scope.

Comparison table:

| Invocation | Shell | Typical scope impact |
| --- | --- | --- |
| `bash script.sh` | Bash | Child shell runs the file; does not modify parent shell variables |
| `source script.sh` | Bash | Runs in current shell; can modify variables and install functions |
| `& .\script.ps1` | PowerShell | Calls script in a separate execution scope |
| `. .\script.ps1` | PowerShell | Dot-sources in current scope |

**Usage rule:** Only `source`/dot-source when the goal is to load functions, configuration, or state into the current session and you trust the file's contents. If the goal is to run an independent task, invoke the script normally and communicate via parameters, output, and exit codes.

## 13. Common mistakes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Bash reports `local: can only be used in a function` | `local` used at script top level or interactive prompt | Move the variable into a function, or declare a regular variable |
| Bash function unexpectedly changes script values | `local` omitted; shared variable name | Declare `local` for temporary values inside functions |
| Another Bash function unexpectedly reads a `local` variable | Bash uses dynamic scoping | Pass parameters and avoid relying on caller variables |
| Bash reports `readonly variable` | Reassigning/`unset`ting a readonly variable | Use a new variable or revise design; test in a child shell |
| Child Bash script does not see a variable | Variable was not `export`ed | Use `export` when the value must enter child environments |
| `source` alters the open session's configuration | Runs code in the current shell | Only source trusted files, or run the script in a child shell |
| PowerShell assigns `$variable` in a function, yet outside stays unchanged | Assignment belongs to function scope | Return results or intentionally use `$script:` |
| PowerShell reports variable cannot be written | Variable has `ReadOnly` or `Constant` option | Check `Get-Variable ... \| Select Options`, and avoid unintended forced writes |
| Another process can modify a "readonly value" | Readonly only protects the name within its shell/scope | Do not treat readonly as a cross-process security control |
| CI and terminal see different variables | Scope, export, profile, and process environment differ | Explicitly specify inputs, environment variables, and script invocation |

### 13.1. Do not confuse with file permissions or secrets

A variable named `PASSWORD` marked readonly **does not hide its contents**. Its value can still be printed to logs, exported to the environment, passed to child programs, or exist in memory. Secret protection requirements need dedicated secret management and access controls.

Likewise, `readonly LOG_PATH=...` only prevents reassigning the name `LOG_PATH` in that shell; it does not make the log file at that path read-only. These are two completely separate control layers.

## 14. Testable Bash script design pattern

This example script takes a file path, checks a condition, and prints the result. It uses `local -r` for read-only inputs after parameter validation, while mutable state uses `local`.

```bash
#!/usr/bin/env bash

check_input() {
  if (( $# != 1 )); then
    printf 'Usage: check_input <file>\n' >&2
    return 2
  fi

  local -r input_path=$1
  local status='missing'

  if [[ -f $input_path ]]; then
    status='present'
  fi

  printf 'Input: %s\n' "$input_path"
  printf 'Status: %s\n' "$status"

  if [[ $status != 'present' ]]; then
    return 3
  fi
}

check_input "$@"
```

Here:

- `input_path` is local and read-only because a function's input data should not be reassigned.
- `status` is local yet mutable because it tracks the inspection progress.
- `printf` prints results, and `return` returns status to the caller.
- `check_input "$@"` preserves argument boundaries, including paths containing spaces.

A script running in CI can rely on the exit code to decide the next step. This pattern needs no interactive prompt, terminal aliases, or undeclared global variables.

**Design pitfall note:** If you need richer file-inspection results, return data via stdout or a structured file; avoid using a shared global variable as a "mailbox" across multiple functions without a specific reason.

## 15. PowerShell pattern for managing variables in functions

The following example also separates read-only local input data from mutable state:

```powershell
function Test-InputFile {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string] $Path
    )

    New-Variable -Name InputPath -Value $Path -Option ReadOnly -Scope Local
    $status = 'missing'

    if (Test-Path -LiteralPath $InputPath -PathType Leaf) {
        $status = 'present'
    }

    Write-Verbose ("Input: {0}; Status: {1}" -f $InputPath, $status)

    if ($status -ne 'present') {
        return $false
    }

    return $true
}

Test-InputFile -Path '.\example.txt' -Verbose
```

Inside the function, `InputPath` is created with `ReadOnly` to guard against accidental reassignment; `$status` is a regular function-scoped variable. `[CmdletBinding()]` enables common parameters like `-Verbose`; `Write-Verbose` sends diagnostics to the separate verbose stream, while the function returns a Boolean on the primary output stream instead of directly mutating a `$global:status` variable.

Non-interactive PowerShell scripts still need an explicit **process exit code** convention if invoked by CI. For a complete executable script, error handling, `throw`, `exit`, or output conventions must be designed according to the runner's contract. Returning a Boolean from a function does not automatically replace all exit-code conventions of `pwsh -File`.

## 16. Hands-on exercises

### Exercise A — Does a local variable shadow an outer variable?

In Bash, run:

```bash
message='outside'

show() {
  local message='inside'
  printf '1: %s\n' "$message"
}

show
printf '2: %s\n' "$message"
```

**Expected:** line 1 prints `inside`, line 2 prints `outside`. Distinguish mutating a variable in an outer scope from creating a same-named variable in function scope.

### Exercise B — Verify readonly without locking the current session

```bash
bash -c 'readonly PROTOCOL=v1; PROTOCOL=v2'
printf 'Child exit code: %s\n' "$?"
```

**Expected:** the child Bash reports that a readonly variable cannot be reassigned and returns a non-zero exit code. The parent shell can continue operating normally; the readonly variable was confined to the child Bash.

### Exercise C — Does a local variable pass to a child process?

```bash
run_demo() {
  local not_exported='local-value'
  local -x exported_value='environment-value'
  bash -c 'printf "not_exported=[%s]\nexported=[%s]\n" "$not_exported" "$exported_value"'
}

run_demo
```

**Expected:** `not_exported` is empty or unset in the child Bash, while `exported_value` is passed via the environment. If the outer environment already had a variable with the same name, clear any conflict in the test environment so the result is easy to observe; this is why illustrative variable names should rarely collide with real configuration.

### Exercise D — Distinguish PowerShell ReadOnly and Constant

Run in a test PowerShell session:

```powershell
function Test-Options {
    New-Variable -Name DemoReadOnly -Value 1 -Option ReadOnly -Scope Local
    New-Variable -Name DemoConstant -Value 2 -Option Constant -Scope Local

    Get-Variable DemoReadOnly, DemoConstant |
        Select-Object Name, Value, Options
}

Test-Options
```

**Expected:** `Options` contains `ReadOnly` and `Constant`, respectively. This exercise **only reads properties** and does not force reassignment to avoid unintended errors.

### Exercise E — Re-read PowerShell scope after a function call

```powershell
$runId = 'outer'

function Test-Scope {
    $runId = 'inner'
    Write-Output "Function: $runId"
}

Test-Scope
Write-Output "Caller: $runId"
```

**Expected:** the function prints `inner`, and the caller prints `outer`. Variables inside a function do not overwrite outer variables when using normal assignment in the child scope.

## 17. Self-check questions

1. **Do `local` and `readonly` serve the same purpose?** No. `local` defines scope; `readonly` prevents reassignment in the shell.
2. **Does Bash allow `local variable=...` at the top level of a script?** No; `local` is used inside functions.
3. **Does Bash's `local` prevent a function called by the caller from reading the variable?** Not completely; Bash applies dynamic scoping to local variables.
4. **Does `local count=1` make `count` read-only?** No. Use `local -r count=1` when you actually want both properties.
5. **Does a child Bash automatically receive a variable just because it was declared `local` in a parent function?** No. The value must be exported to enter a new process's environment.
6. **Is a readonly variable exported to a child Bash automatically readonly in the child shell?** Not solely through the environment; the parent Bash's readonly attribute does not cross the process boundary that way.
7. **How do PowerShell `ReadOnly` and `Constant` differ?** `ReadOnly` can be overridden using `-Force` in suitable contexts; `Constant` cannot be modified or deleted even with `-Force`.
8. **How should PowerShell cleanly share state within one script?** You can use `$script:var` if genuinely needed, though passing parameters and returning results is usually easier to test.
9. **Why can `source file.sh` change variables in the current shell?** Because commands in the file execute directly inside the calling shell's scope, unlike spawning a new Bash instance.
10. **Is readonly a secure way to store passwords?** No. It is a constraint on operations against the variable name, not value masking or a substitute for a secret manager.

**Key takeaway:** **local scope** helps each function control its own data, while the **read-only attribute** keeps settled values stable. In Bash, use `local`/`local -r` properly inside functions and remember that `export`, subshells, and `source` have distinct behaviors. In PowerShell, distinguish `local:`/`script:`/`global:` and the two options `ReadOnly`/`Constant`. Designing clear scopes, minimizing shared variables, and returning meaningful errors will keep scripts maintainable and reliable in automation environments.
