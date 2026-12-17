# Language-Specific Variable Naming and Referencing Rules

An engineer might write `PATH="$HOME/bin:$PATH"` in Bash, `$env:PATH` in PowerShell, `%PATH%` in Command Prompt, and `os.environ["PATH"]` in Python to work with environment variables. These expressions look similar in intent, but they belong to **different languages with distinct syntax, naming rules, and scopes**. Copying a pattern from one shell into another can cause syntax errors, lose variable values, or pass incorrect arguments to a CLI program.

This lesson belongs to the **Variables and Scope** chapter in the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. The focus is on **naming, assigning, and referencing variables, as well as distinguishing internal variables from environment variables**—enabling you to write clear Bash/PowerShell scripts, use quoted paths, configure `PATH`, and verify execution safely. Examples in `cmd.exe` and Python help highlight differences when switching environments.

> **Scope:** Bash rules apply to Bash; PowerShell rules apply to modern PowerShell syntax unless noted otherwise. POSIX `sh`, Zsh, `cmd.exe`, and Python have their own rules. There is no single variable-referencing syntax shared across all shells.

## 1. Learning objectives

After completing this lesson, you can:

- Name and assign variables with valid syntax in Bash, PowerShell, `cmd.exe`, and Python.
- Use the appropriate referencing form: `$name`, `${name}`, `$env:NAME`, `%NAME%`, or Python variable identifiers.
- Distinguish **shell variables**, **environment variables**, **script parameters**, and **automatic/special variables**.
- Explain why quotes, braces, word splitting, and interpolation affect values passed to a CLI.
- Identify variable scope in functions, scripts, subshells, and child processes; understand how `export` or `$env:` relates to environment inheritance.
- Avoid common mistakes involving paths with spaces, empty values, names colliding with special variables, and scripts ported between Bash and PowerShell.

## 2. What is a variable, and why does syntax depend on the language?

A **variable** is a name used to refer to a value within an execution context. For a shell, values can configure commands, store paths, count retries, or select a script execution mode. However:

- **The language** determines whether a variable name is valid and what syntax assigns or reads it.
- **Scope** determines where the variable can be referenced or modified.
- **Process environment** determines which variables are passed to child programs; this is not the entire set of the shell's internal variables.
- **The command line/CLI** receives arguments after the shell evaluates variable expressions; the CLI usually does not know which `$` symbols or quotes the user originally wrote.

Example with the same goal of storing a directory name:

~~~bash
# Bash
project_dir="/home/lan/my project"
printf '%s\n' "$project_dir"
~~~

~~~powershell
# PowerShell
$projectDir = 'C:\Work\my project'
Write-Output $projectDir
~~~

~~~bat
:: cmd.exe — applies to .bat or .cmd files
set "PROJECT_DIR=C:\Work\my project"
echo %PROJECT_DIR%
~~~

~~~python
# Python
project_dir = "/home/lan/my project"
print(project_dir)
~~~

These snippets store similar values, yet **the `=`, `$`, and `%` characters and how variables are read are not equivalent**. Bash does not place `$` on the left-hand side of a regular assignment; PowerShell requires `$` to denote a variable. Python reads variables directly by identifier, without a general variable sigil like shells use.

## 3. Quick cross-language comparison table

| Task | Bash | PowerShell | `cmd.exe` | Python |
| --- | --- | --- | --- | --- |
| Create/assign variable | `name="Lan"` | `$name = "Lan"` | `set "name=Lan"` | `name = "Lan"` |
| Read value | `"$name"` | `$name` | `%name%` | `name` |
| Delimit variable name | `"${name}_01"` | `"${name}_01"` | `%name%_01` | `f"${name}_01"` |
| Read environment PATH | `"$PATH"` | `$env:PATH` | `%PATH%` | `os.environ["PATH"]` |
| Case sensitivity | Yes | PowerShell variable names are usually case-insensitive | Windows environment names are usually case-insensitive | Yes |
| Common positional parameters | `"$1"`, `"$@"` | `param(...)`, `$args` | `%1`, `%*` | `sys.argv`, `argparse` |
| Local scope in a function | `local name=...` (Bash) | Variable created in function scope, or `$local:name` | No mechanism like Bash `local` | Function local variable |

This table describes common patterns only. In PowerShell, variable names are generally **case-insensitive**, whereas **environment variable names on Unix-like systems are case-sensitive** per OS behavior. In Command Prompt, variable expansion syntax inside command blocks can vary depending on **expansion timing**.

## 4. Variable naming rules in Bash

### Valid, maintainable names

For common, portable Bash variable names, use the pattern:

~~~text
[A-Za-z_][A-Za-z0-9_]*
~~~

This means the first character is an ASCII letter or underscore `_`, and subsequent characters are letters, digits, or `_`. Bash may handle certain other alphabetic characters depending on locale; for shared scripts, the ASCII rule above is the most predictable.

| Name | Recommended in Bash? | Explanation |
| --- | --- | --- |
| `user_name` | Yes | Clear lowercase with `_` |
| `MAX_RETRIES` | Yes | Common style for config constants / environment variables |
| `_cached_value` | Yes | Starts with `_` |
| `item2` | Yes | Digit appears after the first character |
| `2item` | No | Regular names cannot start with a digit |
| `user-name` | No | `-` is not valid in standard Bash variable names |
| `user name` | No | Spaces split words in shell syntax |
| `PATH` and `path` | Two distinct variables | Bash is case-sensitive |

Bash is case-sensitive:

~~~bash
name="Lan"
NAME="Minh"

printf '%s\n' "$name"  # Lan
printf '%s\n' "$NAME"  # Minh
~~~

**Readability convention:** use `snake_case` for internal variables (`repo_dir`, `retry_count`) and uppercase for environment variables or project-defined configuration values (`APP_MODE`, `LOG_LEVEL`). This is a **design convention**, not a Bash syntax requirement. Do not arbitrarily name variables `PATH`, `HOME`, `IFS`, `SHELL`, or special variables unless intended, as doing so can alter shell and program behavior.

### Assign variables without spaces around `=`

~~~bash
repo_dir="/tmp/my project"   # Correct
retry_count=3                # Correct
empty_value=                 # Correct: empty string

# Incorrect if you intend variable assignment:
# repo_dir = "/tmp/my project"
~~~

With `repo_dir = "..."`, Bash treats `repo_dir` as a **command name** and the rest as arguments; it is not an assignment. In normal string assignment, **do not put `$` before the name on the left-hand side**:

~~~bash
name="Lan"    # Correct
# $name="Lan"  # Incorrect syntax for standard assignment
~~~

### Referencing with `$name` and `${name}`

~~~bash
name="Lan"
printf 'Hello %s\n' "$name"
printf 'Account: %s\n' "${name}_dev"
~~~

In Bash, both `$name` and `${name}` read the variable `name`. Use `${name}` when you need to **separate the variable name from the following character**:

~~~bash
prefix="app"

printf '%s\n' "$prefix.log"   # app.log
printf '%s\n' "${prefix}_log" # app_log
~~~

If you write `"$prefix_log"`, Bash looks for **a different variable** named `prefix_log`. Braces therefore prevent bugs when concatenating filenames or strings.

Forms like `${name:-default}` or `${name:?message}` are also Bash **parameter expansion** syntax, not merely decorative braces. They are covered in later sections.

## 5. Referencing Bash variables always goes hand-in-hand with quoting

In Bash, a variable **does not inherently carry shell quotes**. Quotes are syntax placed around an expression when reading a variable or building arguments.

~~~bash
file="/tmp/my logs/app.log"

# One argument: safe with spaces.
cat -- "$file"

# Can split into multiple arguments due to word splitting.
cat -- $file
~~~

In the second case, the value can undergo **word splitting** and **pathname expansion** after variable expansion, causing the CLI to receive the wrong number of arguments or filenames. Keeping `"$file"` as a single argument is a crucial principle when handling paths and user-originated data.

Comparing single quotes and double quotes:

~~~bash
user_name="Lan"

printf '%s\n' "$user_name"  # Lan
printf '%s\n' '$user_name'  # $user_name
~~~

**Double quotes** allow variable expansion in Bash while preserving argument boundaries under normal conditions. **Single quotes** preserve the characters inside literally (without expanding `$user_name`).

Use `printf` with a fixed format string when outputting data that might contain special characters:

~~~bash
value="-n"
printf '%s\n' "$value"
~~~

This avoids differences in `echo` across shells when data starts with `-n` or contains escape sequences.

### Boundary between shell syntax and CLI parameters

~~~bash
grep -n -- "$pattern" "$file"
~~~

Here:

- `"$pattern"` and `"$file"` are **expanded by Bash** into arguments.
- `-n` and `--` are **interpreted by grep** according to grep's CLI rules.
- `--` lets grep treat a pattern starting with `-` as data; not every CLI supports this convention.
- Quotes are not passed literally into the argument value unless you explicitly construct quote characters as part of the data.

Do not use `eval` to "re-expand" a variable containing a command string; re-evaluating data as shell code easily breaks quoting and can cause untrusted input to be executed as commands.

## 6. Unset values, empty values, and Bash expansion syntax

Bash distinguishes between an **unset variable** and a **variable assigned an empty string**. Expansion operators help write clear configuration checks in scripts.

Suppose:

~~~bash
unset optional_name
empty_name=""
user_name="Lan"
~~~

| Bash syntax | When is the fallback/alternate used? | For unset variable | For variable set to `""` |
| --- | --- | --- | --- |
| `${x-default}` | Only when `x` is unset | `default` | Empty string |
| `${x:-default}` | When `x` is unset **or** empty | `default` | `default` |
| `${x+yes}` | When `x` is set | Empty string | `yes` |
| `${x:+yes}` | When `x` is set **and non-empty** | Empty string | Empty string |
| `${x:?message}` | Errors if `x` is unset or empty | Error | Error |

Example:

~~~bash
log_level="${LOG_LEVEL:-info}"
printf 'Log level: %s\n' "$log_level"

: "${PROJECT_ROOT:?Please set PROJECT_ROOT before running}"
~~~

`:` is a no-op builtin; the `${PROJECT_ROOT:?…}` expansion ensures the script exits with a message if the value is missing or empty. For unset variables, using this explicit substitution mechanism is clearer than assuming the environment is always populated.

When enabled:

~~~bash
set -u
~~~

Bash can raise an error when expanding certain unset variables; design expressions like `${x:-default}`, `${x-}`, or check before reading optional values. `set -u` helps catch typos in variable names, though it does not validate whether the data itself is valid for a CLI.

## 7. Special variables and positional parameters in Bash

Some expressions starting with `$` **are not ordinary variable names**:

| Expression | Meaning in Bash |
| --- | --- |
| `$0` | Name used to invoke the shell/script depending on context |
| `$1`, `$2`, ... | Positional parameters |
| `${10}` | Positional parameter 10; requires braces to delimit |
| `$#` | Current count of positional parameters |
| `"$@"` | Expands each positional parameter as a separate argument |
| `"$*"` | Joins parameters into a single string inside double quotes |
| `$?` | Exit code of the most recent pipeline/command |
| `$$` | PID of the shell per Bash rules; inside subshells there are nuances to distinguish from `BASHPID` |
| `$!` | PID of the most recently started background job in context |
| `$-` | Current shell flags; `i` typically indicates an interactive shell |

Wrapper example:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# < 1 )); then
  printf 'Usage: %s COMMAND [ARGS...]\n' "$0" >&2
  exit 2
fi

exec "$@"
~~~

Here `"$@"` preserves **individual argument boundaries** from the caller. For example, `bash wrapper.sh printf '%s\n' "hello world"` passes the string `hello world` as a single argument. For wrappers that allow running externally specified programs, validate inputs and restrict callable programs according to the intended use; this example is purely for technical illustration.

**Note:** `$?` in Bash is a **numeric exit code** (usually `0` for success); in PowerShell, `$?` is a **Boolean**. Same symbol, different semantics.

## 8. Variable scope in Bash: global, local, export, and subshell

Distinguish **scope within the same shell** from **inheritance to child processes**.

### Shell variables and `local` variables

By default, a variable set at the shell level can be referenced inside functions of the same process unless shadowed by a local variable of the same name.

~~~bash
mode="outside"

show_mode() {
  local mode="inside"
  printf 'Inside function: %s\n' "$mode"
}

show_mode
printf 'Outside: %s\n' "$mode"
~~~

Output:

~~~text
Inside function: inside
Outside: outside
~~~

`local` is a **Bash builtin** used inside functions to create locally scoped variables. Note that Bash exhibits **dynamic scoping** for local variables in nested function calls: a function called from another function can access the caller's `local` variable if not shadowed by another variable of the same name. This differs from lexically scoped languages such as Python.

~~~bash
outer() {
  local task_id="A42"
  inner
}

inner() {
  printf 'task=%s\n' "$task_id"
}

outer  # task=A42 in this illustrative case.
~~~

To avoid hard-to-trace dependencies, **pass parameters to functions** when data is an input to the function:

~~~bash
inner() {
  local task_id=$1
  printf 'task=%s\n' "$task_id"
}

outer() {
  local task_id="A42"
  inner "$task_id"
}
~~~

### `export` does not mean "global variable"

~~~bash
private_value="only-this-shell"
export shared_value="child-can-read"

bash -c 'printf "private=<%s> shared=<%s>\n" "$private_value" "$shared_value"'
~~~

Typical output:

~~~text
private=<> shared=<child-can-read>
~~~

`private_value` exists in the parent shell but is **not exported**; the child Bash does not receive it as an environment variable. `shared_value` is marked for export and placed into the **child process's environment**.

`export` controls **inheritance to child processes**, not a replacement for `local`. For example, a local variable inside a function can also be exported to programs invoked from that function within its lifetime.

### Assigning a variable for a single command

~~~bash
APP_MODE=test python3 app.py
~~~

This is standard Bash/POSIX shell syntax to pass `APP_MODE=test` into the environment of a **specific command** without exporting `APP_MODE` permanently in the parent shell. Useful for testing a CLI or temporarily adjusting configuration.

### Subshells and separate scripts

~~~bash
count=1
( count=2; printf 'In subshell: %s\n' "$count" )
printf 'Parent shell: %s\n' "$count"
~~~

Output:

~~~text
In subshell: 2
Parent shell: 1
~~~

Parentheses `( ... )` create a **subshell environment**, so assignments inside do not return to the parent shell. Similarly, invoking `bash child.sh` runs a separate Bash instance; whereas `source child.sh` (or `. child.sh`) executes code **in the current shell**, which can modify parent variables. Only source trusted files because their code runs with the state and permissions of the current shell.

### Diagram from shell variable to environment variable

~~~mermaid
flowchart TD
    A["Parent shell: internal variable"] --> B{"Exported?"}
    B -->|No| C["Child process does not receive it via environment"]
    B -->|Yes| D["Places name and value into child process environment"]
    D --> E["Child process starts"]
    E --> F["Child has its own copy of the environment"]
    F --> G["Child edits variable: does not automatically edit parent environment"]
~~~

In most environments, a child process receives environment values at launch time. Changing the environment in a child process **does not propagate back** to modify the parent process's environment variables.

## 9. Arrays and Bash referencing syntax

Bash supports **indexed arrays** and **associative arrays**, which are features you should not apply directly to POSIX `sh`.

~~~bash
files=("a.log" "error log.txt" "c.log")

printf 'First element: %s\n' "${files[0]}"
printf 'Element count: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
  printf 'File: <%s>\n' "$file"
done
~~~

`"${files[@]}"` passes **each array element as a separate word**, including elements containing spaces. Using `"$files"` generally references only the first element of an indexed array and cannot substitute for the pattern above.

Associative arrays:

~~~bash
declare -A port_by_service=(
  [api]=8080
  [metrics]=9090
)

service=api
printf '%s\n' "${port_by_service[$service]}"
~~~

`declare -A` is Bash syntax supporting associative arrays; the Bash version and runtime environment must be compatible. If a variable holds a **list of CLI arguments**, prefer storing the components in an array:

~~~bash
args=(-C "/home/lan/my project" status --short)
git "${args[@]}"
~~~

This preserves spaces and argument boundaries far better than building a single string `args="..."` and trying to parse it back out.

## 10. Variable naming and referencing rules in PowerShell

In PowerShell, the most common way to assign/read a variable is **using `$` on both sides**:

~~~powershell
$userName = 'Lan'
$retryCount = 3

Write-Output $userName
Write-Output $retryCount
~~~

Names like `$userName`, `$retryCount`, and `$project_dir` are readable and follow convention. PowerShell allows more forms of variable names than Bash, including names that require `${...}` syntax to delimit:

~~~powershell
${project-name} = 'demo'
Write-Output ${project-name}
~~~

Names containing spaces, hyphens, or special characters are discouraged unless necessary; they hurt readability and cause confusion when sharing examples alongside Bash.

**PowerShell is generally case-insensitive for variable names:**

~~~powershell
$Project = 'Alpha'
Write-Output $project  # Alpha
~~~

This differs from Bash. Meanwhile, **environment variables** accessed via `Env:` follow OS behavior: on Unix-like systems, `PATH` and `Path` can be two distinct names; on Windows, environment variable names are generally case-insensitive.

### Braces and subexpressions during interpolation

~~~powershell
$name = 'Lan'
Write-Output "Hello $name"
Write-Output 'Hello $name'
Write-Output "${name}_dev"
~~~

In PowerShell, **double-quoted** strings allow variable interpolation, whereas **single-quoted** strings preserve most content literally. `${name}` clearly marks the variable boundary when concatenating strings.

When interpolating a **property** or expression rather than a simple variable name, use `$(...)`:

~~~powershell
$user = [pscustomobject]@{ Name = 'Lan'; Role = 'Admin' }

Write-Output "Name: $($user.Name)"
Write-Output "Role: $($user.Role)"
~~~

Do not assume `"$user.Name"` automatically reads the `Name` property; inside interpolated strings, PowerShell requires a subexpression for property access or computation.

A common pitfall with colons:

~~~powershell
$hostName = 'server01'
Write-Output "Host ${hostName}: is ready"
~~~

Braces prevent ambiguity between the variable name boundary and PowerShell's colon-based scope/drive syntax.

## 11. Scopes in PowerShell: local, script, global, and environment variables

PowerShell has **scopes** within the same PowerShell session; common ones include:

| Syntax | Meaning |
| --- | --- |
| `$local:name` | References a name in the current scope |
| `$script:name` | References a name in the script scope |
| `$global:name` | References a name in the global scope of the current session |
| `$private:name` | A name marked private to its scope, restricting lookup from child scopes |
| `$env:NAME` | Accesses an **environment variable** via the Environment provider |
| `$using:name` | References a value from the calling context in supported mechanisms such as remoting or certain parallel commands |

**`$env:NAME` is not a regular PowerShell variable scope.** It accesses process environment variables. A regular name like `$PATH` does not automatically give you the environment `PATH`; to read PATH, use `$env:PATH`.

### Assigning inside functions and parent scopes

~~~powershell
$count = 10

function Test-Count {
    $count = 20
    Write-Output "Inside function: $count"
}

Test-Count
Write-Output "Outside: $count"
~~~

You will typically see:

~~~text
Inside function: 20
Outside: 10
~~~

When assigning `$count = 20` inside a function scope, PowerShell creates/modifies the variable in the function's local scope rather than automatically modifying the parent scope's variable of the same name. However, PowerShell variable lookup can search **parent scopes** when the variable does not exist in the current scope; this is why you should pass parameters explicitly and avoid relying on external variables.

If you truly want to update a variable in script scope:

~~~powershell
$script:attemptCount = 0

function Increment-AttemptCount {
    $script:attemptCount++
}

Increment-AttemptCount
Write-Output $script:attemptCount
~~~

Use `$global:` carefully because other scripts in the session may use the same variable name. In modules or multi-feature scripts, passing parameters and returning values is usually easier to test than mutating global state.

### Script and function parameters

PowerShell favors explicit parameter declarations using `param`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectRoot,

    [int]$RetryCount = 3
)

Write-Output "Project: $ProjectRoot"
Write-Output "Retry: $RetryCount"
~~~

If saved as `run.ps1` and called:

~~~powershell
./run.ps1 -ProjectRoot 'C:\Work\my project' -RetryCount 5
~~~

PowerShell binds parameters by name. `$args` can hold positional arguments not bound to declared parameters, but it is no substitute for a clean `param` block in maintainable scripts/CLIs.

### Running another script and dot-sourcing

~~~powershell
& ./setup.ps1   # Calls the script in a child scope per PowerShell rules.
. ./setup.ps1   # Dot-source, executes in the current scope.
~~~

Dot-sourcing lets functions, aliases, or variables defined in the script affect the calling scope. Only dot-source trusted files. The `.` symbol in this example is the dot-source operator, **not** a parent directory reference.

## 12. Environment variables in PowerShell

For process environment variables in PowerShell:

~~~powershell
$env:APP_MODE = 'test'
Write-Output $env:APP_MODE
Write-Output $env:PATH
~~~

The value of `$env:APP_MODE` can be inherited by child processes:

~~~powershell
$env:APP_MODE = 'test'
& python --version
~~~

Calling `python --version` only illustrates the launch mechanism; Python itself does not necessarily use `APP_MODE`. For environment variables, **the child process receives values at launch time**; changing the variable in the child process does not automatically modify the parent PowerShell process's variable.

To temporarily change `PATH` for **a PowerShell session**, you can use:

~~~powershell
$oldPath = $env:PATH

try {
    $env:PATH = 'C:\Tools;' + $env:PATH
    # Run tool requiring the updated PATH here.
}
finally {
    $env:PATH = $oldPath
}
~~~

The example above uses `;` to separate `PATH` per Windows convention. On Unix-like systems, the `PATH` separator is typically `:`. Cross-platform code can use:

~~~powershell
$separator = [System.IO.Path]::PathSeparator
$env:PATH = '/opt/tools' + $separator + $env:PATH
~~~

This snippet illustrates concatenation, though it only makes sense when `/opt/tools` is a valid path on the running system. When updating `PATH`, avoid overwriting the entire existing value or prepending duplicates repeatedly.

**Do not confuse** `$env:PATH` (the environment variable) with `$PATH` (a regular PowerShell variable, if one exists).

## 13. Comparison with `cmd.exe`: percent signs and delayed expansion

In Windows Command Prompt, the familiar assignment command is:

~~~bat
set "PROJECT_ROOT=C:\Work\my project"
echo %PROJECT_ROOT%
~~~

Quotes in `set "NAME=value"` wrap the assignment to prevent accidentally storing trailing whitespace at the end of the value. Referencing `%PROJECT_ROOT%` uses two percent signs. A batch file has parameters like `%1` (first parameter) and `%*` (all batch parameters).

An error-prone difference: **`cmd.exe` can expand `%NAME%` variables when parsing the entire command block**, not necessarily after each command inside the block:

~~~bat
@echo off
set "COUNT=1"
(
    set "COUNT=2"
    echo %COUNT%
)
~~~

The output may be `1` because `%COUNT%` is expanded before `set "COUNT=2"` inside the block executes. If *delayed expansion* is enabled:

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "COUNT=1"
(
    set "COUNT=2"
    echo !COUNT!
)
endlocal
~~~

Then `!COUNT!` is expanded via delayed expansion and yields `2` in the example. Even so, when delayed expansion is enabled, `!` characters in data can cause issues if not handled carefully. Do not enable this mode on untrusted data just to replace all variable accesses.

`setlocal` and `endlocal` limit environment changes inside a batch script per `cmd.exe` rules. This is **not** Bash `local` or PowerShell `$local:`.

## 14. Comparison with Python: variable names and environment variables are two separate systems

Python allows identifiers according to Python grammar, including valid Unicode identifiers, though in multi-tool projects it is best to use clear ASCII names, which are case-sensitive:

~~~python
project_root = "/home/lan/my project"
Project_Root = "/home/lan/other project"

print(project_root)
print(Project_Root)
~~~

These two variables are **distinct**. Python does not automatically interpolate variables into regular strings:

~~~python
user_name = "Lan"

print("Hello {user_name}")   # Prints literal {user_name}
print(f"Hello {user_name}")  # Hello Lan
~~~

`f"..."` is **Python's** string interpolation syntax, not Bash `${name}` or PowerShell `$name`.

Environment variables are read and set through `os.environ`:

~~~python
import os

project_root = os.environ.get("PROJECT_ROOT", "/tmp/project")
os.environ["APP_MODE"] = "test"

print(project_root)
print(os.environ["APP_MODE"])
~~~

A regular Python variable **does not automatically become an environment variable**. To configure the environment for a child program:

~~~python
import os
import subprocess

env = os.environ.copy()
env["APP_MODE"] = "test"

subprocess.run(
    ["git", "status", "--short"],
    env=env,
    check=True,
)
~~~

`subprocess.run` takes an argument list, preserving boundaries for arguments containing spaces. The Git command in the example does not use `APP_MODE`; that value merely illustrates passing an environment variable.

Python uses **lexical scope** inside functions, with `global` and `nonlocal` keywords when needed to update variables in enclosing scopes. This differs from Bash's local/dynamic scoping rules and PowerShell's scopes.

## 15. Cross-language example: passing paths and configuring PATH

Scenario: run Git in a project directory containing spaces, while optionally prepending a CLI directory to PATH.

### Bash

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir="${1:?Please pass the Git directory}"
export PATH="$HOME/.local/bin:$PATH"

git -C "$repo_dir" status --short
~~~

Run:

~~~bash
bash check-repo.sh "/home/lan/my project"
~~~

Here:

- `repo_dir` is a Bash variable, read using `"$repo_dir"`.
- `${1:?...}` validates the first positional parameter.
- `export PATH=...` marks PATH to be passed into child process environments.
- `"$repo_dir"` keeps the entire path as **one argument**.

### PowerShell

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$RepoDir
)

$toolDir = Join-Path -Path $HOME -ChildPath '.local/bin'
$env:PATH = $toolDir + [System.IO.Path]::PathSeparator + $env:PATH

& git -C $RepoDir status --short

if ($LASTEXITCODE -ne 0) {
    throw "Git failed with exit code $LASTEXITCODE"
}
~~~

Run:

~~~powershell
./check-repo.ps1 -RepoDir '/home/lan/my project'
~~~

The PowerShell example uses a Unix-like path to illustrate running PowerShell and Git on Linux/macOS; on Windows, substitute a valid directory such as `C:\Work\my project`. In PowerShell, `$RepoDir` is passed directly as a CLI argument value. For cases involving complex quotes in native arguments, verify the argument-passing behavior of your actual PowerShell version.

**Error-prone difference:** in Bash, `$?` holds the **exit code** of the last command; in PowerShell, `$LASTEXITCODE` holds the exit code of the most recent native program, while `$?` indicates Boolean success status.

## 16. Common mistakes and self-diagnosis

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Bash reports `command not found` after `name = value` | Spaces placed around `=`, causing the shell to treat `name` as a command | Write `name=value` |
| Bash reports `unbound variable` | Variable is unset while `set -u` is enabled | Check the variable name, and use `${name:-default}` where appropriate |
| Program receives two arguments instead of one path | Unquoted `$path` used in Bash | Pass `"$path"` |
| Constructing `${prefix}_log` fails to retrieve the value | Mistakenly written as `$prefix_log` | Use braces to delimit the variable name |
| PowerShell prints `.Name` instead of the property's value | Incorrect property interpolation | Use `"$($obj.Name)"` |
| PowerShell cannot find PATH via `$PATH` | Environment PATH lives in `Env:` | Use `$env:PATH` |
| Child Bash does not see an assigned variable | Shell variable was not `export`ed | `export NAME` or `NAME=value command` |
| PowerShell script does not modify the caller's variable | Script runs in its own scope | Return a value, use parameters, or dot-source intentionally |
| Batch prints an old value inside a command block | `%VAR%` expands when the whole block is parsed | Review delayed expansion rules and `!VAR!` |
| Passing a value starting with `-` causes the CLI to treat it as an option | CLI option parsing behavior | Use `--` if the CLI supports it or use an explicit path syntax |

### Brief verification checklist

1. **Which language are you using?** Bash, PowerShell, `cmd.exe`, or Python.
2. **What kind of variable is it?** Internal variable, environment variable, script parameter, or special variable.
3. **Is the name valid?** Check for hyphens, spaces, case sensitivity, and names reserved for special functionality.
4. **Is the referencing syntax right?** `"$name"`, `$env:NAME`, `%NAME%`, and `os.environ[...]` are not directly interchangeable.
5. **Is the scope right?** Assignments inside functions, subshells, other scripts, or child processes do not modify the caller by default.
6. **Are argument boundaries preserved?** In Bash, quote variables; in Python, use argument lists; in PowerShell, test native command invocation on the target version.
7. **How are exit codes checked?** Distinguish Bash's `$?` from PowerShell's `$?` and `$LASTEXITCODE` before concluding an operation succeeded.

## 17. Practice exercises with answers

### Exercise 1 — Choosing valid variable names

Given the list `my_file`, `2files`, `MY_FILE`, `my-file`, `_temp`. Which names conform to safe ASCII rules for Bash?

**Answer:** `my_file`, `MY_FILE`, `_temp`. `2files` begins with a digit; `my-file` contains a hyphen. Bash treats `my_file` and `MY_FILE` as two distinct names.

### Exercise 2 — Reading an argument as a single string

You receive a Bash parameter with the value `my report 2026.csv`. Write a command to print the exact value and a command to pass it to `wc` to count lines.

**Sample answer:**

~~~bash
file=$1
printf '%s\n' "$file"
wc -l -- "$file"
~~~

Quotes around `"$file"` preserve spaces. `wc`'s `--` separates options from filenames starting with `-` in `wc` implementations that support it; do not skip error checking if the file does not exist.

### Exercise 3 — Scope after calling a script

Suppose the parent shell sets `APP_MODE=dev` without `export`. What will a child Bash running via `bash -c 'echo "$APP_MODE"'` receive? What if the parent runs `export APP_MODE` first?

**Answer:** When unexported, the child Bash normally does not have the `APP_MODE` environment variable, so the reference yields an empty string (unless configured elsewhere); after exporting, the child Bash receives `APP_MODE=dev`. This does not mean changes in the child Bash propagate back to the parent shell.

### Exercise 4 — PowerShell property interpolation

Given:

~~~powershell
$user = [pscustomobject]@{ Name = 'Lan'; Role = 'Dev' }
~~~

Construct the string `Lan (Dev)`.

**Answer:**

~~~powershell
"$($user.Name) ($($user.Role))"
~~~

Here two `$(...)` expressions access properties. In PowerShell, do not use Python's f-string syntax or Bash's `${user.Name}` for substitution.

### Exercise 5 — Choosing configuration mechanism by context

A CI script must pass `PROJECT_ROOT` to a CLI program, whereas the alias `ll` is only for terminal use. Where do you put each?

**Suggested answer:** Declare `PROJECT_ROOT` in the job configuration or script and export it into the child process environment when needed; verify the value exists before calling the CLI. Put the `ll` alias in the appropriate interactive shell config rather than requiring CI to load aliases or interactive dotfiles. Automated jobs should invoke commands and parameters explicitly.

## 18. Key takeaways

Variable naming and referencing rules are **part of each language**, not universal terminal conventions. Bash uses `name=value` and `"$name"`/`"${name}"`; PowerShell uses `$name = value`, `$name`, and `$env:NAME`; `cmd.exe` uses `set "NAME=value"` and `%NAME%`; Python uses language identifiers and `os.environ` when working with the environment.

When writing scripts, distinguish **internal scope** from **the environment passed to child processes**; use proper quoting and argument structures, avoid accidentally overwriting `PATH`, handle unset/empty variable cases, and check exit codes according to the shell. This is the foundation for automating tasks with Bash and PowerShell consistently, safely, and testably.
